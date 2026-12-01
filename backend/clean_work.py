"""Publish an audited historical snapshot from a PostgreSQL plain-text COPY dump."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import csv
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile
from unicodedata import normalize as unicode_normalize
from zoneinfo import ZoneInfo

from ai_engine.pipeline import candidates_for, identity, normalize, name_evidence
from backend.catalog_groups import approved_targets as prior_groups, pair_key
from backend.prepare_client import suggested_category

DB = Path('runtime/amira-clean.sqlite3')
PRICES = {'AMR-PRD-000142': 600, 'AMR-PRD-000235': 1250,
          'AMR-PRD-000247': 350, 'AMR-PRD-000351': 350}
FIELDS = {
    'products': 'id sku name category_id sale_price cost_price',
    'categories': 'id name',
    'branches': 'id name',
    'invoices': 'id number created_at total subtotal discount_amount shipping_price paid_amount customer_id sales_person_id branch_id status is_draft',
    'invoice_items': 'id invoice_id product_id product_name manual_product quantity unit_sale_price unit_cost_price line_total',
    'payments': 'id invoice_id amount',
    'refunds': 'id invoice_id kind amount',
    'manual_product_suggestions': 'id invoice_id invoice_item_id name status product_id',
    'inventory_stocks': 'id product_id location_id quantity reserved_quantity',
    'inventory_counts': 'id',
    'inventory_movements': 'id',
    'inventory_transfers': 'id',
    'supplier_purchase_items': 'id',
    'supplier_purchases': 'id',
}
HEADER = re.compile(r'^COPY public\.(\w+) \(([^\n]+)\) FROM stdin;$')
ESCAPES = {'t': '\t', 'n': '\n', 'r': '\r', 'b': '\b', 'f': '\f', 'v': '\v', '\\': '\\'}

def unpack(value):
    if value == r'\N':
        return None

    def unescape(match):
        code = match[1]
        if code.startswith('x') and len(code) > 1:
            return chr(int(code[1:], 16))
        if code.isdigit():
            return chr(int(code, 8))
        return ESCAPES.get(code, code)

    return re.sub(r'\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)', unescape, value)

def read_dump(raw):
    """Read allowlisted cells only. SQL is never executed."""
    tables = {}
    lines = iter(raw.decode('utf-8-sig').replace('\r\n','\n').split('\n'))
    for line in lines:
        match = HEADER.fullmatch(line)
        if not match:
            continue
        table, cols = match.groups()
        columns = cols.split(', ')
        wanted = FIELDS.get(table, '').split()
        if wanted and table in tables:
            raise ValueError(f'Duplicate COPY block: {table}')
        projection = [(field, columns.index(field)) for field in wanted]
        rows = []
        for record in lines:
            if record == r'\.':
                break
            if projection:
                cells = record.split('\t')
                if len(cells) != len(columns):
                    raise ValueError(f'Invalid COPY field count: {table}')
                rows.append({field: unpack(cells[index]) for field, index in projection})
        else:
            raise ValueError(f'Unterminated COPY block: {table}')
        if wanted:
            if len({r['id'] for r in rows}) != len(rows):
                raise ValueError(f'Duplicate source ID: {table}')
            tables[table] = rows
    if missing := FIELDS.keys() - tables.keys():
        raise ValueError(f'Missing COPY blocks: {sorted(missing)}')
    return tables

def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)

def amount(value):
    return Decimal(str(value if value is not None else '0'))

def sku_key(value):
    return unicode_normalize('NFKC', value or '').strip().casefold()

def group(rows, key):
    result = defaultdict(list)
    for row in rows:
        result[key(row)].append(row)
    return result

def project(source):
    int_fields = {'id','customer_id','sales_person_id','product_id','invoice_id','location_id'}
    numeric = {'total','subtotal','discount_amount','shipping_price','paid_amount','amount','quantity',
               'unit_sale_price','unit_cost_price','line_total','sale_price','cost_price','reserved_quantity'}
    names = {r['id']: r['name'] for r in source['categories']}
    branches = {r['id']: r['name'] for r in source['branches']}
    data = {}
    for name, table in {'products':'products','invoices':'invoices','items':'invoice_items',
                        'payments':'payments','refunds':'refunds','stocks':'inventory_stocks'}.items():
        rows = []
        for original in source[table]:
            row = {}
            for key, value in original.items():
                if key in int_fields:
                    row[key] = int(value) if value is not None else None
                elif key in numeric:
                    row[key] = float(amount(value))
                elif key in ('manual_product','is_draft'):
                    row[key] = value == 't'
                elif key == 'created_at':
                    row['day'] = datetime.fromisoformat(value).astimezone(ZoneInfo('Africa/Cairo')).date().isoformat()
                elif key == 'category_id':
                    row['category'] = names.get(value)
                elif key == 'branch_id':
                    row['branch'] = branches.get(value)
                else:
                    row[key] = value
            rows.append(row)
        data[name] = sorted(rows, key=lambda row: row['id'])
    return data

# Product families inferred from explicit, recurring sales labels. The leading
# phrase takes priority over materials/components mentioned later in the label.
HEADS = {
    'عروض وباقات': 'عرض عروض',
    'غربال وهون': 'غربال غرابيل هون',
    'أكياس وتغليف': 'كيس كياس اكياس شنطه شنط قرطاس',
    'بالونات': 'بالون بالونات بلالين باللون بلون بلونات بلونه بالونه',
    'مصاحف': 'مصحف مصاحف',
}
AI_TERMS = {
    'ديكور وزينة': {'كونكريت','شمعدان','مبخره','طاره','زينه','كريستال','شمع'},
    'هدايا وألعاب': {'دبدوب','لعبه','العاب','بوكس','سبحه','كارت','توزيعات'},
    'ملابس ومفروشات': {'سلوبيت','سولبيت','بطانيه','ملابس','طاقيه','غطا'},
    'حلويات وضيافة': {'شيكولاته','شوكليت','ملبس','حمص','بنبونيره','بونبونيره'},
}
def category_rule(label):
    words = normalize(label).split()
    if not words:
        return None, ''
    head = words[0]
    for category, tokens in HEADS.items():
        if head not in tokens.split():
            continue
        if category in ('أكياس وتغليف','بالونات','مصاحف') and ('+' in label or any(
                token in words for token in ('بالحشو','جواها','جواه','محشيه','تشكيله'))):
            return None, ''
        return category, f'بادئة صريحة في اسم الصنف: {head}'
    return None, ''

def category_suggestions(label):
    tokens = set(normalize(label).split())
    suggestions = [{'category': category, 'reason': 'ألفاظ في اسم المنتج: ' + '، '.join(sorted(found))}
                   for category, vocabulary in AI_TERMS.items() if (found := tokens & vocabulary)]
    if '+' in (label or ''):
        suggestions.insert(0, {'category':'عروض وباقات', 'reason':'الوصف يجمع عدة مكونات؛ يلزم تأكيد نوع البيع'})
    return suggestions

def reconcile(data):
    lines = group(data['items'], lambda row: row['invoice_id'])
    receipts = group(data['payments'], lambda row: row['invoice_id'])
    returns = group(data['refunds'], lambda row: row['invoice_id'])
    result = []
    for row in data['invoices']:
        ident = row['id']
        total = amount(row['total'])
        line_sum = sum((amount(r['line_total']) for r in lines[ident]), Decimal())
        extended = sum((amount(r['quantity'])*amount(r['unit_sale_price']) for r in lines[ident]), Decimal())
        discount, shipping = amount(row['discount_amount']), amount(row['shipping_price'])
        refund = sum((amount(r['amount']) for r in returns[ident]), Decimal())
        paid = sum((amount(r['amount']) for r in receipts[ident]), Decimal())
        expected = line_sum - discount + shipping
        included = not row['is_draft'] and row['status'] != 'CANCELLED'
        product_gap, subtotal_gap = total - expected, amount(row['subtotal']) - line_sum
        receipt_gap = amount(row['paid_amount']) - paid
        result.append(dict(invoice_id=ident, number=row['number'], status=row['status'], included=included,
                           recorded_total=total, subtotal=row['subtotal'], line_sum=line_sum, extended=extended,
                           line_extension_gap=line_sum-extended, subtotal_gap=subtotal_gap, discount=discount,
                           shipping=shipping, recomputed_total=expected, raw_gap=total-line_sum,
                           unresolved_total_gap=product_gap, refund=refund, net_recorded=total-refund,
                           net_recomputed=expected-refund, recorded_paid=row['paid_amount'], receipts=paid,
                           net_receipts=paid-refund, receipt_gap=receipt_gap,
                           reason=('فرق فاتورة غير مفسر' if product_gap else
                                   'فرق الإجمالي مفسر بحقول الخصم والشحن' if total != line_sum else 'الإجمالي متطابق'),
                           receipt_reason='يتطلب مستند تحصيل' if receipt_gap else 'التحصيل متطابق'))
    return sorted(result, key=lambda row: (-max(abs(row['unresolved_total_gap']), abs(row['receipt_gap']),
                                               abs(row['subtotal_gap']), abs(row['line_extension_gap'])),
                                         -row['recorded_total'], row['invoice_id']))

def load_state(path):
    if path is None:
        return {}
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True) as conn:
        return json.loads(conn.execute('SELECT payload FROM os_runtime_state WHERE id=1').fetchone()[0])

def stock_import(path, skus):
    if path is None:
        return {}
    result = {}
    for row in csv_rows(path):
        if not row['quantity'].strip():
            continue
        found = skus[sku_key(row['sku'])]
        quantity = Decimal(row['quantity'])
        if (len(found) != 1 or not quantity.is_finite() or not 0 <= quantity <= 1_000_000_000
                or quantity != quantity.to_integral_value() or not row['evidence'].strip()
                or not row['as_of'].strip()):
            raise ValueError(f"Invalid authorized stock row: {row['sku']}")
        datetime.strptime(row['as_of'], '%Y-%m-%d')
        ident = found[0]['id']
        if ident in result:
            raise ValueError(f"Duplicate stock SKU: {row['sku']}")
        result[ident] = (int(quantity), row['evidence'].strip(), row['as_of'])
    return result

def csv_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))

def resolve(source, approvals, state, stock, ai):
    before = project(source)
    data = deepcopy(before)
    data['clean_mode'] = True
    catalog = {p['id']: p for p in data['products']}
    originals = {p['id']: p for p in before['products']}
    skus = group(catalog.values(), lambda row: sku_key(row['sku']))
    names = group(catalog.values(), lambda row: normalize(row['name']))
    prior = group(source['manual_product_suggestions'], lambda row: row['invoice_item_id'])
    review, ledger, price_flags = [], [], []
    sales = defaultdict(Decimal)
    active = {r['id'] for r in data['invoices'] if not r['is_draft'] and r['status'] != 'CANCELLED'}
    active_sales = lambda row: amount(row['line_total']) if row['invoice_id'] in active else Decimal()
    approved_targets = {}

    def record(table, ident, field, old, new, reason, evidence):
        if old != new:
            ledger.append(dict(table=table, source_id=ident, field=field, before=old, after=new,
                               reason=reason, evidence=evidence))

    def pending(kind, row, fingerprint, evidence, candidates=(), target='', initial=''):
        review.append(dict(kind=kind, source_id=row['id'], sku=row.get('sku',''),
                           invoice_id=row.get('invoice_id',''), original=row.get('product_name',row.get('name')),
                           sales=active_sales(row) if kind=='manual' else 0,
                           candidates=json_text(candidates), evidence=evidence, key=fingerprint,
                           target=target, value=initial, approve='', reason=''))

    def flag_price(value):
        if value <= 0:
            return 'صفر' if value == 0 else 'سالب'
        if value <= .01 or value >= 10000:
            return 'قيمة طرفية للمراجعة'
        return ''

    categories = Counter()
    for product in catalog.values():
        ident, old = product['id'], originals[product['id']]
        fingerprint = pair_key(old, old)
        product.update(name=' '.join((old['name'] or '').split()), original_name=old['name'],
                       normalized_name=normalize(old['name']))
        record('products', ident, 'name', old['name'], product['name'], 'تنظيف المسافات', 'اسم المصدر')
        record('products', ident, 'normalized_name', None, product['normalized_name'],
               'توحيد صيغة البحث', 'دالة normalize في المشروع')
        category, reason = old['category'], 'فئة موثقة في المصدر'
        previous = state.get('category_decisions', {}).get(str(ident), {})
        chosen = approvals.get(('category', ident))
        if previous.get('key') == fingerprint and previous.get('category'):
            category, reason = previous['category'], 'قرار تصنيف سابق مرتبط ببصمة المنتج'
        elif chosen and chosen['key'] == fingerprint:
            category, reason = chosen['value'], chosen['reason']
        if not category:
            category, reason = category_rule(old['name'])
        product['category'] = category
        if category:
            categories[category] += 1
        else:
            suggestions = category_suggestions(old['name'])
            if str(ident) in ai.get('categories', {}):
                suggestions.insert(0, ai['categories'][str(ident)])
            pending('category', old, fingerprint, 'الفئة تحتاج مراجعة الاسم أو بطاقة الصنف',
                    suggestions, initial=suggestions[0]['category'] if suggestions else '')
        record('products', ident, 'category', old['category'], category, 'تعيين الفئة', reason)

        if old['sku'] in PRICES and len(skus[sku_key(old['sku'])]) == 1:
            product['sale_price'] = PRICES[old['sku']]
            record('products', ident, 'sale_price', old['sale_price'], product['sale_price'],
                   'سعر بيع معتمد', f"ملف المراجعة المحلي كما ورد في الطلب: {old['sku']}")
        source_price, price = old['sale_price'], product['sale_price']
        if flag_price(source_price) or flag_price(price):
            price_flags.append(dict(source_id=ident, sku=old['sku'], name=old['name'], before=source_price,
                                    after=price, before_flag=flag_price(source_price), after_flag=flag_price(price)))
        cost = approvals.get(('cost', ident))
        verified = bool(cost and cost['key'] == fingerprint)
        product['cost_price'] = float(Decimal(cost['value'])) if verified else None
        product['cost_status'] = 'موثقة' if verified else 'قيد التحقق'
        record('products', ident, 'cost_price', old['cost_price'], product['cost_price'],
               product['cost_status'], cost['reason'] if verified else 'مستند تكلفة أو اعتماد غير متاح')
        if not verified:
            pending('cost', old, fingerprint, f"تكلفة المصدر: {old['cost_price']} | مطلوب مستند تكلفة")
        key = sku_key(old['sku'])
        if not key or len(skus[key]) > 1:
            pending('duplicate_sku', old, fingerprint, 'كود فارغ أو مكرر',
                    [{'id':p['id'],'sku':p['sku']} for p in skus[key] if p['id'] != ident])

    original_links = {r['id']: r for r in before['items']}
    unresolved = []
    for line in data['items']:
        old = original_links[line['id']]
        fingerprint = identity(old)
        ident = line['id']
        existing = line['product_id']
        chosen = approvals.get(('manual', ident))
        previous = state.get('reviews', {}).get(str(ident), {})
        documented = [r for r in prior[str(ident)] if r['status']=='approved'
                      and r['invoice_id']==str(line['invoice_id']) and r['product_id']
                      and int(r['product_id']) in catalog and normalize(r['name'])==normalize(line['product_name'])]
        targets = {int(r['product_id']) for r in documented}
        label = normalize(line['product_name'])
        codes = re.findall(r'(?<![\w-])AMR-PRD-\d+(?![\w-])', line['product_name'] or '', re.I)
        code_rows = skus[sku_key(codes[0])] if len(codes)==1 else []
        exact = names[label] if label else []
        target, reason = (existing, 'مرجع المنتج الموجود في بند المصدر') if existing in catalog else (None, '')
        if previous.get('state')=='approved' and previous.get('source_key')==fingerprint and previous.get('chosen') in catalog:
            target, reason = previous['chosen'], 'قرار ربط سابق مرتبط ببصمة البند'
        elif len(targets)==1:
            target, reason = next(iter(targets)), 'اقتراح مصدر معتمد: ' + ', '.join(r['id'] for r in documented)
        elif chosen and chosen['key']==fingerprint:
            target, reason = int(chosen['target']), chosen['reason']
        elif target is None and not documented and len(code_rows)==1:
            target, reason = code_rows[0]['id'], f'SKU فريد وصريح في وصف البند: {codes[0]}'
        elif (target is None and not codes and not documented and len(exact)==1
              and len([p for p in exact if len(skus[sku_key(p['sku'])])==1 and p['sku']])==1
              and len(label.split()) >= 2
              and '+' not in (line['product_name'] or '') and '+' not in (exact[0]['name'] or '')
              and ' '.join((line['product_name'] or '').split()) == exact[0]['name']):
            target, reason = exact[0]['id'], 'اسم كامل مطابق حرفيًا بعد ضبط المسافات، فريد بالكتالوج، وكوده فريد'
        line['original_product_id'] = existing
        line['product_id'] = target
        line['link_evidence'] = reason
        if target in catalog:
            sales[target] += active_sales(line)
        record('items', ident, 'product_id', existing, target, 'ربط تحليلي للمنتج', reason or 'لا يوجد رابط صالح')
        if target is None:
            unresolved.append(line)
        elif line['manual_product'] and existing not in catalog:
            approved_targets[ident] = target

    reporting = prior_groups(originals, state)
    for (kind, ident), decision in approvals.items():
        if kind == 'similar_name' and ident not in reporting:
            reporting[ident] = int(decision['target'])
    if reporting.keys() & set(reporting.values()):
        raise ValueError('Reporting links overlap. Select a single reference product per group.')
    for ident, target in reporting.items():
        catalog[ident]['reporting_target'] = target
        decision = approvals.get(('similar_name',ident), {})
        record('products', ident, 'reporting_target', None, target, 'تجميع تحليلي معتمد',
               decision.get('reason') or 'قرار تجميع سابق ببصمة زوج المنتجات')

    # Reports need a distinct label per SKU even when names are identical.
    for ident, product in catalog.items():
        key = sku_key(product['sku'])
        suffix = product['sku'] if key and len(skus[key]) == 1 else f"{product['sku'] or ''} #{ident}".strip()
        product['reporting_label'] = f"{product['name']} · {suffix}"

    # Retain exact and near catalog pairs for human review, never merge product rows.
    for pair in name_evidence(catalog, []):
        if pair['kind'] == 'catalog' and pair['source_id'] not in reporting:
            old = originals[pair['source_id']]
            target = originals[pair['reference_id']]
            pending('similar_name', old, pair_key(old,target), pair['match_type'],
                    [{'id':target['id'], 'name':target['name'], 'sku':target['sku'], 'score':pair['score']}],
                    target=target['id'])

    for line in unresolved:
        label = normalize(line['product_name'])
        choices = candidates_for(label,catalog)
        candidates = [dict(id=p['id'], name=p['name'], sku=p['sku'], score=100) for p in names[label] if label]
        candidates.extend(dict(c, sku=catalog[c['id']]['sku']) for c in choices
                          if c['id'] not in {p['id'] for p in candidates})
        for candidate in candidates:
            candidate['reason'] = 'اسم بحث مطابق' if candidate['score']==100 else 'تشابه نصي؛ راجع المكونات واللون والكمية'
        if str(line['id']) in ai.get('matches', {}):
            suggestion = ai['matches'][str(line['id'])]
            if any(c['id']==suggestion['id'] for c in candidates):
                for candidate in candidates:
                    if candidate['id']==suggestion['id']:
                        candidate['ai_reason'] = suggestion['reason']
        pending('manual' if line['manual_product'] else 'unlinked', line, identity(original_links[line['id']]),
                'تأكيد SKU أو مستند الصنف مطلوب', candidates)

    source_stock = group(before['stocks'], lambda row: row['product_id'])
    data['stocks'] = []
    for ident, product in catalog.items():
        source_rows = source_stock[ident]
        if ident in stock:
            available, evidence, as_of = stock[ident]
            approved = dict(product_id=ident, id=ident, available=available, evidence=evidence, as_of=as_of)
        elif (source_rows and len({r['location_id'] for r in source_rows})==len(source_rows)
              and all(r['location_id'] is not None and 0 <= r['reserved_quantity'] <= r['quantity']
                      and r['quantity'].is_integer() and r['reserved_quantity'].is_integer() for r in source_rows)):
            approved = dict(id=ident, product_id=ident,
                            available=sum(r['quantity']-r['reserved_quantity'] for r in source_rows),
                            evidence='inventory_stocks IDs: ' + ', '.join(str(r['id']) for r in source_rows))
        else:
            approved = None
        if approved:
            data['stocks'].append(approved)
            record('products', ident, 'available_stock', None, approved['available'], 'رصيد موثق', approved['evidence'])
        product['available_stock'] = approved['available'] if approved else None

    invoice_numbers = {i['id']:i['number'] for i in data['invoices']}
    for row in review:
        row['invoice_number'] = invoice_numbers.get(row['invoice_id'], '')
        if row['kind'] not in ('manual','unlinked'):
            row['sales'] = sales[row['source_id']]
    review.sort(key=lambda row: (-row['sales'], row['kind'], row['source_id']))
    for row in price_flags:
        row['sales'] = sales[row['source_id']]
    price_flags.sort(key=lambda row: (-row['sales'],row['source_id']))
    historical_price_flags = []
    for line in data['items']:
        unit_price = line['unit_sale_price']
        product = catalog.get(line['product_id'])
        published_price = product['sale_price'] if product else None
        flag = flag_price(unit_price)
        if not flag and published_price and published_price > 0 and abs(unit_price-published_price) > .4*published_price:
            flag = 'أكثر من ٤٠٪ عن سعر الكتالوج الحالي؛ راجع الكمية والباقة والخصم'
        if flag:
            historical_price_flags.append(dict(source_id=line['id'], invoice_id=line['invoice_id'],
                 invoice_number=invoice_numbers.get(line['invoice_id'], ''), name=line['product_name'],
                 sku=product['sku'] if product else '', unit_price=unit_price, catalog_price=published_price,
                 flag=flag, sales=active_sales(line)))
    historical_price_flags.sort(key=lambda row: (-row['sales'],row['source_id']))
    data['categories'] = [{'name': name, 'products': count} for name,count in sorted(categories.items())]
    inventory = [dict(sku=p['sku'],quantity='',as_of='',evidence='') for p in
                 sorted(catalog.values(),key=lambda row: (-sales[row['id']],row['sku'])) if p['available_stock'] is None]
    rec = reconcile(data)
    scoped = [r for r in rec if r['included']]
    manual_before = [r for r in before['items'] if r['manual_product']]
    manual_after = [r for r in data['items'] if r['manual_product']]
    for old, new in zip(manual_before,manual_after,strict=True):
        if old['id'] != new['id'] or old['line_total'] != new['line_total']:
            raise ValueError('Manual line control failed')
    controls = {
        'source_counts': {k:len(v) for k,v in source.items()},
        'categories_before':sum(bool(p['category']) for p in before['products']),
        'categories_after':sum(categories.values()), 'category_counts':dict(categories),
        'legacy_category_suggestions':sum(bool(suggested_category(p['name'])) for p in before['products'] if not p['category']),
        'legacy_provisional_active_lines':sum(r['invoice_id'] in active and r['product_id'] in originals
            and bool(suggested_category(originals[r['product_id']]['name']))
            and not originals[r['product_id']]['category'] for r in before['items']),
        'active_manual_total':sum(r['invoice_id'] in active for r in manual_before),
        'manual_total':len(manual_before),
        'manual_linked_active_before':sum(r['invoice_id'] in active and r['product_id'] in catalog for r in manual_before),
        'manual_linked_active_after':sum(r['invoice_id'] in active and r['product_id'] in catalog for r in manual_after),
        'manual_linked_all_before':sum(r['product_id'] in catalog for r in manual_before),
        'manual_linked_all_after':sum(r['product_id'] in catalog for r in manual_after),
        'manual_linked_new':len(approved_targets),
        'manual_pending_active_value':str(sum((active_sales(r) for r in manual_after if r['product_id'] is None),Decimal())),
        'review_counts':dict(Counter(r['kind'] for r in review)),
        'known_cost_products':sum(p['cost_price'] is not None for p in catalog.values()),
        'known_historical_line_costs':0,
        'known_stock_products':len(data['stocks']),
        'active_invoice_count':len(scoped), 'active_line_count':sum(r['invoice_id'] in active for r in data['items']),
        'active_sales':str(sum(r['recorded_total'] for r in scoped)),
        'active_line_sales':str(sum(r['line_sum'] for r in scoped)),
        'raw_invoice_gap':str(sum(r['raw_gap'] for r in scoped)),
        'discount':str(sum(r['discount'] for r in scoped)), 'shipping':str(sum(r['shipping'] for r in scoped)),
        'unresolved_invoice_gap':str(sum(r['unresolved_total_gap'] for r in scoped)),
        'invoice_gap_count':sum(bool(r['unresolved_total_gap']) for r in scoped),
        'subtotal_gap_count':sum(bool(r['subtotal_gap']) for r in scoped),
        'extension_gap_count':sum(bool(r['line_extension_gap']) for r in scoped),
        'receipt_gap':str(sum(r['receipt_gap'] for r in scoped)),
        'receipt_gap_count':sum(bool(r['receipt_gap']) for r in scoped),
        'refunds': str(sum(r['refund'] for r in scoped)),
        'historical_price_flags':len(historical_price_flags),
        'price_flags_before':sum(bool(row['before_flag']) for row in price_flags),
        'price_flags_after':sum(bool(row['after_flag']) for row in price_flags),
        'prices':{p['sku']:{'before': originals[p['id']]['sale_price'],'after':p['sale_price']}
                  for p in catalog.values() if p['sku'] in PRICES},
    }
    for table in ('invoices','payments','refunds'):
        if data[table]!=before[table]:
            raise ValueError(f'Source controls changed: {table}')
    for old, new in zip(before['items'],data['items'],strict=True):
        if any(new[key]!=value for key,value in old.items() if key!='product_id'):
            raise ValueError('An original invoice line field changed')
    return data, ledger, review, rec, price_flags, historical_price_flags, inventory, controls

def load_approvals(path, data, current):
    if path is None:
        return
    products = {p['id']:p for p in data['products']}
    items = {r['id']:r for r in data['items']}
    seen = set()
    for row in csv_rows(path):
        if row['approve'].strip().casefold() not in ('yes','نعم'):
            continue
        kind, ident = row['kind'], int(row['source_id'])
        decision = {key:row[key].strip() for key in ('key','target','value','reason')}
        product = products.get(ident)
        item = items.get(ident)
        if kind in ('manual','unlinked') and item and int(decision['target'] or 0) in products:
            expected = identity(item)
            kind = 'manual'
        elif kind == 'similar_name' and product and int(decision['target'] or 0) in products:
            target = products[int(decision['target'])]
            if ident == target['id']:
                raise ValueError(f'Cannot group a product with itself: {ident}')
            expected = pair_key(product,target)
        elif kind in ('category','cost') and product and decision['value']:
            expected = pair_key(product,product)
            if kind=='cost':
                value = Decimal(decision['value'])
                if not value.is_finite() or not 0 <= value <= 1_000_000_000:
                    raise ValueError(f'Invalid approved cost: {ident}')
            elif len(decision['value']) > 80:
                raise ValueError(f'Category must be at most 80 characters: {ident}')
        else:
            raise ValueError(f'Unsupported or invalid approval: {kind} {ident}')
        key = (kind, ident)
        if key in seen or expected!=decision['key'] or len(decision['reason']) < 3:
            raise ValueError(f'Duplicate, stale or unexplained approval: {kind} {ident}')
        current[key] = decision
        seen.add(key)

def load_clean(path=None):
    path = Path(path or os.getenv('AMIRA_CLEAN_DB') or DB)
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True) as conn:
        return json.loads(conn.execute("SELECT payload FROM publication WHERE name='dataset'").fetchone()[0])

def write_reports(destination, reports):
    destination.mkdir(parents=True, exist_ok=True)
    for name, rows in reports.items():
        with NamedTemporaryFile(dir=destination, delete=False, mode='w',
                                encoding='utf-8-sig' if name.endswith('.csv') else 'utf-8', newline='') as stream:
            temp = Path(stream.name)
            if name.endswith('.csv'):
                if rows:
                    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(rows)
            else:
                json.dump(rows, stream, ensure_ascii=False, indent=2)
        try:
            temp.replace(destination/name)
        finally:
            temp.unlink(missing_ok=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dump', type=Path)
    parser.add_argument('--db', type=Path, default=DB)
    parser.add_argument('--reports', type=Path, default=Path('review-clean'))
    parser.add_argument('--approvals', type=Path)
    parser.add_argument('--prior-state', type=Path, help='SQLite results store containing os_runtime_state')
    parser.add_argument('--stock', type=Path, help='Approved on-hand quantities with as-of date and evidence')
    parser.add_argument('--ai-suggestions', type=Path, default=Path('review-inputs/ai-suggestions.json'))
    args = parser.parse_args()
    raw = args.dump.read_bytes()
    source = read_dump(raw)
    before = project(source)
    ai = json.loads(args.ai_suggestions.read_text(encoding='utf-8')) if args.ai_suggestions.exists() else {}
    args.db.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(args.db, timeout=30) as conn:
        conn.execute('BEGIN IMMEDIATE')
        conn.execute('CREATE TABLE IF NOT EXISTS publication (name TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        previous = dict(conn.execute('SELECT name,payload FROM publication'))
        fingerprint = sha256(raw).hexdigest()
        if 'source_sha256' in previous and json.loads(previous['source_sha256']) != fingerprint:
            raise ValueError('This work database belongs to another source dump. Choose a new --db.')
        approvals = {(kind, ident):row for kind,ident,row in json.loads(previous.get('approvals','[]'))}
        load_approvals(args.approvals, before, approvals)
        state = load_state(args.prior_state) if args.prior_state else json.loads(previous.get('prior_state','{}'))
        # Save only decision fields consumed by this publication.
        state = {k:v for k,v in state.items() if k in ('reviews','category_decisions','catalog_group_decisions')}
        prior_stocks = {int(k):v for k,v in json.loads(previous.get('approved_stock','{}')).items()}
        prior_stocks.update(stock_import(args.stock, group(before['products'],lambda p:sku_key(p['sku']))))
        if ai.get('source_sha256') != fingerprint:
            ai = {}
        data, ledger, reviews, rec, flags, historical_flags, inventory, controls = resolve(source, approvals, state, prior_stocks, ai)
        controls['source_sha256'] = fingerprint
        controls['ai_category_suggestions'] = len(ai.get('categories', {}))
        controls['ai_match_suggestions'] = len(ai.get('matches', {}))
        reports = {
            'review-queue.csv':reviews, 'price-exceptions.csv':flags, 'inventory-template.csv':inventory,
            'invoice-reconciliation.csv':rec, 'changes.csv':ledger, 'summary.json':controls,
            'historical-price-exceptions.csv':historical_flags,
        }
        records = dict(source_sha256=fingerprint, source=source, dataset=data, prior_state=state,
                       approvals=[(k,i,row) for (k,i),row in sorted(approvals.items())],
                       approved_stock=prior_stocks, changes=ledger, reviews=reviews, summary=controls,
                       invoice_reconciliation=rec, price_exceptions=flags, historical_price_exceptions=historical_flags,
                       categories=data['categories'])
        # Decimals in the audit and reports are canonical strings, never rounded floats.
        conn.executemany('INSERT INTO publication VALUES (?,?) ON CONFLICT(name) DO UPDATE SET payload=excluded.payload',
                         ((key,json.dumps(value,ensure_ascii=False,sort_keys=True,default=str,allow_nan=False))
                          for key,value in records.items()))
        conn.commit()
        write_reports(args.reports, reports)
    print(json_text(controls))

if __name__ == '__main__':
    main()
