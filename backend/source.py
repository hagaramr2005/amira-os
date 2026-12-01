"""Only the columns in QUERIES can cross the source boundary."""
import os
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

MODE = os.getenv('AMIRA_MODE', 'demo')
QUERIES = {
    'products': 'p.id,p.sku,p.name,p.sale_price,p.cost_price,c.name AS category',
    'invoices': "i.id,i.number,CAST(i.created_at AT TIME ZONE 'Africa/Cairo' AS date) AS day,i.total,i.paid_amount,i.customer_id,s.id AS sales_person_id,b.name AS branch,CAST(i.status AS text) AS status,i.is_draft",
    'items': 'id,invoice_id,product_id,product_name,manual_product,quantity,unit_sale_price,unit_cost_price,line_total',
    'payments': 'id,invoice_id,amount',
    'refunds': 'id,invoice_id,amount',
    'stocks': 'id,product_id,quantity-reserved_quantity AS available',
}
FROM = {
    'products': 'products p LEFT JOIN public.categories c ON c.id=p.category_id',
    'invoices': 'invoices i LEFT JOIN public.sales_people s ON s.id=i.sales_person_id LEFT JOIN public.branches b ON b.id=i.branch_id',
    'items': 'invoice_items', 'payments': 'payments', 'refunds': 'refunds', 'stocks': 'inventory_stocks'
}
LIMIT = 50000

def checked_url(key, user, databases):
    try:
        url = make_url(os.environ[key])
    except Exception:
        raise ValueError(f'Missing or invalid {key}') from None
    if (url.drivername != 'postgresql+psycopg' or url.username != user
            or url.database not in databases or url.host not in ('127.0.0.1', 'localhost', '::1')
            or url.query):
        raise ValueError('Unexpected database connection configuration')
    return url

def demo():
    from datetime import date, timedelta
    names = ['صندوق هدية سماوي', 'بطانية نجوم', 'دبدوب وردي', 'زجاجة رضاعة', 'طقم استقبال', 'بطانية سحاب']
    products = [dict(id=n, sku=f'DEMO-{n:03}', name=name, sale_price=120+n*45,
                     cost_price=65+n*22, category=['هدايا','ملابس','إكسسوارات'][n%3])
                for n,name in enumerate(names, 1)]
    data = {key: [] for key in QUERIES}
    data['products'] = products
    for n in range(1, 85):
        p = products[n%len(products)]
        qty = 1 + (n*n+3*n)%5
        price = p['sale_price'] + (15 if n%13 == 0 else 0)
        total = qty*price
        day = date(2026,9,1)+timedelta(days=n-1)
        paid = total if n%9 else total-50
        data['invoices'].append(dict(id=n,number=f'DEMO-{n:04}',day=str(day),total=total,
            paid_amount=paid,customer_id=n%29,sales_person_id=1+n%4,branch=['المقر','فرع العرض'][n%2],status='DELIVERED',is_draft=False))
        name = {3:'دبدوب وردى', 5:'بطانيه نجوم', 13:'بطانية  نجوم ', 14:'دبدوب وردى', 15:'', 17:'تغليف خاص'}.get(n,p['name'])
        link = {3:None,5:None,13:9999,14:None,15:None,17:None}.get(n,p['id'])
        data['items'].append(dict(id=n,invoice_id=n,product_id=link,product_name=name,manual_product=n==17,
                                  quantity=qty,unit_sale_price=price,unit_cost_price=p['cost_price'],line_total=total))
        data['payments'].append(dict(id=n,invoice_id=n,amount=paid-(10 if n==12 else 0)))
        if n%20==0:
            data['refunds'].append(dict(id=n,invoice_id=n,amount=20))
    data['stocks'] = [dict(id=p['id'],product_id=p['id'],available=28+p['id']*12) for p in products]
    return data

def snapshot():
    from backend.storage import file_snapshot, workspace
    if workspace.get():
        return file_snapshot()
    if MODE in ('file','pos'):
        raise ValueError('Import a file first')
    if MODE == 'clean':
        from backend.clean_work import load_clean
        return load_clean()
    if MODE == 'demo':
        return demo()
    engine = create_engine(checked_url('AMIRA_SOURCE_DSN','amira_reader',
                           {'amira_training_lab','amira_training_restore_test'}),
                           connect_args={'connect_timeout': 4}, hide_parameters=True)
    try:
        with engine.connect() as conn, conn.begin():
            conn.execute(text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY'))
            conn.execute(text("SET LOCAL statement_timeout = '8000ms'"))
            db, role = conn.execute(text('SELECT current_database(), current_user')).one()
            if role != 'amira_reader' or db not in {'amira_training_lab','amira_training_restore_test'}:
                raise RuntimeError('Source identity failed')
            result = {}
            for key, columns in QUERIES.items():
                id_column = {'products':'p.id','invoices':'i.id'}.get(key,'id')
                query = f'SELECT {columns} FROM public.{FROM[key]} ORDER BY {id_column} LIMIT {LIMIT+1}'
                rows = [dict(row) for row in conn.execute(text(query)).mappings()]
                if len(rows)>LIMIT:
                    raise RuntimeError('Source table exceeds snapshot bound')
                if len({row['id'] for row in rows}) != len(rows):
                    raise RuntimeError('Source identity is not unique')
                if key == 'invoices':
                    for row in rows:
                        row['day'] = row['day'].isoformat()
                result[key] = rows
            return result
    finally:
        engine.dispose()
