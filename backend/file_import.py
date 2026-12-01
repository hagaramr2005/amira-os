"""Validate portable retail CSVs without opening spreadsheets or executing content."""
import csv
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import StringIO

MAX_UPLOAD_BYTES = 5_000_000
MAX_ROWS = 20_000
MAX_PRODUCTS = 3_000
SALES = ('invoice_number','invoice_date','product_name','quantity','unit_price')
CATALOG = ('sku','product_name','catalog_price')

class ImportErrorDetail(ValueError):
    def __init__(self, code, field='', line=0, sheet='sales'):
        self.detail = {'code':code,'field':field,'line':line,'sheet':sheet}

def records(content, required, optional, sheet, maximum):
    content = content.lstrip('\ufeff')
    first = content.split('\n',1)[0]
    delimiter = ';' if first.count(';')>first.count(',') else ','
    reader = csv.DictReader(StringIO(content,newline=''),delimiter=delimiter,strict=True)
    try:
        fields=[f.strip().lower() for f in (reader.fieldnames or [])]
        if len(fields)!=len(set(fields)):
            raise ImportErrorDetail('invalid_header',sheet=sheet)
        for field in required:
            if field not in fields:
                raise ImportErrorDetail('missing_column',field,1,sheet)
        unexpected=set(fields)-set(required)-set(optional)
        if unexpected:
            raise ImportErrorDetail('unexpected_column',sheet=sheet,line=1)
        reader.fieldnames=fields
        count=0
        for row in reader:
            count+=1
            if count>maximum:
                raise ImportErrorDetail('too_many_rows',sheet=sheet,line=maximum+1)
            if None in row or any(v is None or '\x00' in v or len(v)>240 for v in row.values()):
                raise ImportErrorDetail('invalid_row',sheet=sheet,line=reader.line_num)
            yield reader.line_num,row
        if count==0:
            raise ImportErrorDetail('empty_file',sheet=sheet)
    except csv.Error:
        raise ImportErrorDetail('invalid_csv',sheet=sheet,line=reader.line_num) from None

def decimal_value(value, error, field, scale, minimum=0):
    try:
        value=Decimal(value.strip())
        if not value.is_finite() or not Decimal(minimum)<=value<=Decimal(100_000_000):
            raise InvalidOperation
        if value and (value.adjusted() < -scale or value.quantize(Decimal(10)**-scale)!=value):
            raise InvalidOperation
        return value
    except (InvalidOperation, ValueError):
        raise error('invalid_value',field) from None

def parse_sales(sales, catalog=None):
    products=[]
    by_sku={}
    by_name={}
    invoices={}
    items=[]
    totals={}
    if catalog is not None:
        for index,row in records(catalog,CATALOG,('category',),'catalog',MAX_PRODUCTS):
            def error(code, field=''):
                return ImportErrorDetail(code,field,index,'catalog')
            sku=row['sku'].strip()
            name=row['product_name'].strip()
            if not sku or sku.casefold() in by_sku:
                raise error('invalid_or_duplicate_sku','sku')
            if not name:
                raise error('invalid_value','product_name')
            price=decimal_value(row['catalog_price'],error,'catalog_price',2)
            pid=len(products)+1
            products.append(dict(id=pid,sku=sku,name=name,sale_price=float(price),cost_price=0,
                                 category=row.get('category','').strip() or None))
            by_sku[sku.casefold()]=pid
            by_name.setdefault(name.casefold(),[]).append(pid)

    for index,row in records(sales,SALES,('sku','line_total','manual'),'sales',MAX_ROWS):
        def error(code,field=''):
            return ImportErrorDetail(code,field,index)
        number=row['invoice_number'].strip()
        if not number:
            raise error('invalid_value','invoice_number')
        try:
            day=date.fromisoformat(row['invoice_date'].strip()).isoformat()
            if day!=row['invoice_date'].strip():
                raise ValueError
        except ValueError:
            raise error('invalid_value','invoice_date') from None
        quantity=decimal_value(row['quantity'],error,'quantity',3)
        unit=decimal_value(row['unit_price'],error,'unit_price',2)
        if not quantity:
            raise error('invalid_value','quantity')
        raw_total=row.get('line_total','').strip()
        line_total=decimal_value(raw_total,error,'line_total',2) if raw_total else (quantity*unit).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
        flag=row.get('manual','').strip().lower()
        if flag not in ('','0','1','true','false'):
            raise error('invalid_value','manual')
        manual=flag in ('1','true')
        if number not in invoices:
            invoices[number]=dict(id=len(invoices)+1,number=number,day=day,paid_amount=0,customer_id=None,
                                  sales_person_id=None,branch=None,status='IMPORTED',is_draft=False)
            totals[number]=Decimal(0)
        elif invoices[number]['day']!=day:
            raise error('date_conflict','invoice_date')
        totals[number]+=line_total
        name=row['product_name']
        sku=row.get('sku','').strip()
        pid=None
        if not manual:
            if sku:
                pid=by_sku.get(sku.casefold())
            else:
                alternatives=by_name.get(name.strip().casefold(),[])
                if len(alternatives)==1:
                    pid=alternatives[0]
            if catalog is None and pid is None and name.strip():
                if len(products)>=MAX_PRODUCTS:
                    raise error('too_many_products')
                pid=len(products)+1
                products.append(dict(id=pid,sku=sku,name=name.strip(),sale_price=0,cost_price=0,category=None))
                if sku:
                    by_sku[sku.casefold()]=pid
                by_name.setdefault(name.strip().casefold(),[]).append(pid)
        items.append(dict(id=len(items)+1,file_line=index,invoice_id=invoices[number]['id'],product_id=pid,
                          product_name=name,manual_product=manual,quantity=float(quantity),unit_sale_price=float(unit),
                          unit_cost_price=0,line_total=float(line_total)))
    for number,invoice in invoices.items():
        invoice['total']=float(totals[number])
    return dict(products=products,invoices=list(invoices.values()),items=items,payments=[],refunds=[],stocks=[],
                file_mode=True,catalog_provided=catalog is not None)
