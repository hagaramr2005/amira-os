"""Store brief, report drill-down and the bounded facts behind «مساعد المتجر».

Everything here is read-only. Numbers come from fixed, named queries; nothing is built from user text.
"""
from collections import Counter
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from ai_engine.pipeline import identity
from backend.catalog_groups import approved_targets
from backend.prepare_client import approved_categories, suggested_category

CAIRO = ZoneInfo('Africa/Cairo')
_DIGITS = str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')
PAGE = 25


def ar(value, decimals=0):
    """Arabic-Indic digits with ٬ separators, matching the interface formatting."""
    text = f'{value:,.{decimals}f}'.replace(',', '٬')
    if decimals:
        text = text.rstrip('0').rstrip('.')
    return text.translate(_DIGITS)


def count_noun(n, one, two, few, many):
    """Arabic counted noun: واحد / اثنين / ٣-١٠ جمع قلة / بعد كده مفرد. e.g. ٥ بنود، ١١ بند."""
    if n == 1:
        return one
    if n == 2:
        return two
    return f'{ar(n)} {few if 3 <= n <= 10 else many}'


def items_text(n):
    return count_noun(n, 'بند واحد', 'بندين', 'بنود', 'بند')


def invoices_text(n):
    return count_noun(n, 'فاتورة واحدة', 'فاتورتين', 'فواتير', 'فاتورة')


def egp(value):
    # Whole pounds for real amounts; piastres only when the amount is small.
    return (ar(round(value), 0) if abs(value) >= 100 else ar(value, 2)) + ' ج.م'


def short(text, limit=46):
    text = ' '.join(str(text or '').split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + '…'


SOURCE_LABELS = {
    'postgres': 'فواتير PostgreSQL التاريخية',
    'clean': 'نسخة AMIRA OS المنضّفة',
    'demo': 'بيانات اصطناعية تجريبية',
    'file': 'ملف مبيعات مستورد',
    'pos': 'عمليات POS الجديدة',
}
BUCKET_LABELS = {
    'known': 'مصنّف ومربوط',
    'category_missing': 'منتج بدون فئة',
    'category_provisional': 'فئة مقترحة (مبدئية)',
    'manual': 'بند يدوي',
    'unlinked': 'بدون رابط منتج',
    'unlinked_pending': 'قيد المراجعة',
    'unlinked_other': 'بدون رابط ولا اقتراح',
}


def historical_source(data, mode):
    if data.get('clean_mode'):
        return 'clean'
    if data.get('file_mode'):
        return 'file'
    return 'demo' if mode == 'demo' else 'postgres'


# ---------------------------------------------------------------- drill-down

def classify_lines(data, state, start=None, end=None):
    """Yield every report line with the same classification analytics() uses."""
    invoices = {i['id']: i for i in data['invoices'] if not i['is_draft'] and i['status'] != 'CANCELLED'
                and (start is None or i['day'] >= start) and (end is None or i['day'] <= end)}
    catalog = {p['id']: p for p in data['products']}
    categories_by_id = approved_categories(catalog, state)
    targets = approved_targets(catalog, state)
    for line in data['items']:
        invoice = invoices.get(line['invoice_id'])
        if invoice is None:
            continue
        link = line['product_id']
        review = state['reviews'].get(str(line['id']))
        if link not in catalog and review and review['state'] == 'approved' and review['source_key'] == identity(line) \
                and review['chosen'] in catalog:
            link = review['chosen']
        product = catalog.get(link)
        reporting = catalog.get(targets.get(link), product)
        row = dict(id=line['id'], invoice_id=invoice['id'], invoice=invoice['number'], day=invoice['day'],
                   name=line['product_name'] or '', quantity=float(line['quantity']),
                   line_total=float(Decimal(str(line['line_total']))), canonical=None, category=None, tags=set())
        if reporting:
            row['canonical'] = reporting.get('reporting_label', reporting['name'])
            category = categories_by_id.get(reporting['id']) or reporting['category']
            row['category'] = category
            if category:
                row['bucket'] = 'known'
            else:
                row['bucket'] = 'category_missing'
                row['tags'].add('category_missing')
                if suggested_category(reporting['name']):
                    row['tags'].add('category_provisional')
        else:
            if line['manual_product'] and link is None:
                row['bucket'] = 'manual'
            else:
                row['bucket'] = 'unlinked'
                pending = review and review['state'] == 'pending' and review['source_key'] == identity(line)
                row['tags'].add('unlinked_pending' if pending else 'unlinked_other')
        yield row


DRILL_KINDS = ('product', 'category', 'day', 'all', 'manual', 'unlinked', 'unlinked_pending', 'unlinked_other',
               'category_missing', 'category_provisional', 'excluded')


def report_lines(data, state, mode, kind, value='', start=None, end=None, page=1):
    rows = []
    for row in classify_lines(data, state, start, end):
        tags = row['tags'] | {row['bucket']}
        if kind == 'product':
            keep = row['canonical'] == value
        elif kind == 'category':
            keep = row['category'] == value
        elif kind == 'day':
            keep = row['day'] == value
        elif kind == 'excluded':
            keep = row['bucket'] in ('manual', 'unlinked')
        elif kind == 'all':
            keep = True
        else:
            keep = kind in tags
        if keep:
            rows.append(row)
    rows.sort(key=lambda r: (-r['line_total'], r['id']))
    total = sum(Decimal(str(r['line_total'])) for r in rows)
    shown = rows[(page - 1) * PAGE:page * PAGE]
    labels = {'product': f'الصنف: {value}', 'category': f'الفئة: {value}', 'day': f'يوم {value}',
              'all': 'كل بنود الفترة', 'excluded': 'بنود خارج ترتيب المنتجات'}
    label = labels.get(kind) or BUCKET_LABELS.get(kind, kind)
    for row in shown:
        parts = [] if row['bucket'] == 'known' else [BUCKET_LABELS[row['bucket']]]
        parts += [BUCKET_LABELS[t] for t in sorted(row['tags']) if BUCKET_LABELS[t] not in parts]
        row['status'] = '، '.join(parts) or BUCKET_LABELS['known']
        row['tags'] = sorted(row['tags'])
    source = historical_source(data, mode)
    return {'kind': kind, 'value': value, 'label': label, 'period': {'start': start, 'end': end},
            'source': {'id': source, 'label': SOURCE_LABELS[source]}, 'count': len(rows), 'total': float(total),
            'page': page, 'page_size': PAGE, 'rows': shown}


# ----------------------------------------------------------------- POS facts

def pos_snapshot(lead_days=7, safety_units=0):
    """Operating figures from the POS database, or None when it is not initialised."""
    from backend import pos
    ops = pos.summary()
    if not ops['source']:
        return None
    cycle = pos.retail_cycle(lead_days, safety_units)
    needs = [i for i in cycle['items'] if i['suggested'] or i['lead_shortfall']]
    needs.sort(key=lambda i: (i['cover'] is None, i['cover'] if i['cover'] is not None else 0, i['stock'], i['name']))
    today = datetime.now(CAIRO).date()
    cutoff = datetime.combine(today, time.min, CAIRO).astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
    top = Counter()
    with pos.transaction() as db:
        for row in db.execute('SELECT lines,refunded FROM receipt WHERE created>=?', (cutoff,)):
            if not row['refunded']:
                import json
                for line in json.loads(row['lines']):
                    top[line['name']] += line['quantity']
        open_orders = [dict(r) for r in db.execute(
            'SELECT o.id,o.supplier,o.ordered,o.received,p.name,p.sku FROM purchase_order o '
            'JOIN product p ON p.id=o.product_id WHERE o.cancelled IS NULL AND o.received<o.ordered ORDER BY o.id')]
    return {'ops': ops, 'cycle': cycle, 'needs': needs, 'top_today': top.most_common(3), 'open_orders': open_orders}


def item_row(item):
    return {'id': item['id'], 'sku': item['sku'], 'name': item['name'], 'stock': item['stock'] / 1000,
            'cover_days': item['cover'], 'incoming': item['incoming'], 'suggested': item['suggested'],
            'daily_demand': round(item['daily_demand'], 2)}


def cover_text(days):
    if days is None:
        return 'مفيش حركة بيع تحسب التغطية'
    return 'يكفي أقل من يوم' if days < 1 else f'يكفي حوالي {ar(days, 1)} يوم'


# ------------------------------------------------------------------ the brief

def build_brief(pos_data, metrics, operator_tools, mode, period=None):
    happened, actions = [], []
    if pos_data:
        ops = pos_data['ops']
        net = (ops['sales'] - ops['refunds']) / 100
        if ops['receipt_count']:
            happened.append({'text': f"النهارده اتباع {count_noun(ops['receipt_count'], 'إيصال واحد', 'إيصالين', 'إيصالات', 'إيصال')} بصافي {egp(net)}.",
                             'href': '#pos?drill=today', 'source': 'pos'})
        else:
            happened.append({'text': 'لسه مفيش مبيعات النهارده.', 'href': '#pos', 'source': 'pos'})
        if pos_data['top_today']:
            name, quantity = pos_data['top_today'][0]
            happened.append({'text': f'أكتر صنف اتباع النهارده: {name} ({ar(quantity)} قطعة).', 'href': '#pos?drill=today',
                             'source': 'pos'})
        happened.append({'text': 'الوردية مفتوحة.' + (f" النقد المتوقع في الدرج {egp(ops['expected_cash'] / 100)}." if ops['expected_cash'] is not None else '')
                         if ops['shift_open'] else 'الوردية مقفولة. افتحي وردية قبل أول بيع.', 'href': '#pos', 'source': 'pos'})
        needs = pos_data['needs']
        if needs:
            first = needs[0]
            actions.append({
                'id': 'restock', 'tone': 'urgent', 'score': 100 + len(needs),
                'title': (f'{ar(len(needs))} أصناف رصيدها قرب يخلص' if len(needs) <= 10 else f'{ar(len(needs))} صنف رصيدها قرب يخلص') if len(needs) > 2 else
                         ('صنفين رصيدهم قرب يخلص' if len(needs) == 2 else 'صنف واحد رصيده قرب يخلص'),
                'detail': f"أقربهم للنفاد: {first['name']} — الرصيد {ar(first['stock'] / 1000, 1)}، {cover_text(first['cover'])}.",
                'rows': [{'label': i['name'], 'value': f"{ar(i['stock'] / 1000, 1)} · " + (f"{ar(i['cover'], 1)} يوم" if i['cover'] is not None else '—')}
                         for i in needs[:3]],
                'href': '#cycle?focus=low', 'cta': 'راجعي التوريد', 'source': 'pos',
                'basis': f"حساب آخر ٣٠ يوم مكتمل، مدة توريد {ar(pos_data['cycle']['lead_days'])} أيام."})
        orders = pos_data['open_orders']
        if orders:
            waiting = sum(o['ordered'] - o['received'] for o in orders)
            actions.append({
                'id': 'receive', 'tone': 'watch', 'score': 60 + len(orders),
                'title': f"{count_noun(len(orders), 'طلب توريد واحد', 'طلبين توريد', 'طلبات توريد', 'طلب توريد')} مستني الاستلام",
                'detail': f'المتبقي للاستلام {ar(waiting)} وحدة. لما البضاعة توصل سجّلي الاستلام عشان الرصيد يتحدّث.',
                'rows': [{'label': f"{o['name']} · {o['supplier']}", 'value': f"{ar(o['ordered'] - o['received'])} وحدة"} for o in orders[:3]],
                'href': '#cycle?focus=orders', 'cta': 'سجّلي الاستلام', 'source': 'pos'})
        if not ops['shift_open']:
            actions.append({'id': 'shift', 'tone': 'info', 'score': 25, 'title': 'الوردية مقفولة',
                            'detail': 'مفيش بيع يتسجل قبل فتح وردية برصيد افتتاحي.', 'rows': [],
                            'href': '#pos', 'cta': 'افتحي وردية', 'source': 'pos'})
    if metrics:
        q = metrics['quality']
        excluded = metrics['ranking_excluded']['products']
        if trend := metrics['trend']:
            last = trend[-1]
            happened.append({'text': f"آخر يوم في {SOURCE_LABELS[metrics['source']]} ({last['label']}): إجمالي {egp(last['value'])}.",
                             'href': f"#insights?drill=day&value={last['label']}", 'source': metrics['source']})
        if q['unlinked_pending']['count']:
            actions.append({'id': 'pending', 'tone': 'watch', 'score': 45,
                            'title': f"{items_text(q['unlinked_pending']['count'])} قيد المراجعة",
                            'detail': f"قيمتها {egp(q['unlinked_pending']['value'])}. محسوبة في إجمالي المبيعات بس لسه مش داخلة في ترتيب المنتجات.",
                            'rows': [], 'href': '#insights?drill=unlinked_pending', 'cta': 'شوفي البنود', 'source': metrics['source']})
        if excluded['count'] and metrics['revenue'] and excluded['value'] / metrics['revenue'] >= .05:
            share = round(excluded['value'] / metrics['revenue'] * 100)
            parts = [f"{items_text(q[k]['count'])} {label}" for k, label in (('manual', 'يدوي'), ('unlinked', 'بدون رابط منتج')) if q[k]['count']]
            actions.append({'id': 'excluded', 'tone': 'watch', 'score': 50,
                            'title': f"بنود بقيمة {egp(excluded['value'])} ({ar(share)}٪ من المبيعات) خارج ترتيب المنتجات",
                            'detail': ' و'.join(parts) + '. القيمة محسوبة في الإجمالي، لكن المنتجات الأعلى مبيعًا مش بتعكسها.',
                            'rows': [{'label': short(r['name']), 'value': egp(r['value'])} for r in excluded.get('top', [])],
                            'href': '#insights?drill=excluded', 'cta': 'شوفي البنود', 'source': metrics['source']})
        rec = metrics['reconciliation']
        difference = rec.get('unresolved', rec['difference'])
        if abs(difference) >= 1:
            actions.append({'id': 'reconcile', 'tone': 'watch', 'score': 40,
                            'title': f"إجمالي الفواتير مختلف عن إجمالي البنود بـ{egp(abs(difference))}",
                            'detail': f"الفواتير {egp(rec['invoice_total'])} والبنود {egp(rec['line_total'])}. التقارير بالبنود بتستخدم إجمالي البنود.",
                            'rows': [], 'href': '#insights', 'cta': 'شوفي التسوية', 'source': metrics['source']})
        if not rec['known_count'] and q['category_missing']['count']:
            prov = q['category_provisional']
            actions.append({'id': 'categories', 'tone': 'info', 'score': 35,
                            'title': 'مفيش فئات معتمدة لحد دلوقتي',
                            'detail': f"ترتيب الفئات فاضي لأن البنود المعروفة كلها من غير فئة معتمدة."
                                      + (f" فيه اقتراح فئة مبدئي لـ{items_text(prov['count'])} ({egp(prov['value'])}) لسه ما اتعتمدش." if prov['count'] else ''),
                            'rows': [], 'href': '#insights?drill=category_missing', 'cta': 'شوفي البنود', 'source': metrics['source']})
        if metrics['discrepancy_count']:
            actions.append({'id': 'treasury', 'tone': 'watch', 'score': 30,
                            'title': f"فرق تحصيل في {invoices_text(metrics['discrepancy_count'])}",
                            'detail': f"الفرق الإجمالي بين المدفوع المسجل والإيصالات {egp(metrics['discrepancy'])}.",
                            'rows': [], 'href': '#treasury', 'cta': 'راجعي التسوية', 'source': metrics['source']})
    actions.sort(key=lambda a: -a['score'])
    for action in actions:
        action.pop('score')
    return {'period': period, 'happened': happened, 'actions': actions[:3], 'more_actions': len(actions) - 3 if len(actions) > 3 else 0,
            'pos': bool(pos_data), 'historical': bool(metrics), 'operator_tools': operator_tools}


# ----------------------------------------------------------- POS receipts drill

def pos_receipts(day=None):
    """Receipts for one Cairo business day (default today), with their lines."""
    import json
    from backend import pos
    target = day or datetime.now(CAIRO).date().isoformat()
    start = datetime.combine(datetime.fromisoformat(target).date(), time.min, CAIRO)
    since = start.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
    until = (start + timedelta(days=1)).astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
    rows, gross, refunds = [], 0, 0
    with pos.transaction() as db:
        for row in db.execute('SELECT * FROM receipt WHERE created>=? AND created<? ORDER BY id DESC', (since, until)):
            gross += row['total']
            refunds += row['total'] if row['refunded'] else 0
            rows.append({'id': row['id'], 'created': row['created'], 'method': row['method'], 'total': row['total'],
                         'refunded': bool(row['refunded']), 'lines': json.loads(row['lines'])})
    return {'day': target, 'source': {'id': 'pos', 'label': SOURCE_LABELS['pos']}, 'count': len(rows),
            'gross': gross, 'refunds': refunds, 'net': gross - refunds, 'rows': rows}
