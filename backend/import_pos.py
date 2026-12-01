"""Preview or apply a reviewed AMIRA opening catalog and available stock."""
import argparse
from collections import defaultdict
import csv
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from backend.pos import transaction

def scaled(value, scale):
    number = Decimal(value) * scale
    if not number.is_finite() or number != number.to_integral_value() or not 0 <= number <= 100_000_000_000:
        raise ValueError('Price or stock is outside the supported range or precision.')
    return int(number)

def opening_rows(directory, allow_quarantine=False):
    manifest = json.loads((directory/'validation.json').read_text(encoding='utf-8'))
    blocker_count = manifest.get('blockers')
    if manifest.get('unchanged_source_values_verified') is not True or type(blocker_count) is not int or blocker_count < 0:
        raise ValueError('Invalid preparation report.')
    if blocker_count and not allow_quarantine:
        raise ValueError('Resolve blocking flags or explicitly review a price quarantine report.')

    def checked(name):
        content = (directory/name).read_bytes()
        if sha256(content).hexdigest() != manifest['files_sha256'][name]:
            raise ValueError(f'Fingerprint mismatch: {name}')
        return content

    def rows(content):
        return csv.DictReader(StringIO(content.decode('utf-8-sig'), newline=''))

    excluded = set()
    if blocker_count:
        blockers = [row for row in rows(checked('exceptions.csv')) if row['severity']=='blocker']
        if len(blockers)!=blocker_count or any(
            row['table']!='products' or row['code']!='negative_price_or_cost' for row in blockers
        ):
            raise ValueError('Price quarantine cannot bypass other blocking issues.')
        excluded = {row['source_id'] for row in blockers}
        if len(excluded)!=blocker_count:
            raise ValueError('Duplicate product flags in the preparation report.')

    product_data, stock_data = checked('products.csv'), checked('stocks.csv')
    inventory = defaultdict(int)
    excluded_stock = defaultdict(Decimal)
    for row in rows(stock_data):
        key = row['product_id']
        if key in excluded:
            excluded_stock[key] += Decimal(row['available'])
        else:
            inventory[key] += scaled(row['available'],1000)

    products = []
    quarantine = []
    skus = set()
    seen = set()
    for row in rows(product_data):
        key, sku, name = row['id'], row['sku'].strip(), row['name'].strip()
        if not key or not sku or not name or key in seen or sku.casefold() in skus:
            raise ValueError('Invalid or duplicate product identity.')
        seen.add(key)
        skus.add(sku.casefold())
        if key in excluded:
            if not (Decimal(row['sale_price']) < 0 and Decimal(row['cost_price']) < 0):
                raise ValueError('This option requires both prices to be negative for every quarantined product.')
            quarantine.append((key,sku,name,row['sale_price'],row['cost_price'],str(excluded_stock.get(key,0))))
        else:
            products.append((key,sku,name,scaled(row['sale_price'],100),inventory.pop(key,0)))
    if excluded-seen or inventory or not products:
        raise ValueError('No products or a report or stock reference does not match the catalog.')
    fingerprint = sha256(product_data+b'\x00'+stock_data).hexdigest()
    if excluded:
        fingerprint = sha256((fingerprint+':quarantine:'+','.join(sorted(excluded))).encode()).hexdigest()
    return products,fingerprint,quarantine

def spreadsheet_text(value):
    if value.lstrip().startswith(('=', '+', '-', '@')):
        return "'"+value
    return value

def save_quarantine_report(path, rows):
    stream = StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(('source_id','sku','name','sale_price','cost_price','available_stock'))
    writer.writerows(tuple(spreadsheet_text(value) for value in row[:3])+row[3:] for row in rows)
    content = stream.getvalue().encode('utf-8-sig')
    if path.exists():
        if path.read_bytes()!=content:
            raise ValueError('The quarantine report already exists with different contents.')
    else:
        with path.open('xb') as report:
            report.write(content)

def write_count_template(path, products):
    with path.open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(('source_id','sku','name','counted_quantity'))
        writer.writerows((key,spreadsheet_text(sku),spreadsheet_text(name),'') for key,sku,name,_,_ in products)

def with_opening_count(products, fingerprint, path):
    content = path.read_text(encoding='utf-8-sig')
    header = content.splitlines()[0] if content.splitlines() else ''
    reader = csv.DictReader(StringIO(content,newline=''),delimiter=';' if ';' in header else ',')
    if reader.fieldnames is None or not {'source_id','counted_quantity'} <= set(reader.fieldnames):
        raise ValueError('Count CSV requires source_id and counted_quantity columns.')
    accepted = {row[0] for row in products}
    counts = {}
    seen = set()
    for row in reader:
        key = (row.get('source_id') or '').strip()
        if key not in accepted or key in seen or None in row or row.get('counted_quantity') is None:
            raise ValueError(f'Invalid, duplicate or ineligible catalog ID at count CSV line {reader.line_num}.')
        seen.add(key)
        value = row['counted_quantity'].strip()
        if value:
            try:
                counts[key] = scaled(value,1000)
            except (ValueError, ArithmeticError):
                raise ValueError(f'Invalid count at CSV line {reader.line_num}.') from None
    if not counts:
        raise ValueError('Enter at least one counted quantity in the CSV.')
    fingerprint = sha256((fingerprint+':count:'+json.dumps(counts,sort_keys=True)).encode()).hexdigest()
    return [(key,sku,name,price,counts.get(key,stock)) for key,sku,name,price,stock in products],fingerprint,len(counts)

def apply_opening(products,fingerprint):
    with transaction(write=True) as db:
        existing = db.execute("SELECT value FROM setup WHERE key='source'").fetchone()
        if existing:
            if existing['value'] == fingerprint:
                return False
            raise ValueError('Use a fresh POS database. Existing stock will not be replaced.')
        db.executemany('INSERT INTO product VALUES(?,?,?,?,?)',products)
        db.execute("INSERT INTO setup VALUES('source',?)",(fingerprint,))
    return True

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--quarantine-report',type=Path,help='Explicitly exclude products with both prices negative and write a review CSV.')
    count_options = parser.add_mutually_exclusive_group()
    count_options.add_argument('--count-template',type=Path,help='Write a blank opening-count CSV of accepted products.')
    count_options.add_argument('--opening-count',type=Path,help='Apply reviewed physical counts as opening quantities.')
    args = parser.parse_args()
    if args.count_template is not None and args.apply:
        parser.error('A count template is generated in preview mode only.')
    try:
        rows, fingerprint, quarantine = opening_rows(args.directory, args.quarantine_report is not None)
        if args.quarantine_report is not None:
            save_quarantine_report(args.quarantine_report,quarantine)
            print(f'{len(quarantine)} products quarantined with their stock. Review: {args.quarantine_report}')
        if args.count_template is not None:
            write_count_template(args.count_template,rows)
            print(f'Opening count template: {args.count_template}')
        if args.opening_count is not None:
            rows, fingerprint, counted = with_opening_count(rows,fingerprint,args.opening_count)
            print(f'{counted} explicit opening counts, including any counted zero.')
        print(f'{len(rows)} products, {sum(row[4]>0 for row in rows)} with positive opening stock.')
        if args.apply:
            print('Applied.' if apply_opening(rows,fingerprint) else 'Already imported.')
        else:
            print('Preview only. Verify the opening quantities against your count before passing --apply.')
    except (OSError, ValueError, KeyError, ArithmeticError) as exc:
        parser.exit(1,f'{exc}\n')

if __name__=='__main__':
    main()
