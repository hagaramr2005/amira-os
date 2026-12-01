"""Build auditable, read-only-derived POS preparation files from the approved source."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal
from getpass import getpass
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unicodedata import normalize as unicode_normalize

from sqlalchemy import URL

from backend.export_tables import SOURCES

DOCUMENTED_TABLES = ('products', 'invoices', 'items', 'payments', 'refunds', 'stocks')

def decimal(value):
    return Decimal(str(value))

def prepare(snapshot):
    from ai_engine.pipeline import normalize

    data = {table: [dict(row) for row in snapshot[table]] for table in DOCUMENTED_TABLES}
    issues = []

    def flag(table, row, code, severity='review'):
        issues.append({'table': table, 'source_id': row['id'], 'code': code, 'severity': severity})

    product_ids = {row['id'] for row in data['products']}
    invoice_ids = {row['id'] for row in data['invoices']}
    names = Counter(normalize(row['name']) for row in data['products'])
    skus = Counter(unicode_normalize('NFKC', row['sku'] or '').strip().casefold() for row in data['products'])
    for row in data['products']:
        row['normalized_name'] = normalize(row['name'])
        key = unicode_normalize('NFKC', row['sku'] or '').strip().casefold()
        if not row['normalized_name']:
            flag('products', row, 'missing_name', 'blocker')
        elif names[row['normalized_name']] > 1:
            flag('products', row, 'shared_normalized_name')
        if not key:
            flag('products', row, 'missing_sku', 'blocker')
        elif skus[key] > 1:
            flag('products', row, 'duplicate_sku', 'blocker')
        if decimal(row['sale_price']) < 0 or decimal(row['cost_price']) < 0:
            flag('products', row, 'negative_price_or_cost', 'blocker')

    lines = Counter((r['invoice_id'], r['product_id'], normalize(r['product_name']),
                     r['quantity'], r['unit_sale_price'], r['line_total']) for r in data['items'])
    line_counts = Counter()
    payment_totals = defaultdict(Decimal)
    for table in ('payments', 'refunds'):
        for row in data[table]:
            if row['invoice_id'] not in invoice_ids:
                flag(table, row, 'missing_invoice_reference', 'blocker')
            amount = decimal(row['amount'])
            if amount < 0:
                flag(table, row, 'negative_amount')
            if table == 'payments':
                payment_totals[row['invoice_id']] += amount

    for row in data['items']:
        row['normalized_product_name'] = normalize(row['product_name'])
        line_counts[row['invoice_id']] += 1
        if row['invoice_id'] not in invoice_ids:
            flag('items', row, 'missing_invoice_reference', 'blocker')
        if row['product_id'] not in product_ids and not (row['manual_product'] and row['product_id'] is None):
            flag('items', row, 'missing_product_reference', 'blocker')
        if not row['normalized_product_name']:
            flag('items', row, 'missing_name')
        if decimal(row['quantity']) <= 0:
            flag('items', row, 'nonpositive_quantity')
        if decimal(row['unit_sale_price']) < 0 or decimal(row['unit_cost_price']) < 0:
            flag('items', row, 'negative_price_or_cost')
        key = (row['invoice_id'], row['product_id'], row['normalized_product_name'],
               row['quantity'], row['unit_sale_price'], row['line_total'])
        if lines[key] > 1:
            flag('items', row, 'possible_duplicate_line')

    for row in data['invoices']:
        if not line_counts[row['id']] and not row['is_draft'] and row['status'] != 'CANCELLED':
            flag('invoices', row, 'invoice_without_lines')
        if decimal(row['paid_amount']) != payment_totals[row['id']]:
            flag('invoices', row, 'paid_amount_differs_from_receipts')

    for row in data['stocks']:
        if row['product_id'] not in product_ids:
            flag('stocks', row, 'missing_product_reference', 'blocker')
        if decimal(row['available']) < 0:
            flag('stocks', row, 'negative_available_stock')

    return data, issues

def write_csv(path, fields, rows):
    with path.open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

def assess_names(data, evidence=None):
    from ai_engine.pipeline import MAX_AI_PER_RUN, MODEL, assess, model_health, name_evidence

    if MODEL != 'qwen2.5:3b' or not model_health():
        raise ValueError('Start local Ollama with qwen2.5:3b installed, then retry --ollama.')
    catalog = {row['id']: row for row in data['products']}
    if evidence is None:
        evidence = name_evidence(catalog,data['items'])
    results = []
    for row in evidence[:MAX_AI_PER_RUN]:
        candidate = {'id':row['reference_id'],'name':row['reference'],
                     'normalized':row['normalized'],'score':row['score']}
        result = assess({'product_name':row['original']},[candidate])
        row['ai'] = result
        results.append({'kind':row['kind'],'reference_id':row['reference_id'],
                        'original':row['original'],'reference':row['reference'],
                        'normalized':row['normalized'],'status':result['status'],
                        'assessment':result.get('assessment'),'candidate_id':result.get('candidate_id'),
                        'reason':result.get('reason'),'model':MODEL})
    counts = Counter(row['status'] for row in results)
    return results, {'model':MODEL,'endpoint':'http://127.0.0.1:11434','eligible':len(evidence),
                     'attempted':len(results),'not_attempted':len(evidence)-len(results),
                     'validated':counts.get('validated',0),'status_counts':dict(counts)}

def build_bundle(snapshot, destination, source, use_ollama=False):
    from backend.source import QUERIES

    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    data, issues = prepare(snapshot)
    from ai_engine.pipeline import name_evidence

    catalog = {row['id']: row for row in data['products']}
    evidence = name_evidence(catalog, data['items'])
    ai_results, ai_summary = assess_names(data, evidence) if use_ollama else ([],None)
    standardized = 0
    for row in data['items']:
        product = catalog.get(row['product_id'])
        if (product and not row['manual_product'] and row['normalized_product_name']
                and row['normalized_product_name'] == product['normalized_name']):
            row['reporting_product_name'] = product['name']
            row['reporting_name_reason'] = 'existing_product_id_and_normalized_equal'
            standardized += row['product_name'] != product['name']
        else:
            row['reporting_product_name'] = row['product_name']
            row['reporting_name_reason'] = 'keep_original'
    fields = {
        'products': ('id','sku','name','sale_price','cost_price','category','normalized_name'),
        'invoices': ('id','number','day','total','paid_amount','customer_id','sales_person_id','branch','status','is_draft'),
        'items': ('id','invoice_id','product_id','product_name','manual_product','quantity',
                  'unit_sale_price','unit_cost_price','line_total','normalized_product_name','reporting_product_name','reporting_name_reason'),
        'payments': ('id','invoice_id','amount'),
        'refunds': ('id','invoice_id','amount'),
        'stocks': ('id','product_id','available'),
    }
    assert set(fields) == set(QUERIES)
    checks = {'invoices': 'total', 'items': 'line_total', 'payments': 'amount', 'refunds': 'amount'}
    totals = {}
    for table in DOCUMENTED_TABLES:
        before = snapshot[table]
        after = data[table]
        if len(before) != len(after) or any(
            any(new[key] != value for key, value in old.items()) for old, new in zip(before, after)
        ):
            raise RuntimeError(f'Original values changed in {table}')
        if table in checks:
            field = checks[table]
            totals[f'{table}.{field}'] = str(sum((decimal(row[field]) for row in after), Decimal(0)))

    with TemporaryDirectory(dir=destination.parent, prefix='.amira-clean-') as temp:
        staged = Path(temp) / 'clean'
        staged.mkdir()
        for table, rows in data.items():
            write_csv(staged / f'{table}.csv', fields[table], rows)
        write_csv(staged / 'exceptions.csv', ('table','source_id','code','severity'), issues)
        variant_fields = ('kind','source_id','original','reference_id','reference','normalized','score','match_type')
        write_csv(staged / 'name-variants.csv', (*variant_fields,'disposition','ai_status','ai_assessment','ai_reason'), (
            {**{field: row[field] for field in variant_fields},
             'disposition': 'review' if row['kind']=='catalog' or row['score']<100 else 'same_id_reporting_name',
             'ai_status': row['ai']['status'], 'ai_assessment': row['ai'].get('assessment'),
             'ai_reason': row['ai'].get('reason')}
            for row in evidence
        ))
        manifest = {
            'source': source,
            'scope': 'POS preparation, restricted source projections',
            'rows': {table: len(rows) for table, rows in data.items()},
            'unchanged_source_values_verified': True,
            'control_totals': totals,
            'name_standardization': {
                'invoice_rows_with_updated_reporting_name': standardized,
                'distinct_variant_pairs': len(evidence),
                'variant_pairs_for_review': sum(row['kind']=='catalog' or row['score']<100 for row in evidence),
            },
            'issues': dict(Counter(f"{row['severity']}:{row['code']}" for row in issues)),
            'blockers': sum(row['severity'] == 'blocker' for row in issues),
            'files_sha256': {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(staged.glob('*.csv'))},
        }
        if ai_summary is not None:
            (staged / 'ollama-assessments.json').write_text(
                json.dumps(ai_results,ensure_ascii=False,indent=2),encoding='utf-8')
            manifest['ollama'] = ai_summary
            manifest['files_sha256']['ollama-assessments.json'] = sha256(
                (staged / 'ollama-assessments.json').read_bytes()).hexdigest()
        (staged / 'validation.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        staged.rename(destination)
    return manifest

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--database', choices=SOURCES, default=SOURCES[0])
    parser.add_argument('--port', type=int, default=5432)
    parser.add_argument('--ollama',action='store_true',help='Evaluate eligible name variants using local qwen2.5:3b.')
    args = parser.parse_args()
    if args.destination.exists() or not args.destination.parent.is_dir():
        parser.error('Choose a new folder within an existing parent directory.')
    if not 1 <= args.port <= 65535:
        parser.error('Invalid port.')
    url = URL.create('postgresql+psycopg', username='amira_reader', password=getpass('amira_reader password: '),
                     host='127.0.0.1', port=args.port, database=args.database)
    os.environ['AMIRA_MODE'] = 'real'
    os.environ['AMIRA_SOURCE_DSN'] = url.render_as_string(hide_password=False)
    from backend.source import snapshot
    from sqlalchemy.exc import SQLAlchemyError

    try:
        dataset = snapshot()
    except SQLAlchemyError as exc:
        raise SystemExit(f'Source read failed ({type(exc.orig).__name__}). Check reader credentials and grants.') from None
    finally:
        os.environ.pop('AMIRA_SOURCE_DSN', None)
    try:
        result = build_bundle(dataset, args.destination, args.database, use_ollama=args.ollama)
    except (OSError,ValueError) as exc:
        raise SystemExit(str(exc)) from None
    if args.ollama:
        ai = result['ollama']
        print(f"Ollama: {ai['attempted']} attempted, {ai['validated']} validated, {ai['not_attempted']} not attempted.")
    print(f"Finished: {sum(result['rows'].values())} rows, {result['blockers']} blocking flags.")
    print('Open validation.json, exceptions.csv and name-variants.csv for details.')

if __name__ == '__main__':
    main()
