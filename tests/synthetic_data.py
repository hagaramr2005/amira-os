"""Deterministic fictional store data for tests, screenshots and demos.

Nothing here is customer data. Names, prices and customers are invented.
Usage (disposable PostgreSQL cluster only):
    AMIRA_DISPOSABLE_PG_DSN=postgresql://postgres@127.0.0.1:54329/postgres python -m tests.load_postgres_fixture
    python -m tests.synthetic_data --pg postgresql://postgres@127.0.0.1:54329 --pos-db runtime/pos.sqlite3
"""
import argparse
import json
import random
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo('Africa/Cairo')
CATEGORIES = ['بالونات', 'أكياس وتغليف', 'مصاحف', 'ديكور وزينة', 'غربال وهون', 'هدايا وألعاب',
              'ملابس ومفروشات', 'حلويات وضيافة', 'عروض وباقات']
# id, sku, name, price (EGP), cost (EGP), category index (None = missing category), weight (sales popularity)
PRODUCTS = [
    (1, 'BAL-001', 'بالونة قلب أحمر', 12, 5, 0, 9), (2, 'BAL-002', 'بالونة نجمة ذهبي', 15, 6, 0, 6),
    (3, 'BAL-003', 'بالونات لاتكس ملونة ١٠ قطع', 45, 20, 0, 5), (4, 'BAL-004', 'بالونة رقم ٧ فويل', 60, 28, 0, 2),
    (5, 'PKG-001', 'كيس هدايا ورق كبير', 18, 7, 1, 8), (6, 'PKG-002', 'كيس سلوفان شفاف ٢٠ قطعة', 35, 15, 1, 4),
    (7, 'PKG-003', 'شريط أورجنزا وردي', 25, 10, 1, 4), (8, 'PKG-004', 'صندوق هدية سماوي', 70, 30, 1, 5),
    (9, 'MSH-001', 'مصحف صغير هدية', 55, 30, 2, 3), (10, 'MSH-002', 'مصحف ملون جيب', 65, 35, 2, 2),
    (11, 'DEC-001', 'زينة سبوع سماوي', 120, 55, 3, 6), (12, 'DEC-002', 'زينة سبوع وردي', 120, 55, 3, 6),
    (13, 'DEC-003', 'لافتة أهلا بالمولود', 90, 40, 3, 3), (14, 'DEC-004', 'شمعة سبوع مزينة', 40, 16, 3, 5),
    (15, 'DEC-005', 'طاولة ضيافة ديكور', 350, 180, None, 1),
    (16, 'GHR-001', 'غربال سبوع مزين', 150, 70, 4, 4), (17, 'GHR-002', 'هون نحاس صغير', 85, 40, 4, 3),
    (18, 'GHR-003', 'طقم غربال وهون', 210, 100, 4, 3),
    (19, 'GFT-001', 'دبدوب وردي', 130, 60, 5, 5), (20, 'GFT-002', 'دبدوب سماوي', 130, 60, 5, 5),
    (21, 'GFT-003', 'زجاجة رضاعة هدية', 75, 32, 5, 3), (22, 'GFT-004', 'طقم استقبال مولود', 420, 210, 5, 2),
    (23, 'GFT-005', 'خشخيشة نجوم', 30, 12, 5, 4), (24, 'GFT-006', 'ميدالية اسم مولود', 50, 20, None, 3),
    (25, 'CLO-001', 'بطانية نجوم', 220, 110, 6, 3), (26, 'CLO-002', 'بطانية سحاب', 260, 130, 6, 2),
    (27, 'CLO-003', 'طقم مواليد قطن', 280, 140, 6, 2), (28, 'CLO-004', 'قبعة مولود', 45, 18, 6, 3),
    (29, 'SWT-001', 'شوكولاتة سبوع', 8, 3, 7, 10), (30, 'SWT-002', 'شكولاتة مغلفة ٦ قطع', 48, 20, 7, 5),
    (31, 'SWT-003', 'مكسرات ضيافة', 95, 50, 7, 3), (32, 'SWT-004', 'سكاكر ملونة', 20, 8, 7, 6),
    (33, 'BND-001', 'باقة سبوع كاملة', 520, 260, 8, 2), (34, 'BND-002', 'باقة استقبال مولود', 650, 330, 8, 1),
    (35, 'MISC-001', 'اكسسوار متنوع', 22, 9, None, 2), (36, 'MISC-002', 'ورق تغليف لامع', 14, 5, 1, 4),
]
BUNDLES_POS = {33: {18: 1, 11: 1, 5: 2}, 34: {22: 1, 25: 1, 29: 4}}
TYPOS = {1: 'بلونه قلب احمر', 19: 'دبدوب وردى', 25: 'بطانيه نجوم', 11: 'زينه سبوع سماوي', 29: 'شكولاته سبوع', 14: 'شمعه سبوع مزينه'}
# Stock policy for operating inventory, in units: low-cover items on purpose.
POS_STOCK_OVERRIDE = {29: 6, 1: 4, 5: 9, 12: 0, 19: 3}


def local_ts(day, hour, minute=0):
    return datetime.combine(day, time(hour, minute), CAIRO)


def build(today=None, seed=7):
    rng = random.Random(seed)
    today = today or datetime.now(CAIRO).date()
    weights = [p[6] for p in PRODUCTS if p[0] not in BUNDLES_POS or True]
    ids = [p[0] for p in PRODUCTS]
    by_id = {p[0]: p for p in PRODUCTS}
    invoices, items, payments, refunds, stocks = [], [], [], [], []
    item_id = 1
    invoice_id = 1
    for offset in range(120, 0, -1):
        day = today - timedelta(days=offset)
        for _ in range(rng.randint(2, 6)):
            created = local_ts(day, rng.randint(10, 21), rng.randint(0, 59))
            status = 'CANCELLED' if rng.random() < .03 else 'DELIVERED'
            draft = rng.random() < .02
            lines, total = [], 0
            for _ in range(rng.choice([1, 1, 2, 2, 3])):
                pid = rng.choices(ids, weights)[0]
                _, sku, name, price, cost, cat, _ = by_id[pid]
                qty = rng.choice([1, 1, 1, 2, 2, 3, 5])
                roll = rng.random()
                link, label, manual = pid, name, False
                if roll < .045 and pid in TYPOS:
                    link, label = None, TYPOS[pid]
                elif roll < .07:
                    link, label, manual = None, rng.choice(['تغليف خاص', 'خدمة تجهيز طلب', 'تعديل مقاس']), True
                    price, cost = rng.choice([30, 60, 100]), 0
                elif roll < .09:
                    link, label = None, name + ' ' + rng.choice(['هدية', 'مميز'])
                lines.append((link, label, manual, qty, price, cost))
                total += qty * price
            invoices.append(dict(id=invoice_id, number=f'SYN-{invoice_id:05}', created_at=created.isoformat(), total=total,
                                 paid=total, customer=rng.randint(1, 140), rep=1 + invoice_id % 3,
                                 branch=1 + invoice_id % 2, status=status, draft=draft))
            for link, label, manual, qty, price, cost in lines:
                items.append(dict(id=item_id, invoice_id=invoice_id, product_id=link, product_name=label, manual=manual,
                                  quantity=qty, price=price, cost=cost, line_total=qty * price))
                item_id += 1
            paid = total if rng.random() > .06 else max(0, total - 25)
            invoices[-1]['paid'] = paid
            payments.append(dict(id=invoice_id, invoice_id=invoice_id, amount=paid))
            if rng.random() < .03:
                refunds.append(dict(id=invoice_id, invoice_id=invoice_id, amount=min(total, 40)))
            invoice_id += 1
    for pid in ids:
        stocks.append(dict(id=pid, product_id=pid, quantity=rng.randint(10, 90), reserved=rng.randint(0, 5)))
    return dict(today=today, invoices=invoices, items=items, payments=payments, refunds=refunds, stocks=stocks, rng=rng)


def load_pg(admin_dsn, data):
    import psycopg
    base = admin_dsn.rstrip('/')
    with psycopg.connect(base + '/amira_training_restore_test', autocommit=True) as conn, conn.cursor() as c:
        for table in ('refunds', 'payments', 'inventory_stocks', 'invoice_items', 'invoices', 'products', 'categories',
                      'branches', 'sales_people'):
            c.execute(f'DELETE FROM {table}')
        c.executemany('INSERT INTO categories VALUES(%s,%s)', list(enumerate(CATEGORIES, 1)))
        c.executemany('INSERT INTO branches VALUES(%s,%s)', [(1, 'فرع الإسكندرية'), (2, 'فرع المنتزه')])
        c.executemany('INSERT INTO sales_people VALUES(%s,%s)', [(1, 'موظفة ١'), (2, 'موظفة ٢'), (3, 'موظفة ٣')])
        c.executemany('INSERT INTO products VALUES(%s,%s,%s,%s,%s,%s)',
                      [(p[0], p[1], p[2], p[3], p[4], None if p[5] is None else p[5] + 1) for p in PRODUCTS])
        c.executemany('INSERT INTO invoices VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                      [(i['id'], i['number'], i['created_at'], i['total'], i['paid'], i['customer'], i['rep'], i['branch'],
                        i['status'], i['draft']) for i in data['invoices']])
        c.executemany('INSERT INTO invoice_items VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                      [(i['id'], i['invoice_id'], i['product_id'], i['product_name'], i['manual'], i['quantity'], i['price'],
                        i['cost'], i['line_total']) for i in data['items']])
        c.executemany('INSERT INTO payments VALUES(%s,%s,%s)', [(p['id'], p['invoice_id'], p['amount']) for p in data['payments']])
        c.executemany('INSERT INTO refunds VALUES(%s,%s,%s)', [(p['id'], p['invoice_id'], p['amount']) for p in data['refunds']])
        c.executemany('INSERT INTO inventory_stocks VALUES(%s,%s,%s,%s)',
                      [(s['id'], s['product_id'], s['quantity'], s['reserved']) for s in data['stocks']])


def load_pos(path, data):
    """Operating POS database with a shift, 35 days of receipts, low-cover items and open purchase orders."""
    import os
    from backend import pos
    os.environ['AMIRA_POS_DB'] = str(path)
    rng, today = random.Random(11), data['today']
    weights = {p[0]: p[6] for p in PRODUCTS}
    sellable = [p[0] for p in PRODUCTS]
    with pos.transaction(write=True) as db:
        db.execute("INSERT INTO setup VALUES('source','synthetic')")
        for p in PRODUCTS:
            stock = POS_STOCK_OVERRIDE.get(p[0], rng.randint(25, 120))
            db.execute('INSERT INTO product VALUES(?,?,?,?,?)', (f'p{p[0]}', p[1], p[2], p[3] * 100, 0 if p[0] in BUNDLES_POS else stock * 1000))
        for bundle, parts in BUNDLES_POS.items():
            db.executemany('INSERT INTO component VALUES(?,?,?)', [(f'p{bundle}', f'p{part}', q) for part, q in parts.items()])
        old = db.execute('INSERT INTO shift(opening,opened,closed,counted,expected) VALUES(50000,?,?,?,?)',
                         (utc(local_ts(today - timedelta(days=36), 9)), utc(local_ts(today - timedelta(days=1), 22)), 0, 0)).lastrowid
        current = db.execute('INSERT INTO shift(opening,opened) VALUES(30000,?)', (utc(local_ts(today, 9)),)).lastrowid
        n = 0
        for offset in range(35, -1, -1):
            day = today - timedelta(days=offset)
            for _ in range(rng.randint(2, 6) if offset else 6):
                lines, movement, total = [], {}, 0
                for _ in range(rng.choice([1, 1, 2, 3])):
                    pid = rng.choices(sellable, [weights[i] for i in sellable])[0]
                    qty = rng.choice([1, 1, 2, 3])
                    row = db.execute('SELECT name,price FROM product WHERE id=?', (f'p{pid}',)).fetchone()
                    lines.append(dict(id=f'p{pid}', name=row['name'], quantity=qty, price=row['price']))
                    for part, q in (BUNDLES_POS.get(pid) or {pid: 1}).items():
                        movement[f'p{part}'] = movement.get(f'p{part}', 0) + q * qty * 1000
                    total += qty * row['price']
                n += 1
                created = utc(local_ts(day, rng.randint(10, 20), rng.randint(0, 59)))
                body = json.dumps(dict(method='cash', lines=[dict(id=l['id'], quantity=l['quantity']) for l in lines]), sort_keys=True)
                db.execute('INSERT INTO receipt(request_key,request_body,shift_id,method,total,lines,movement,created) VALUES(?,?,?,?,?,?,?,?)',
                           (f'syn-{n:06}', body, current if offset == 0 else old, rng.choice(['cash', 'cash', 'card']), total,
                            json.dumps(lines, ensure_ascii=False), json.dumps(movement), created))
        # Two inbound purchase orders: one untouched, one partly received.
        db.execute("INSERT INTO purchase_order(request_key,supplier,product_id,ordered,unit_cost,received,created) VALUES(?,?,?,?,?,?,?)",
                   ('syn-po-0001', 'مورد البالونات', 'p1', 60, 500, 0, utc(local_ts(today - timedelta(days=3), 12))))
        db.execute("INSERT INTO purchase_order(request_key,supplier,product_id,ordered,unit_cost,received,created) VALUES(?,?,?,?,?,?,?)",
                   ('syn-po-0002', 'مورد التغليف', 'p5', 100, 700, 40, utc(local_ts(today - timedelta(days=6), 12))))
        db.execute("INSERT INTO purchase_delivery(request_key,order_id,quantity) VALUES('syn-dl-0001',2,40)")


def utc(moment):
    return moment.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--pg', help='admin DSN of a DISPOSABLE cluster, without database name')
    parser.add_argument('--pos-db')
    args = parser.parse_args()
    data = build()
    if args.pg:
        load_pg(args.pg, data)
        print('PostgreSQL synthetic rows loaded:', len(data['invoices']), 'invoices,', len(data['items']), 'items')
    if args.pos_db:
        load_pos(args.pos_db, data)
        print('POS operating database loaded:', args.pos_db)
