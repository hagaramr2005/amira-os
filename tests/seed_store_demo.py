"""Synthetic POS history for screenshots/tests: more items, older sales, one open purchase order."""
import json,sys
from backend import pos
pos.seed_demo()
with pos.transaction(write=True) as db:
    db.executemany('INSERT OR IGNORE INTO product VALUES(?,?,?,?,?)',[
     ('blanket','BLK-01','بطانية نجوم',18500,40000),('teddy','TED-02','دبدوب وردي',12000,24000),
     ('bottle','BTL-03','زجاجة رضاعة',7500,30000),('welcome','WLC-04','طقم استقبال',34000,8000),('bag','BAG-05','كيس هدايا شفاف',1500,500000)])
pos.open_shift(pos.Cash(amount=50000))
with pos.transaction(write=True) as db:
    db.execute("UPDATE product SET stock=20000 WHERE id='box'"); db.execute("UPDATE product SET stock=40000 WHERE id='ribbon'")
for i,(pid,q) in enumerate([('blanket',24),('teddy',20),('bottle',9),('welcome',6),('box',12),('ribbon',20)]):
    pos.checkout(pos.Checkout(request_key=f'seed-hist-{i}',method='cash',lines=[pos.Line(id=pid,quantity=q)]))
with pos.transaction(write=True) as db:
    db.execute("UPDATE receipt SET created=datetime('now','-4 days')")
    db.execute("UPDATE product SET stock=2000 WHERE id='ribbon'")   # ~ low
pos.checkout(pos.Checkout(request_key='seed-today-1',method='card',lines=[pos.Line(id='bundle',quantity=1),pos.Line(id='bottle',quantity=2)]))
pos.order_purchase(pos.Purchase(request_key='seed-po-1',supplier='مورد الإسكندرية',product_id='blanket',ordered=30,unit_cost=9000))
print('seeded')
