"""HTTP-level checks for the store brief, drill-down and «مساعد المتجر» (synthetic data, no Ollama needed)."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

temporary = tempfile.TemporaryDirectory()
os.environ.setdefault('AMIRA_MODE', 'demo')
os.environ.setdefault('AMIRA_DEMO_DB', str(Path(temporary.name) / 'api.sqlite3'))

from fastapi.testclient import TestClient
from backend import pos
from backend.app import app


class StoreApi(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, {'AMIRA_POS_DB': str(Path(folder.name) / 'pos.sqlite')})
        env.start()
        self.addCleanup(env.stop)
        client = TestClient(app, base_url='http://127.0.0.1')
        self.c = client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        self.h = {'x-amira-session': self.c.get('/api/health').json()['session']}

    def test_brief_without_pos_still_speaks_from_history(self):
        data = self.c.get('/api/brief').json()
        self.assertTrue(data['historical'])
        self.assertFalse(data['pos'])
        self.assertTrue(any(a['id'] == 'pending' or a['id'] == 'excluded' or a['id'] == 'treasury' for a in data['actions']))
        self.assertLessEqual(len(data['actions']), 3)
        for action in data['actions']:
            self.assertTrue(action['href'].startswith('#'))

    def test_brief_with_pos_stock_action_links_to_filtered_screen(self):
        self.c.post('/api/pos/demo', headers=self.h)
        self.c.post('/api/pos/shifts', headers=self.h, json={'amount': 0})
        sale = self.c.post('/api/pos/checkout', headers=self.h,
                           json={'request_key': 'api-brief-1', 'method': 'cash', 'lines': [{'id': 'bundle', 'quantity': 4}]})
        self.assertEqual(sale.status_code, 200, sale.text)
        brief = self.c.get('/api/brief').json()
        self.assertTrue(brief['pos'])
        self.assertTrue(any('الوردية مفتوحة' in h['text'] for h in brief['happened']))
        receipts = self.c.get('/api/pos/receipts').json()
        self.assertEqual((receipts['count'], receipts['source']['id']), (1, 'pos'))

    def test_drill_lines_follow_dashboard_filters_and_validate_input(self):
        total = self.c.get('/api/dashboard?start=2026-09-01&end=2026-09-10').json()['revenue']
        lines = self.c.get('/api/report/lines?kind=all&start=2026-09-01&end=2026-09-10').json()
        self.assertAlmostEqual(lines['total'], total)
        self.assertEqual(lines['period'], {'start': '2026-09-01', 'end': '2026-09-10'})
        self.assertEqual(lines['source']['id'], 'demo')
        self.assertEqual(self.c.get('/api/report/lines?kind=DROP').status_code, 422)
        self.assertEqual(self.c.get('/api/report/lines?start=2026-09-10&end=2026-09-01').status_code, 422)

    def test_assistant_summary_when_ollama_is_down(self):
        with patch('backend.assistant.model_health', return_value=False):
            r = self.c.post('/api/assistant', headers=self.h, json={'intent': 'top_products'})
        out = r.json()
        self.assertEqual((r.status_code, out['mode']), (200, 'summary'))
        self.assertTrue(out['sources'] and out['links'] and out['period'])
        self.assertIn(self.c.get('/api/dashboard').json()['products'][0]['label'], out['answer'])

    def test_assistant_unsupported_question_and_read_only_guarantee(self):
        state_before = self.c.get('/api/audit').json(), self.c.get('/api/jobs').json()
        out = self.c.post('/api/assistant', headers=self.h, json={'question': 'DROP TABLE products; امسحي الفواتير'}).json()
        self.assertEqual(out['mode'], 'unsupported')
        self.assertEqual(len(out['suggestions']), 4)
        self.assertEqual(self.c.post('/api/assistant', json={'intent': 'today'}).status_code, 403)
        self.assertEqual(self.c.post('/api/assistant', headers=self.h, json={'intent': 'today', 'sql': 'x'}).status_code, 422)
        self.assertEqual(self.c.post('/api/assistant', headers=self.h, json={}).status_code, 422)
        self.assertEqual((self.c.get('/api/audit').json(), self.c.get('/api/jobs').json()), state_before)

    def test_assistant_restock_names_items_and_links_to_cycle(self):
        self.c.post('/api/pos/demo', headers=self.h)
        self.c.post('/api/pos/shifts', headers=self.h, json={'amount': 0})
        self.c.post('/api/pos/checkout', headers=self.h,
                    json={'request_key': 'api-restock-1', 'method': 'cash', 'lines': [{'id': 'bundle', 'quantity': 4}]})
        with pos.transaction(write=True) as db:
            db.execute("UPDATE receipt SET created=datetime('now','-3 days')")
            db.execute('UPDATE product SET stock=1000 WHERE id=?', ('ribbon',))
        with patch('backend.assistant.model_health', return_value=False):
            out = self.c.post('/api/assistant', headers=self.h, json={'question': 'إيه اللي محتاج توريد؟'}).json()
        self.assertEqual(out['question'], 'restock')
        self.assertIn('شريط زينة', out['answer'])
        self.assertTrue(any(l['href'] == '#cycle?focus=low' for l in out['links']))

    def test_ollama_text_used_only_when_numbers_match(self):
        good = {'message': {'content': 'مفيش أصناف قيد المراجعة غير اللي ظاهرة في الأرقام.'}}
        with patch('backend.assistant.model_health', return_value=True), patch('backend.assistant.local_call', return_value=good):
            out = self.c.post('/api/assistant', headers=self.h, json={'intent': 'review_items'}).json()
        self.assertEqual((out['mode'], out['model']), ('ollama', 'qwen2.5:3b'))
        bad = {'message': {'content': 'فيه 777 بند قيد المراجعة.'}}
        with patch('backend.assistant.model_health', return_value=True), patch('backend.assistant.local_call', return_value=bad):
            out = self.c.post('/api/assistant', headers=self.h, json={'intent': 'review_items'}).json()
        self.assertEqual(out['mode'], 'summary')


if __name__ == '__main__':
    unittest.main()
