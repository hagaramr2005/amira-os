import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from backend import pos
from backend.import_pos import apply_opening

class PosTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        env = patch.dict(os.environ, {'AMIRA_POS_DB':str(Path(temporary.name)/'pos.sqlite')})
        env.start()
        self.addCleanup(env.stop)

    def test_bundle_sale_retry_and_cash_refund(self):
        pos.seed_demo()
        pos.open_shift(pos.Cash(amount=10000))
        sale = pos.Checkout(request_key='example-001',method='cash',lines=[pos.Line(id='bundle',quantity=2)])
        receipt = pos.checkout(sale)
        self.assertEqual(pos.checkout(sale)['id'],receipt['id'])
        stocks = {r['id']:r for r in pos.state()['products']}
        self.assertEqual((stocks['box']['stock'],stocks['ribbon']['stock'],stocks['bundle']['available']),(6000,8000,4))
        self.assertEqual(pos.state()['shift']['expected'],29800)
        large = pos.Checkout(request_key='example-002',method='cash',lines=[pos.Line(id='bundle',quantity=5)])
        with self.assertRaises(HTTPException) as failure:
            pos.checkout(large)
        self.assertEqual(failure.exception.detail,'insufficient_stock')
        self.assertEqual(pos.state()['products'],list(stocks.values()))
        pos.refund(receipt['id'])
        pos.refund(receipt['id'])
        self.assertEqual(pos.state()['shift']['expected'],10000)
        self.assertEqual(pos.close_shift(pos.Cash(amount=10000))['difference'],0)

    def test_import_does_not_replace_operating_inventory(self):
        rows=[('p1','P1','صنف',1000,3000)]
        self.assertTrue(apply_opening(rows,'fingerprint'))
        self.assertFalse(apply_opening(rows,'fingerprint'))
        with self.assertRaises(ValueError):
            apply_opening(rows,'different')
        with self.assertRaises(HTTPException):
            pos.seed_demo()

    def test_price_quarantine_requires_opt_in_and_preserves_excluded_stock(self):
        from hashlib import sha256
        import json
        from backend.import_pos import opening_rows, save_quarantine_report

        with TemporaryDirectory() as temp:
            directory = Path(temp)
            files = {
                'products.csv':'id,sku,name,sale_price,cost_price\n1,OK,صنف,10,4\n2,BAD,صنف مؤجل,-1,-2\n',
                'stocks.csv':'product_id,available\n1,3\n2,12\n',
                'exceptions.csv':'table,source_id,code,severity\nproducts,2,negative_price_or_cost,blocker\n',
            }
            fingerprints={}
            for name,value in files.items():
                raw=value.encode()
                (directory/name).write_bytes(raw)
                fingerprints[name]=sha256(raw).hexdigest()
            manifest={'unchanged_source_values_verified':True,'blockers':1,'files_sha256':fingerprints}
            (directory/'validation.json').write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                opening_rows(directory)
            products,fingerprint,quarantine = opening_rows(directory,True)
            self.assertEqual([r[0] for r in products],['1'])
            self.assertEqual(quarantine[0][-1],'12')
            report = directory/'quarantine.csv'
            save_quarantine_report(report,quarantine)
            save_quarantine_report(report,quarantine)
            self.assertTrue(apply_opening(products,fingerprint))
            self.assertFalse(apply_opening(products,fingerprint))
            self.assertEqual([r['id'] for r in pos.state()['products']],['1'])
            (directory/'exceptions.csv').write_text('tampered')
            with self.assertRaisesRegex(ValueError,'Fingerprint'):
                opening_rows(directory,True)

    def test_opening_count_validates_and_separates_unknown_or_quarantined_ids(self):
        from backend.import_pos import with_opening_count, write_count_template

        rows=[('1','A','صنف',1000,0),('2','B','صنف آخر',1200,0)]
        with TemporaryDirectory() as temp:
            count=Path(temp)/'count.csv'
            write_count_template(count, rows)
            self.assertIn('counted_quantity',count.read_text(encoding='utf-8-sig'))
            with self.assertRaises(ValueError):
                with_opening_count(rows,'base',count)
            count.write_text('source_id,counted_quantity\n1,2.500\n2,0\n')
            prepared, fingerprint, entered=with_opening_count(rows,'base',count)
            self.assertEqual((prepared[0][4],prepared[1][4],entered),(2500,0,2))
            self.assertTrue(apply_opening(prepared,fingerprint))
            self.assertFalse(apply_opening(prepared,fingerprint))
            count.write_text('source_id,counted_quantity\n3,1\n')
            with self.assertRaisesRegex(ValueError,'ineligible'):
                with_opening_count(rows,'base',count)

    def test_operating_summary_and_concurrent_stock_count(self):
        pos.seed_demo()
        self.assertEqual(pos.summary()['products'],2)
        pos.open_shift(pos.Cash(amount=1000))
        receipt=pos.checkout(pos.Checkout(request_key='summary-0001',method='card',lines=[pos.Line(id='bundle',quantity=1)]))
        self.assertEqual(pos.summary()['sales'],9900)
        self.assertEqual(pos.summary()['expected_cash'],1000)
        with self.assertRaises(HTTPException) as stale:
            pos.count_inventory(pos.StockCount(id='box',expected=8000,counted=3000,reason='physical review'))
        self.assertEqual(stale.exception.detail,'stock_changed')
        pos.count_inventory(pos.StockCount(id='box',expected=7000,counted=3000,reason='physical review'))
        self.assertEqual(pos.inventory()['adjustments'][0]['previous'],7000)
        pos.refund(receipt['id'])
        self.assertEqual(pos.summary()['refunds'],9900)
        self.assertEqual(pos.summary()['trend'][-1]['value'],0)

    def test_procurement_cycle_with_bundle_demand_and_partial_delivery(self):
        pos.seed_demo()
        pos.open_shift(pos.Cash(amount=0))
        receipt = pos.checkout(pos.Checkout(
            request_key='cycle-sale', method='cash', lines=[pos.Line(id='bundle', quantity=2)]))
        with pos.transaction(write=True) as db:
            db.execute("UPDATE receipt SET created=datetime('now','-2 days') WHERE id=?", (receipt['id'],))
            db.execute("UPDATE product SET stock=0 WHERE id='box'")
        current = {item['id']: item for item in pos.retail_cycle()['items']}
        self.assertEqual((current['box']['sold'], current['box']['suggested']), (2, 1))
        long_lead = {item['id']: item for item in pos.retail_cycle(lead_days=30, safety_units=1)['items']}['box']
        self.assertEqual((long_lead['target'], long_lead['lead_shortfall'], long_lead['suggested']), (4, 2, 4))
        purchase = pos.Purchase(request_key='cycle-order', supplier='مورد', product_id='box', ordered=4, unit_cost=150)
        key = pos.order_purchase(purchase)['id']
        self.assertEqual(pos.order_purchase(purchase)['id'], key)
        delivery = pos.Delivery(request_key='cycle-delivery', quantity=2)
        pos.receive_purchase(key, delivery)
        pos.receive_purchase(key, delivery)
        current = {item['id']: item for item in pos.retail_cycle()['items']}
        self.assertEqual((current['box']['stock'], current['box']['incoming'], current['box']['suggested']), (2000, 2, 0))
        with self.assertRaises(HTTPException):
            pos.receive_purchase(key, pos.Delivery(request_key='cycle-excess', quantity=3))
        pos.cancel_purchase(key)
        result = pos.retail_cycle()
        current = {item['id']: item for item in result['items']}
        self.assertEqual((current['box']['stock'], current['box']['incoming']), (2000, 0))
        self.assertEqual(len(result['deliveries']), 1)
        self.assertEqual(result['gross'], receipt['total'])

    def test_replenishment_policy_explains_committed_stock_and_lead_gap(self):
        apply_opening([('p1','P1','صنف',1000,0)], 'stock')
        baseline = pos.retail_cycle(lead_days=12, safety_units=5)['items'][0]
        self.assertEqual((baseline['target'],baseline['suggested'],baseline['daily_demand']), (5,5,0))
        purchase = pos.Purchase(request_key='safety-order', supplier='مورد', product_id='p1', ordered=3, unit_cost=150)
        order = pos.order_purchase(purchase)
        after = pos.retail_cycle(lead_days=12, safety_units=5)['items'][0]
        self.assertEqual((after['stock'],after['incoming'],after['suggested']), (0,3,2))
        self.assertEqual(pos.command_center()['open_orders'], 1)
        pos.cancel_purchase(order['id'])
        self.assertEqual(pos.command_center()['open_orders'], 0)
