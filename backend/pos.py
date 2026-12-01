"""Local POS operations. Money is stored in piastres and stock in thousandths of a unit."""
from collections import Counter
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import sqlite3
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(prefix='/api/pos')
SCHEMA = """
CREATE TABLE IF NOT EXISTS product (
 id TEXT PRIMARY KEY, sku TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
 price INTEGER NOT NULL CHECK(price >= 0), stock INTEGER NOT NULL CHECK(stock >= 0)
);
CREATE TABLE IF NOT EXISTS component (
 bundle TEXT NOT NULL REFERENCES product(id), part TEXT NOT NULL REFERENCES product(id),
 quantity INTEGER NOT NULL CHECK(quantity > 0), PRIMARY KEY(bundle,part)
);
CREATE TABLE IF NOT EXISTS shift (
 id INTEGER PRIMARY KEY, opening INTEGER NOT NULL, opened TEXT DEFAULT CURRENT_TIMESTAMP,
 closed TEXT, counted INTEGER, expected INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_shift ON shift((1)) WHERE closed IS NULL;
CREATE TABLE IF NOT EXISTS receipt (
 id INTEGER PRIMARY KEY, request_key TEXT UNIQUE NOT NULL, request_body TEXT NOT NULL,
 shift_id INTEGER NOT NULL REFERENCES shift(id), method TEXT NOT NULL,
 total INTEGER NOT NULL, lines TEXT NOT NULL, movement TEXT NOT NULL,
 created TEXT DEFAULT CURRENT_TIMESTAMP, refunded TEXT, refund_shift INTEGER REFERENCES shift(id)
);
CREATE TABLE IF NOT EXISTS stock_adjustment (
 id INTEGER PRIMARY KEY, product_id TEXT NOT NULL REFERENCES product(id),
 previous INTEGER NOT NULL, counted INTEGER NOT NULL, reason TEXT NOT NULL,
 created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS setup (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS purchase_order (
 id INTEGER PRIMARY KEY, request_key TEXT NOT NULL UNIQUE, supplier TEXT NOT NULL,
 product_id TEXT NOT NULL REFERENCES product(id), ordered INTEGER NOT NULL CHECK(ordered>0),
 unit_cost INTEGER NOT NULL CHECK(unit_cost>=0), received INTEGER NOT NULL DEFAULT 0,
 created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, cancelled TEXT,
 CHECK(received BETWEEN 0 AND ordered)
);
CREATE TABLE IF NOT EXISTS purchase_delivery (
 id INTEGER PRIMARY KEY, request_key TEXT NOT NULL UNIQUE,
 order_id INTEGER NOT NULL REFERENCES purchase_order(id),
 quantity INTEGER NOT NULL CHECK(quantity>0), created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

@contextmanager
def transaction(write=False):
    local = os.environ.get('LOCALAPPDATA')
    default = str(Path(local)/'AmiraPOS-Operations.sqlite3') if local and os.environ.get('AMIRA_MODE')=='real' else 'runtime/pos.sqlite3'
    path = Path(os.environ.get('AMIRA_POS_DB', default)).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, isolation_level=None, timeout=8)
    db.row_factory = sqlite3.Row
    try:
        db.execute('PRAGMA foreign_keys = ON')
        db.executescript(SCHEMA)
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()

def active_shift(db):
    return db.execute('SELECT * FROM shift WHERE closed IS NULL').fetchone()

def require_shift(db):
    shift = active_shift(db)
    if shift is None:
        raise HTTPException(409, 'shift_required')
    return shift

def parts(db, product_id):
    return {row['part']: row['quantity'] for row in db.execute(
        'SELECT part,quantity FROM component WHERE bundle=?', (product_id,)
    )} or {product_id: 1}

def expected_cash(db, shift):
    sales = db.execute("SELECT COALESCE(SUM(total),0) FROM receipt WHERE shift_id=? AND method='cash'", (shift['id'],)).fetchone()[0]
    refunds = db.execute("SELECT COALESCE(SUM(total),0) FROM receipt WHERE refund_shift=? AND method='cash'", (shift['id'],)).fetchone()[0]
    return shift['opening'] + sales - refunds

def receipt_data(row):
    return {**dict(row), 'lines':json.loads(row['lines']), 'movement':json.loads(row['movement'])}

class Cash(BaseModel):
    amount: int = Field(ge=0, le=100_000_000)

class Line(BaseModel):
    id: str = Field(min_length=1,max_length=80)
    quantity: int = Field(ge=1,le=1000)

class Checkout(BaseModel):
    request_key: str = Field(min_length=8,max_length=96)
    method: Literal['cash','card']
    lines: list[Line] = Field(min_length=1,max_length=100)

@router.get('')
def state():
    with transaction() as db:
        rows = [dict(row) for row in db.execute('SELECT * FROM product ORDER BY name')]
        stocks = {row['id']:row['stock'] for row in rows}
        components = {}
        for row in db.execute('SELECT bundle,part,quantity FROM component'):
            components.setdefault(row['bundle'], {})[row['part']] = row['quantity']
        for row in rows:
            recipe = components.get(row['id'])
            row['bundle'] = bool(recipe)
            row['available'] = min(stocks[key] // (quantity * 1000) for key,quantity in recipe.items()) if recipe else row['stock'] // 1000
        shift = active_shift(db)
        receipts = [receipt_data(row) for row in db.execute('SELECT * FROM receipt ORDER BY id DESC LIMIT 20')]
        configured = db.execute("SELECT value FROM setup WHERE key='source'").fetchone()
        return {'products':rows,'shift':{**dict(shift),'expected':expected_cash(db,shift)} if shift else None,
                'receipts':receipts,'source':configured['value'] if configured else None}

@router.post('/demo')
def seed_demo():
    if os.environ.get('AMIRA_MODE')=='real':
        raise HTTPException(409,'demo_requires_separate_workspace')
    with transaction(write=True) as db:
        source = db.execute("SELECT value FROM setup WHERE key='source'").fetchone()
        if source:
            if source['value']=='demo':
                return {'ok':True}
            raise HTTPException(409,'already_initialized')
        db.executemany('INSERT INTO product VALUES(?,?,?,?,?)',[
            ('box','BOX','علبة سبوع',6000,8000), ('ribbon','RIB','شريط زينة',2500,12000),
            ('bundle','BUNDLE','باقة سبوع',9900,0)])
        db.executemany('INSERT INTO component VALUES(?,?,?)',[('bundle','box',1),('bundle','ribbon',2)])
        db.execute("INSERT INTO setup VALUES('source','demo')")
    return {'ok':True}

@router.post('/shifts')
def open_shift(body:Cash):
    with transaction(write=True) as db:
        if active_shift(db):
            raise HTTPException(409,'shift_already_open')
        if not db.execute('SELECT 1 FROM product LIMIT 1').fetchone():
            raise HTTPException(409,'inventory_required')
        key = db.execute('INSERT INTO shift(opening) VALUES(?)', (body.amount,)).lastrowid
    return {'id':key}

@router.post('/shifts/close')
def close_shift(body:Cash):
    with transaction(write=True) as db:
        shift = require_shift(db)
        expected = expected_cash(db,shift)
        db.execute('UPDATE shift SET closed=CURRENT_TIMESTAMP,counted=?,expected=? WHERE id=?',
                   (body.amount,expected,shift['id']))
        return {'expected':expected,'counted':body.amount,'difference':body.amount-expected}

@router.post('/checkout')
def checkout(body:Checkout):
    request = json.dumps(body.model_dump(exclude={'request_key'}),sort_keys=True)
    with transaction(write=True) as db:
        previous = db.execute('SELECT * FROM receipt WHERE request_key=?',(body.request_key,)).fetchone()
        if previous:
            if previous['request_body'] != request:
                raise HTTPException(409,'request_conflict')
            return receipt_data(previous)
        shift = require_shift(db)
        movement = Counter()
        details = []
        total = 0
        for line in body.lines:
            product = db.execute('SELECT * FROM product WHERE id=?',(line.id,)).fetchone()
            if product is None:
                raise HTTPException(422,'product_not_found')
            for product_id, count in parts(db,line.id).items():
                movement[product_id] += count * line.quantity * 1000
            total += line.quantity * product['price']
            details.append({'id':line.id,'name':product['name'],'quantity':line.quantity,'price':product['price']})
        for product_id, quantity in movement.items():
            changed = db.execute('UPDATE product SET stock=stock-? WHERE id=? AND stock>=?',
                                 (quantity,product_id,quantity)).rowcount
            if not changed:
                raise HTTPException(409,'insufficient_stock')
        key = db.execute('INSERT INTO receipt(request_key,request_body,shift_id,method,total,lines,movement) VALUES(?,?,?,?,?,?,?)',
                         (body.request_key,request,shift['id'],body.method,total,json.dumps(details,ensure_ascii=False),json.dumps(movement))).lastrowid
        return receipt_data(db.execute('SELECT * FROM receipt WHERE id=?',(key,)).fetchone())

@router.post('/receipts/{key}/refund')
def refund(key:int):
    with transaction(write=True) as db:
        row = db.execute('SELECT * FROM receipt WHERE id=?',(key,)).fetchone()
        if row is None:
            raise HTTPException(404,'receipt_not_found')
        if row['refunded']:
            return receipt_data(row)
        shift = require_shift(db)
        for product_id,quantity in json.loads(row['movement']).items():
            db.execute('UPDATE product SET stock=stock+? WHERE id=?',(quantity,product_id))
        db.execute('UPDATE receipt SET refunded=CURRENT_TIMESTAMP,refund_shift=? WHERE id=?',(shift['id'],key))
        return receipt_data(db.execute('SELECT * FROM receipt WHERE id=?',(key,)).fetchone())

class Recipe(BaseModel):
    sku: str = Field(min_length=1,max_length=80)
    name: str = Field(min_length=1,max_length=140)
    price: int = Field(ge=0,le=100_000_000)
    components: list[Line] = Field(min_length=1,max_length=30)

@router.post('/bundles')
def create_bundle(body:Recipe):
    sku, name = body.sku.strip(), body.name.strip()
    if not sku or not name:
        raise HTTPException(422,'invalid_bundle')
    with transaction(write=True) as db:
        if not db.execute("SELECT 1 FROM setup WHERE key='source'").fetchone():
            raise HTTPException(409,'inventory_required')
        if db.execute('SELECT 1 FROM product WHERE sku=? COLLATE NOCASE',(sku,)).fetchone():
            raise HTTPException(409,'sku_exists')
        counts = Counter()
        for item in body.components:
            if not db.execute('SELECT 1 FROM product WHERE id=?',(item.id,)).fetchone() or db.execute(
                'SELECT 1 FROM component WHERE bundle=?',(item.id,)
            ).fetchone():
                raise HTTPException(422,'invalid_component')
            counts[item.id] += item.quantity
        key = 'bundle-'+uuid4().hex
        db.execute('INSERT INTO product VALUES(?,?,?,?,?)',(key,sku,name,body.price,0))
        db.executemany('INSERT INTO component VALUES(?,?,?)',((key,part,quantity) for part,quantity in counts.items()))
    return {'id':key}


class StockCount(BaseModel):
    id: str = Field(min_length=1,max_length=80)
    expected: int = Field(ge=0,le=100_000_000_000)
    counted: int = Field(ge=0,le=100_000_000_000)
    reason: str = Field(min_length=3,max_length=160)

@router.post('/inventory/count')
def count_inventory(body:StockCount):
    reason=body.reason.strip()
    if len(reason)<3:
        raise HTTPException(422,'reason_required')
    with transaction(write=True) as db:
        row=db.execute('SELECT stock FROM product WHERE id=?',(body.id,)).fetchone()
        if row is None or db.execute('SELECT 1 FROM component WHERE bundle=?',(body.id,)).fetchone():
            raise HTTPException(422,'invalid_component')
        if row['stock']!=body.expected:
            raise HTTPException(409,'stock_changed')
        if body.counted!=body.expected:
            db.execute('UPDATE product SET stock=? WHERE id=?',(body.counted,body.id))
            db.execute('INSERT INTO stock_adjustment(product_id,previous,counted,reason) VALUES(?,?,?,?)',
                       (body.id,body.expected,body.counted,reason))
    return {'stock':body.counted}

@router.get('/inventory')
def inventory():
    with transaction() as db:
        stock=[dict(row) for row in db.execute('SELECT id,sku,name,stock FROM product p WHERE NOT EXISTS (SELECT 1 FROM component WHERE bundle=p.id) ORDER BY name')]
        changes=[dict(row) for row in db.execute(
            'SELECT a.*, p.name FROM stock_adjustment a JOIN product p ON p.id=a.product_id ORDER BY a.id DESC LIMIT 20')]
    return {'items':stock,'adjustments':changes}

@router.get('/summary')
def summary():
    cairo=ZoneInfo('Africa/Cairo')
    today=datetime.now(cairo).date()
    start=today-timedelta(days=6)
    cutoff=datetime.combine(start,time.min,cairo).astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
    def local_day(timestamp):
        return datetime.fromisoformat(timestamp).replace(tzinfo=timezone.utc).astimezone(cairo).date().isoformat()
    days={(start+timedelta(days=i)).isoformat():0 for i in range(7)}
    today_key=today.isoformat()
    with transaction() as db:
        source=db.execute("SELECT value FROM setup WHERE key='source'").fetchone()
        base_count=db.execute('SELECT COUNT(*) FROM product p WHERE NOT EXISTS (SELECT 1 FROM component WHERE bundle=p.id)').fetchone()[0]
        zero_count=db.execute('SELECT COUNT(*) FROM product p WHERE stock<1000 AND NOT EXISTS (SELECT 1 FROM component WHERE bundle=p.id)').fetchone()[0]
        sales=refunds=receipt_count=0
        for row in db.execute('SELECT total,created,refunded FROM receipt WHERE created>=? OR refunded>=?',(cutoff,cutoff)):
            sold=local_day(row['created'])
            if sold in days:
                days[sold]+=row['total']
            if sold==today_key:
                sales+=row['total']
                receipt_count+=1
            if row['refunded']:
                refunded=local_day(row['refunded'])
                if refunded in days:
                    days[refunded]-=row['total']
                if refunded==today_key:
                    refunds+=row['total']
        shift=active_shift(db)
        return {'source':source['value'] if source else None,'products':base_count,'unavailable':zero_count,
                'sales':sales,'refunds':refunds,'receipt_count':receipt_count,'shift_open':shift is not None,
                'expected_cash':expected_cash(db,shift) if shift else None,
                'trend':[{'label':day,'value':net/100} for day,net in days.items()]}

class Purchase(BaseModel):
    request_key: str = Field(min_length=8, max_length=96)
    supplier: str = Field(min_length=1, max_length=120, pattern=r'\S')
    product_id: str = Field(min_length=1, max_length=80)
    ordered: int = Field(gt=0, le=100000)
    unit_cost: int = Field(ge=0, le=100000000)


class Delivery(BaseModel):
    request_key: str = Field(min_length=8, max_length=96)
    quantity: int = Field(gt=0, le=100000)


@router.post('/purchases')
def order_purchase(body: Purchase):
    supplier = body.supplier.strip()
    values = (supplier, body.product_id, body.ordered, body.unit_cost)
    with transaction(write=True) as db:
        previous = db.execute('SELECT * FROM purchase_order WHERE request_key=?', (body.request_key,)).fetchone()
        if previous:
            if tuple(previous[field] for field in ('supplier', 'product_id', 'ordered', 'unit_cost')) != values:
                raise HTTPException(409, 'request_conflict')
            return {'id': previous['id']}
        item = db.execute('SELECT id FROM product WHERE id=? AND id NOT IN (SELECT bundle FROM component)', (body.product_id,)).fetchone()
        if item is None:
            raise HTTPException(422, 'product_not_found')
        key = db.execute('INSERT INTO purchase_order(request_key,supplier,product_id,ordered,unit_cost) VALUES(?,?,?,?,?)',
                         (body.request_key, *values)).lastrowid
        return {'id': key}


@router.post('/purchases/{key}/receive')
def receive_purchase(key: int, body: Delivery):
    with transaction(write=True) as db:
        previous = db.execute('SELECT order_id,quantity FROM purchase_delivery WHERE request_key=?', (body.request_key,)).fetchone()
        if previous:
            if tuple(previous) != (key, body.quantity):
                raise HTTPException(409, 'request_conflict')
            return {'id': key}
        order = db.execute('SELECT * FROM purchase_order WHERE id=?', (key,)).fetchone()
        if order is None:
            raise HTTPException(404, 'purchase_not_found')
        if order['cancelled'] or order['received'] + body.quantity > order['ordered']:
            raise HTTPException(409, 'quantity_exceeds_order')
        db.execute('UPDATE purchase_order SET received=received+? WHERE id=?', (body.quantity, key))
        db.execute('UPDATE product SET stock=stock+? WHERE id=?', (body.quantity*1000, order['product_id']))
        db.execute('INSERT INTO purchase_delivery(request_key,order_id,quantity) VALUES(?,?,?)',
                   (body.request_key, key, body.quantity))
        return {'id': key}


@router.post('/purchases/{key}/cancel')
def cancel_purchase(key: int):
    with transaction(write=True) as db:
        changed = db.execute(
            'UPDATE purchase_order SET cancelled=COALESCE(cancelled,CURRENT_TIMESTAMP) WHERE id=? AND received<ordered',
            (key,)).rowcount
        if not changed:
            raise HTTPException(409, 'purchase_closed')
        return {'id': key}


@router.get('/cycle')
def cycle_endpoint(lead_days: int = Query(7, ge=0, le=365), safety_units: int = Query(0, ge=0, le=100000)):
    return retail_cycle(lead_days, safety_units)


def retail_cycle(lead_days=7, safety_units=0):
    review_days = 7
    # Include the previous 30 complete Cairo business days.
    cairo = ZoneInfo('Africa/Cairo')
    today = datetime.now(cairo).date()
    def boundary(day):
        return datetime.combine(day, time.min, cairo).astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
    since, until = boundary(today-timedelta(days=30)), boundary(today)
    sold, returned = Counter(), Counter()
    gross = refunds = 0
    with transaction() as db:
        for sale in db.execute('SELECT total,created,refunded,movement FROM receipt WHERE created>=? OR refunded>=?', (since, since)):
            movement = json.loads(sale['movement'])
            if since <= sale['created'] < until:
                gross += sale['total']
                sold.update(movement)
            if sale['refunded'] and since <= sale['refunded'] < until:
                refunds += sale['total']
                returned.update(movement)
        inbound = dict(db.execute('SELECT product_id,SUM(ordered-received) FROM purchase_order WHERE cancelled IS NULL GROUP BY product_id'))
        items = [dict(row) for row in db.execute(
            'SELECT id,sku,name,stock FROM product WHERE id NOT IN (SELECT bundle FROM component) ORDER BY name')]
        orders = [dict(row) for row in db.execute("""
            SELECT o.id,o.supplier,o.ordered,o.received,o.created,o.cancelled,o.unit_cost,p.name
            FROM purchase_order o JOIN product p ON p.id=o.product_id
            ORDER BY (o.cancelled IS NULL AND o.received<o.ordered) DESC, o.id DESC LIMIT 100
        """)]
        deliveries = [dict(row) for row in db.execute(
            'SELECT id,order_id,quantity,created FROM purchase_delivery ORDER BY id DESC LIMIT 20')]
    for item in items:
        key = item['id']
        item['sold'] = sold[key] / 1000
        item['returned'] = returned[key] / 1000
        item['incoming'] = inbound.get(key, 0)
        demand = max(0, sold[key]-returned[key]) / 1000 / 30
        item['cover'] = round(item['stock']/1000/demand, 1) if demand else None
        available = item['stock']/1000
        target = math.ceil(demand*(lead_days+review_days)) + safety_units
        item['daily_demand'] = demand
        item['target'] = target
        item['lead_shortfall'] = max(0, math.ceil(demand*lead_days-available))
        item['suggested'] = max(0, math.ceil(target-available-item['incoming']))
    return {'gross': gross, 'refunds': refunds, 'items': items, 'orders': orders, 'deliveries': deliveries,
            'lead_days': lead_days, 'review_days': review_days, 'safety_units': safety_units}


@router.get('/command')
def command_center():
    cycle = retail_cycle()
    operations = summary()
    items = cycle['items']
    attention = sorted(
        (item for item in items if item['suggested'] or item['lead_shortfall']),
        key=lambda item: (-item['lead_shortfall'], -item['suggested'], item['name']),
    )
    with transaction() as db:
        open_orders = db.execute('SELECT COUNT(*) FROM purchase_order WHERE cancelled IS NULL AND received<ordered').fetchone()[0]
    return {'operations': operations, 'open_orders': open_orders,
            'replenishment_count': sum(item['suggested'] > 0 for item in items), 'attention': attention[:5]}
