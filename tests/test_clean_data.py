import csv
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.clean_data import build_bundle
from backend.source import demo

class PosPreparation(unittest.TestCase):
    def test_original_values_and_manual_lines_are_preserved(self):
        source = demo()
        with TemporaryDirectory() as temporary:
            destination = Path(temporary) / 'clean'
            result = build_bundle(source, destination, 'synthetic')
            self.assertEqual(result['control_totals']['invoices.total'], '70320')
            self.assertEqual(result['rows']['items'], len(source['items']))
            self.assertNotIn('normalized_product_name', source['items'][0])
            with (destination / 'exceptions.csv').open(encoding='utf-8-sig', newline='') as stream:
                issues = list(csv.DictReader(stream))
            self.assertFalse(any(row['table']=='items' and row['source_id']=='17' for row in issues))
            self.assertEqual(result['files_sha256']['items.csv'], sha256((destination/'items.csv').read_bytes()).hexdigest())
            with self.assertRaises(FileExistsError):
                build_bundle(source, destination, 'synthetic')

    def test_optional_ollama_reports_model_assessments_without_modifying_values(self):
        import json
        from unittest.mock import patch
        data=demo()
        data['products'][0]['name']='عرض ال ٦ قطع'
        data['products'][1]['name']='عرض ست قطع'
        with TemporaryDirectory() as temporary, patch('ai_engine.pipeline.MODEL','qwen2.5:3b'), patch(
            'ai_engine.pipeline.model_health',return_value=True
        ), patch('ai_engine.pipeline.assess',return_value={'status':'validated','assessment':'plausible','candidate_id':1,'reason':'نفس العدد'}):
            out=Path(temporary)/'clean'
            report=build_bundle(data,out,'synthetic',use_ollama=True)
            self.assertEqual(report['ollama']['validated'],report['ollama']['attempted'])
            self.assertGreater(report['ollama']['attempted'],0)
            details=json.loads((out/'ollama-assessments.json').read_text(encoding='utf-8'))
            self.assertIn('عرض 6 قطع',[row['normalized'] for row in details])
            self.assertEqual(data['products'][1]['name'],'عرض ست قطع')

    def test_spelling_candidates_and_reporting_names_are_separate(self):
        data = demo()
        data['products'][0]['name'] = 'علبة شكولاتة وردي ٦ قطع'
        data['products'][1]['name'] = 'علبة شوكولاتة وردي ٦ قطع'
        data['products'][2]['name'] = 'علبة شوكولاتة أزرق ٦ قطع'
        data['products'][3]['name'] = 'علبة شوكولاتة وردي ٧ قطع'
        product_id = data['products'][0]['id']
        linked, fuzzy, manual = data['items'][:3]
        linked.update(product_id=product_id, product_name='علبة شكولاتة وردي ست قطع', manual_product=False)
        fuzzy.update(product_id=product_id, product_name='علبة شوكولاتة وردي ٦ قطع', manual_product=False)
        manual.update(product_id=product_id, product_name='علبة شوكولاتة وردي ٦ قطع', manual_product=True)
        with TemporaryDirectory() as temporary:
            out = Path(temporary)/'clean'
            report = build_bundle(data, out, 'synthetic')
            with (out/'items.csv').open(encoding='utf-8-sig', newline='') as stream:
                rows = list(csv.DictReader(stream))
            with (out/'name-variants.csv').open(encoding='utf-8-sig', newline='') as stream:
                pairs = list(csv.DictReader(stream))
            self.assertEqual(rows[0]['product_name'], linked['product_name'])
            self.assertEqual(rows[0]['reporting_product_name'], data['products'][0]['name'])
            self.assertEqual(rows[1]['reporting_product_name'], fuzzy['product_name'])
            self.assertEqual(rows[2]['reporting_product_name'], manual['product_name'])
            catalog = [pair for pair in pairs if pair['kind']=='catalog']
            self.assertEqual(len(catalog), 1)
            self.assertEqual(catalog[0]['match_type'], 'spelling_candidate')
            self.assertEqual(catalog[0]['disposition'], 'review')
            self.assertTrue(any(pair['source_id']==str(fuzzy['id']) and pair['kind']=='linked'
                                and pair['disposition']=='review' for pair in pairs))
            self.assertGreaterEqual(report['name_standardization']['invoice_rows_with_updated_reporting_name'], 1)

    def test_terminal_decisions_feed_reporting_and_keep_unlinked_revenue_visible(self):
        from unittest.mock import patch
        from backend.analytics import analytics
        from backend.prepare_client import FIELDS, publish, review_rows
        data = demo()
        item = next(row for row in data['items'] if row['product_id'] is not None)
        product = next(row for row in data['products'] if row['id']==item['product_id'])
        product.update(name='بالون وردي',category=None)
        rows = [dict(zip(FIELDS, row)) for row in review_rows(data) if row[0]=='category' and row[1]==product['id']]
        self.assertEqual(rows[0]['suggestion'], 'بالونات')
        rows[0].update(approve='yes',reason='فئة معتمدة')
        state = {'reviews': {}}
        events = []
        before = analytics(data, state)
        with patch('backend.storage.change', side_effect=lambda callback: events.extend(callback(state))):
            self.assertEqual(publish(data,rows),1)
        after = analytics(data,state)
        self.assertIn('بالونات', [category['label'] for category in after['categories']])
        self.assertEqual(before['revenue'], after['revenue'])
        self.assertEqual(after['unassigned'], before['unassigned'])
        self.assertNotIn('غير مصنف',[row['label'] for row in after['products']])
        self.assertEqual(events[0]['decision'], 'terminal_category')
        self.assertIsNone(product['category'])
