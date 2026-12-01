import unittest
from unittest.mock import patch
from ai_engine import pipeline

class NameVariants(unittest.TestCase):
    def test_number_aliases_require_pack_unit(self):
        for name in ('عرض ال ٦ قطع','عرض ال٦ قطع','عرض ست قطع','عرض 6 قطع'):
            self.assertEqual(pipeline.normalize(name),'عرض 6 قطع')
        self.assertNotEqual(pipeline.normalize('عرض ست قطع'),pipeline.normalize('عرض سبع قطع'))
        self.assertEqual(pipeline.normalize('ست هدايا'),'ست هدايا')

    def test_linked_and_catalog_names_become_separate_evidence(self):
        catalog={1:{'id':1,'name':'عرض ال ٦ قطع'},2:{'id':2,'name':'عرض ست قطع'}}
        items=[{'product_id':1,'product_name':'عرض 6 قطع','manual_product':False}]
        evidence=pipeline.name_evidence(catalog,items)
        self.assertEqual([row['kind'] for row in evidence],['catalog','linked'])
        self.assertEqual({r['normalized'] for r in evidence},{'عرض 6 قطع'})
        with patch('ai_engine.pipeline.local_call',return_value={'message':{'content':'{"candidate_id":1,"assessment":"plausible","reason":"العدد 6 في الاسمين"}'}}):
            self.assertEqual(pipeline.assess({'product_name':evidence[0]['original']},
                [{'id':1,'name':evidence[0]['reference']}])['status'],'validated')


    def test_balloon_spellings_share_a_key_without_losing_attributes(self):
        self.assertEqual(pipeline.normalize('بالونة وردي ٦ قطع'), pipeline.normalize('بلونة وردي ست قطع'))
        self.assertEqual(pipeline.normalize('البلونة'), pipeline.normalize('البالونة'))
        self.assertNotEqual(pipeline.normalize('بالونة وردي'), pipeline.normalize('بلونة أزرق'))
        self.assertNotEqual(pipeline.normalize('بالونة ٦ قطع'), pipeline.normalize('بلونة ٧ قطع'))
        catalog = {1: {'id': 1, 'name': 'بالونة وردي'}, 2: {'id': 2, 'name': 'بلونة وردي'}}
        evidence = pipeline.name_evidence(catalog, [])
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]['kind'], 'catalog')

    def test_catalog_display_preserves_distinct_specs_and_source_names(self):
        from backend.app import catalog_display_names

        products = [{'id': 3, 'name': 'بلونة أزرق'}, {'id': 2, 'name': 'بلونة وردي'},
                    {'id': 1, 'name': 'بالونة وردي'}]
        self.assertEqual(catalog_display_names(products),
                         {1: 'بالونة وردي', 2: 'بالونة وردي', 3: 'بلونة أزرق'})
        self.assertEqual(products[1]['name'], 'بلونة وردي')

    def test_catalog_search_includes_nearby_spellings_without_combining_skus(self):
        from backend.app import products

        names = ['سلفان', 'سولفان', 'سلوفان', 'سلفان أزرق', 'سلفان وردي']
        catalog = [dict(id=i, name=name, sku=f'SKU-{i}', category='', sale_price=i)
                   for i, name in enumerate(names, 1)]
        with patch('backend.app.get_data', return_value={'products': catalog}), patch(
            'backend.app.read', return_value={'reviews': {}}
        ):
            hits = products(q='سلفان', category='', sort='name', page=1)['rows']
            self.assertEqual({row['sku'] for row in hits if row['related_match']}, {'SKU-2', 'SKU-3'})
            self.assertFalse(hits[0]['related_match'])
            color = products(q='سلفان أزرق', category='', sort='name', page=1)['rows']
            self.assertEqual([row['id'] for row in color], [4])
            sku = products(q='SKU-2', category='', sort='name', page=1)['rows']
            self.assertEqual([row['id'] for row in sku], [2])

    def test_catalog_decision_changes_reporting_and_can_be_revoked(self):
        from backend import app as api
        from backend.analytics import analytics
        from backend.source import demo

        data = demo()
        ids = list(dict.fromkeys(row['product_id'] for row in data['items'] if row['product_id']))[:2]
        products = {row['id']: row for row in data['products']}
        first, second = sorted(ids)
        products[first]['name'] = 'شكولاتة وردي'
        products[second]['name'] = 'شوكولاتة وردي'
        state = {'reviews': {}}
        events = []
        with patch.object(api, 'get_data', return_value=data), patch.object(api, 'read', return_value=state), patch.object(
            api, 'change', side_effect=lambda callback: events.append(callback(state))
        ):
            row = next(row for row in api.catalog_groups() if row['source']==second and row['target']==first)
            before = analytics(data, state)
            body = dict(source=second, target=first, key=row['key'], note='نفس المواصفات')
            api.decide_catalog_group(api.CatalogGroupDecision(**body, action='approve'))
            after = analytics(data, state)
            self.assertEqual(after['revenue'], before['revenue'])
            self.assertNotIn(products[second]['name'], [point['label'] for point in after['products']])
            self.assertEqual(events[-1]['decision'], 'catalog_approve')
            api.decide_catalog_group(api.CatalogGroupDecision(**body, action='revoke'))
            self.assertEqual(analytics(data, state)['products'], before['products'])
            self.assertEqual(events[-1]['decision'], 'catalog_revoke')
