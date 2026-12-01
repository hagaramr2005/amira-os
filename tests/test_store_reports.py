"""Report definitions: category gaps, provisional suggestions, merged reference names and reconciliation."""
import unittest

from backend import brief
from backend.analytics import analytics
from backend.catalog_groups import pair_key
from backend.source import demo


def data_with_uncategorised():
    data = demo()
    data['products'][0].update(category=None, name='بالونات ذهبية')   # suggested family: بالونات
    data['products'][1].update(category=None, name='منتج غامض')        # no suggestion
    for item in data['items']:
        if item['product_id'] in (1, 2):
            item['product_name'] = next(p['name'] for p in data['products'] if p['id'] == item['product_id'])
    return data


class Definitions(unittest.TestCase):
    def test_missing_category_is_kept_in_totals_but_out_of_category_ranking(self):
        data, state = data_with_uncategorised(), {'jobs': [], 'reviews': {}}
        m = analytics(data, state)
        missing, provisional = m['quality']['category_missing'], m['quality']['category_provisional']
        self.assertGreater(missing['count'], 0)
        self.assertGreater(provisional['count'], 0)
        self.assertLess(provisional['count'], missing['count'])
        self.assertNotIn('بدون فئة', [r['label'] for r in m['categories']])
        self.assertIn('بالونات ذهبية', [r['label'] for r in m['products']])
        self.assertAlmostEqual(m['ranking_excluded']['categories']['value'],
                               m['ranking_excluded']['products']['value'] + missing['value'])
        self.assertAlmostEqual(sum(r['value'] for r in m['categories']) + m['ranking_excluded']['categories']['value'],
                               m['reconciliation']['line_total'])
        self.assertAlmostEqual(m['reconciliation']['line_total'], m['reconciliation']['invoice_total'])

    def test_published_category_is_read_from_results_store(self):
        data = data_with_uncategorised()
        target = data['products'][0]
        state = {'jobs': [], 'reviews': {}, 'category_decisions': {
            str(target['id']): {'category': 'بالونات', 'key': pair_key(target, target)}}}
        m = analytics(data, state)
        self.assertIn('بالونات', [r['label'] for r in m['categories']])
        self.assertEqual(m['quality']['category_provisional']['count'], 0)
        lines = brief.report_lines(data, state, 'demo', 'category', 'بالونات')
        self.assertEqual(lines['count'], sum(1 for i in data['items'] if i['product_id'] == target['id']))
        self.assertAlmostEqual(lines['total'], next(r['value'] for r in m['categories'] if r['label'] == 'بالونات'))
        stale = {'jobs': [], 'reviews': {}, 'category_decisions': {
            str(target['id']): {'category': 'بالونات', 'key': 'f' * 64}}}
        self.assertEqual(analytics(data, stale)['quality']['category_provisional']['count'],
                         analytics(data, {'jobs': [], 'reviews': {}})['quality']['category_provisional']['count'])

    def test_approved_reference_name_merges_values_and_keeps_skus(self):
        data, base = demo(), {'jobs': [], 'reviews': {}}
        before = analytics(data, base)
        a, b = data['products'][4], data['products'][5]   # طقم استقبال / بطانية سحاب
        state = {'jobs': [], 'reviews': {}, 'catalog_group_decisions': {'k': dict(
            source=b['id'], target=a['id'], key=pair_key(b, a), action='approve', note='اختبار', at='x')}}
        after = analytics(data, state)
        want = sum(r['value'] for r in before['products'] if r['label'] in (a['name'], b['name']))
        self.assertAlmostEqual(next(r['value'] for r in after['products'] if r['label'] == a['name']), want)
        self.assertNotIn(b['name'], [r['label'] for r in after['products']])
        self.assertAlmostEqual(after['revenue'], before['revenue'])
        self.assertEqual((a['sku'], b['sku']), ('DEMO-005', 'DEMO-006'))
        lines = brief.report_lines(data, state, 'demo', 'product', a['name'])
        self.assertAlmostEqual(lines['total'], want)

    def test_invoice_total_vs_line_total_difference_is_reported(self):
        data = demo()
        data['invoices'][0]['total'] += 25
        m = analytics(data, {'jobs': [], 'reviews': {}})
        self.assertAlmostEqual(m['reconciliation']['difference'], 25)


if __name__ == '__main__':
    unittest.main()
