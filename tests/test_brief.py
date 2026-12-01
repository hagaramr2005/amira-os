import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ai_engine.pipeline import identity
from backend import assistant, brief, pos
from backend.analytics import analytics
from backend.source import demo


def state_with_pending(data):
    item = next(i for i in data['items'] if i['id'] == 3)
    return {'jobs': [], 'reviews': {'3': {'state': 'pending', 'source_key': identity(item), 'id': 3}}}


class DrillDown(unittest.TestCase):
    def test_every_number_opens_the_lines_behind_it(self):
        data, state = demo(), state_with_pending(demo())
        m = analytics(data, state)
        total = lambda kind, value='': brief.report_lines(data, state, 'demo', kind, value)['total']
        for row in m['products']:
            self.assertAlmostEqual(total('product', row['label']), row['value'])
        for row in m['categories']:
            self.assertAlmostEqual(total('category', row['label']), row['value'])
        self.assertAlmostEqual(total('excluded'), m['ranking_excluded']['products']['value'])
        for key, value in m['quality'].items():
            self.assertAlmostEqual(total(key), value['value'], msg=key)
            self.assertEqual(brief.report_lines(data, state, 'demo', key)['count'], value['count'], key)
        rec = m['reconciliation']
        self.assertAlmostEqual(rec['known_categories'] + m['quality']['category_missing']['value']
                               + m['ranking_excluded']['products']['value'], rec['line_total'])
        self.assertAlmostEqual(total('all'), rec['line_total'])

    def test_pending_review_is_separate_from_manual_and_unlinked(self):
        data, state = demo(), state_with_pending(demo())
        q = analytics(data, state)['quality']
        self.assertEqual(q['unlinked_pending']['count'], 1)
        self.assertEqual(q['manual']['count'], 1)
        self.assertEqual(q['unlinked']['count'], q['unlinked_pending']['count'] + q['unlinked_other']['count'])
        lines = brief.report_lines(data, state, 'demo', 'unlinked_pending')
        self.assertEqual([r['id'] for r in lines['rows']], [3])
        self.assertIn('قيد المراجعة', lines['rows'][0]['status'])
        self.assertEqual(lines['source']['label'], 'بيانات اصطناعية تجريبية')

    def test_date_filters_apply_to_lines(self):
        data, state = demo(), {'jobs': [], 'reviews': {}}
        one = brief.report_lines(data, state, 'demo', 'all', start='2026-09-01', end='2026-09-01')
        self.assertEqual(one['count'], 1)
        self.assertEqual(one['period'], {'start': '2026-09-01', 'end': '2026-09-01'})


class PosBrief(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        env = patch.dict(os.environ, {'AMIRA_POS_DB': str(Path(temporary.name) / 'pos.sqlite')})
        env.start()
        self.addCleanup(env.stop)

    def test_actions_come_from_real_balances_and_link_to_filtered_screens(self):
        self.assertIsNone(brief.pos_snapshot())
        pos.seed_demo()
        pos.open_shift(pos.Cash(amount=0))
        pos.checkout(pos.Checkout(request_key='brief-0001', method='cash', lines=[pos.Line(id='bundle', quantity=4)]))
        with pos.transaction(write=True) as db:
            db.execute("UPDATE receipt SET created=datetime('now','-3 days')")
            db.execute("UPDATE product SET stock=1000 WHERE id='ribbon'")
        pos.order_purchase(pos.Purchase(request_key='brief-po-1', supplier='مورد', product_id='box', ordered=10, unit_cost=500))
        result = brief.build_brief(brief.pos_snapshot(), None, False, 'pos')
        ids = [a['id'] for a in result['actions']]
        self.assertEqual(ids[0], 'restock')
        restock = result['actions'][0]
        self.assertEqual(restock['href'], '#cycle?focus=low')
        self.assertIn('شريط زينة', restock['rows'][0]['label'])
        self.assertIn('receive', ids)
        self.assertLessEqual(len(result['actions']), 3)
        self.assertTrue(any('الوردية مفتوحة' in h['text'] for h in result['happened']))

    def test_receipts_drill_matches_summary(self):
        pos.seed_demo()
        pos.open_shift(pos.Cash(amount=0))
        pos.checkout(pos.Checkout(request_key='brief-0002', method='cash', lines=[pos.Line(id='box', quantity=2)]))
        day = brief.pos_receipts()
        self.assertEqual((day['count'], day['net'], day['source']['id']), (1, pos.summary()['sales'], 'pos'))
        self.assertEqual(day['rows'][0]['lines'][0]['name'], 'علبة سبوع')


class Assistant(unittest.TestCase):
    def facts(self):
        data, state = demo(), state_with_pending(demo())
        m = dict(analytics(data, state), source='demo')
        return m, brief.build_brief(None, m, False, 'demo', 'كل الفواتير المتاحة')

    def test_question_matching_is_closed_set(self):
        self.assertEqual(assistant.pick_question('إيه اللي محتاج توريد؟'), 'restock')
        self.assertEqual(assistant.pick_question('إيه أكتر منتجات باعت في الفترة؟'), 'top_products')
        self.assertEqual(assistant.pick_question('ليه فيه أصناف قيد المراجعة؟'), 'review_items')
        self.assertIsNone(assistant.pick_question('DROP TABLE products'))

    def test_summary_without_ollama_uses_same_numbers(self):
        m, summary = self.facts()
        with patch('backend.assistant.model_health', return_value=False):
            out = assistant.answer('top_products', '', None, m, [], summary, 'كل الفواتير المتاحة')
        self.assertEqual(out['mode'], 'summary')
        self.assertIn(m['products'][0]['label'], out['answer'])
        self.assertEqual(out['sources'][0]['label'], 'بيانات اصطناعية تجريبية')
        self.assertTrue(out['links'])

    def test_model_text_with_invented_numbers_is_rejected(self):
        m, summary = self.facts()
        ok = {'message': {'content': f"أعلى صنف هو {m['products'][0]['label']}."}}
        bad = {'message': {'content': 'المبيعات وصلت 987654321 جنيه.'}}
        with patch('backend.assistant.model_health', return_value=True):
            with patch('backend.assistant.local_call', return_value=ok):
                self.assertEqual(assistant.answer('top_products', '', None, m, [], summary, 'x')['mode'], 'ollama')
            with patch('backend.assistant.local_call', return_value=bad):
                self.assertEqual(assistant.answer('top_products', '', None, m, [], summary, 'x')['mode'], 'summary')
            with patch('backend.assistant.local_call', side_effect=OSError):
                self.assertEqual(assistant.answer('top_products', '', None, m, [], summary, 'x')['mode'], 'summary')

    def test_review_answer_separates_proof_from_missing_data(self):
        m, summary = self.facts()
        with patch('backend.assistant.model_health', return_value=False):
            out = assistant.answer('review_items', '', None, m, [], summary, 'x')
        self.assertTrue(any('اللي نقدر نثبته' in t for t in out['limits']))
        self.assertTrue(any('بيانات إضافية' in t for t in out['limits']))
        self.assertEqual(out['figures'][0]['value'].split(' ')[0], '١')


if __name__ == '__main__':
    unittest.main()
