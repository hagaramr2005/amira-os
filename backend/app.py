"""Local single-operator AMIRA OS API and compiled frontend."""
from contextlib import asynccontextmanager
from datetime import date
import json
import re
from pathlib import Path
import os
from secrets import token_urlsafe, compare_digest
from threading import Lock
from time import monotonic
from typing import Literal
from uuid import uuid4
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from backend.prepare_client import approved_categories
from backend.catalog_groups import approved_targets, pair_key, proposals
from backend.analytics import analytics, forecast, simulate
from backend import assistant as store_assistant, brief as store_brief
from ai_engine.evaluation import evaluate
from ai_engine.pipeline import candidates_for, classify, identity, launch, model_health, proposal_identity, stamp, BATCH, normalize, snapshot_fingerprint, spelling_keys
from backend.source import MODE, snapshot
from backend.storage import audit, change, initialize, read, workspace, file_info, file_list, create_file, recover_files
from backend.file_import import MAX_UPLOAD_BYTES, ImportErrorDetail, parse_sales

session_token = token_urlsafe(32)
POS_ENABLED = MODE in ('demo','pos','real')

def operator_tools():
    """Data-preparation screens (AI matching, imports) are hidden from the daily real-data UI."""
    return MODE != 'clean' and (MODE != 'real' or os.getenv('AMIRA_OPERATOR_TOOLS')=='1')
snapshot_lock = Lock()
cache = (0,None)

def get_data(fresh=False):
    global cache
    if workspace.get():
        return snapshot()
    with snapshot_lock:
        if fresh or cache[1] is None or monotonic()-cache[0]>20:
            try:
                cache = (monotonic(),snapshot())
            except Exception:
                raise HTTPException(503,'source_unavailable') from None
        return cache[1]

@asynccontextmanager
async def lifespan(application):
    if MODE not in ('demo','real','file','pos','clean'):
        raise RuntimeError('AMIRA_MODE must be demo, file, real, pos or clean')
    initialize()
    def recover(state):
        for job in state['jobs']:
            if job['status']=='running':
                job.update(status='failed',error='interrupted')
    change(recover)
    recover_files(recover)
    yield

app = FastAPI(title='AMIRA OS',lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)

@app.middleware('http')
async def local_only(request: Request, call_next):
    if request.url.hostname not in ('127.0.0.1','localhost','::1'):
        return JSONResponse({'detail':'loopback_required'},403)
    if request.method not in ('GET','HEAD') and not compare_digest(request.headers.get('x-amira-session','').encode(),session_token.encode()):
        return JSONResponse({'detail':'session_required'},403)
    key=request.headers.get('x-amira-workspace') if MODE != 'clean' else None
    if request.method=='GET' and re.fullmatch(r'/api/jobs/[0-9a-f]{12}/(?:report|normalized)\.csv',request.url.path):
        key=key or request.query_params.get('workspace')
    if key and request.url.path.startswith('/api/'):
        if not re.fullmatch(r'[0-9a-f]{32}',key) or not await run_in_threadpool(file_info,key):
            return JSONResponse({'detail':'workspace_not_found'},404)
    else:
        key=None
    token=workspace.set(key)
    try:
        response = await call_next(request)
    finally:
        workspace.reset(token)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'"
    if request.url.path.startswith('/api'):
        response.headers['Cache-Control'] = 'no-store'
    return response

class RunInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    dry_run: bool = False

class Decision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: Literal['approve','reject']
    candidate_id: int | None = None
    note: str = Field(min_length=3,max_length=240)
    proposal_key: str = Field(min_length=64,max_length=64)

class Scenario(BaseModel):
    model_config = ConfigDict(extra='forbid',allow_inf_nan=False)
    demand: float = Field(ge=-90,le=100)
    price: float = Field(ge=-90,le=100)
    growth: float = Field(ge=-90,le=100)

class Scenarios(BaseModel):
    a: Scenario
    b: Scenario

@app.get('/api/health')
def health():
    try:
        get_data()
        source_ok = True
    except HTTPException:
        source_ok = False
    try:
        read()
        target_ok = True
    except Exception:
        target_ok = False
    return {'mode':'file' if workspace.get() else MODE,'base_mode':MODE,'file':file_info() if workspace.get() else None,
            'operator_tools':operator_tools(),'pos':POS_ENABLED and not workspace.get(),
            'source':source_ok,'target':target_ok,'ollama':model_health(),'session':session_token}

@app.get('/api/evaluation')
def evaluation_report():
    return evaluate()

@app.get('/api/dashboard')
def dashboard(start:date|None=None,end:date|None=None):
    if start and end and start>end:
        raise HTTPException(422,'invalid_dates')
    data = get_data()
    metrics = analytics(data,read(),start.isoformat() if start else None,end.isoformat() if end else None)
    return dict(metrics,source=store_brief.historical_source(data,MODE))


def period_text(start,end):
    if start and end:
        return f'من {start} إلى {end}'
    return f'من {start}' if start else f'حتى {end}' if end else 'كل الفواتير المتاحة'


def collect_facts(start,end):
    """POS operating figures and historical metrics; either may be unavailable without breaking the other."""
    pos_data = None
    if POS_ENABLED and not workspace.get():
        try:
            pos_data = store_brief.pos_snapshot()
        except Exception:
            pos_data = None
    try:
        metrics = dashboard(start,end)
    except HTTPException:
        metrics = None
    return pos_data, metrics


@app.get('/api/brief')
def store_summary(start:date|None=None,end:date|None=None):
    if start and end and start>end:
        raise HTTPException(422,'invalid_dates')
    pos_data, metrics = collect_facts(start,end)
    return store_brief.build_brief(pos_data,metrics,operator_tools(),MODE,period_text(start,end))


@app.get('/api/report/lines')
def report_lines(kind:Literal[store_brief.DRILL_KINDS]='all',value:str=Query('',max_length=200),
                 start:date|None=None,end:date|None=None,page:int=Query(1,ge=1,le=2500)):
    if start and end and start>end:
        raise HTTPException(422,'invalid_dates')
    return store_brief.report_lines(get_data(),read(),MODE,kind,value,start.isoformat() if start else None,
                                    end.isoformat() if end else None,page)


@app.get('/api/pos/receipts')
def pos_day_receipts(day:date|None=None):
    if not POS_ENABLED or workspace.get():
        raise HTTPException(404,'pos_unavailable')
    return store_brief.pos_receipts(day.isoformat() if day else None)


class AssistantQuestion(BaseModel):
    model_config = ConfigDict(extra='forbid')
    intent: Literal['restock','top_products','review_items','today'] | None = None
    question: str | None = Field(default=None,max_length=300)
    start: date | None = None
    end: date | None = None


@app.post('/api/assistant')
async def ask_assistant(body:AssistantQuestion):
    """Closed set of questions. The model only words facts that known reports produced; it gets no SQL, tools or write access."""
    if body.start and body.end and body.start>body.end:
        raise HTTPException(422,'invalid_dates')
    intent = body.intent or store_assistant.pick_question(body.question)
    if intent is None:
        if not (body.question or '').strip():
            raise HTTPException(422,'question_required')
        return {'mode':'unsupported','question':None,'label':None,'model':None,
                'answer':'السؤال ده برّه الأسئلة اللي أقدر أجاوب عليها من أرقام النظام. اختاري واحد من الأسئلة دي:',
                'suggestions':[{'id':q['id'],'label':q['label']} for q in store_assistant.QUESTIONS],
                'sources':[],'figures':[],'rows':[],'limits':[],'links':[],'actions':[],'period':None}
    def run():
        pos_data, metrics = collect_facts(body.start,body.end)
        period = period_text(body.start,body.end)
        summary = store_brief.build_brief(pos_data,metrics,operator_tools(),MODE,period)
        jobs = read()['jobs']
        return store_assistant.answer(intent,body.question or '',pos_data,metrics,jobs,summary,period)
    return await run_in_threadpool(run)

def catalog_display_names(products):
    names_by_key = {}
    display = {}
    for product in sorted(products, key=lambda row: row['id']):
        name = product['name']
        key = normalize(name)
        display[product['id']] = names_by_key.setdefault(key, name) if key else name
    return display


class CatalogGroupDecision(BaseModel):
    source: int
    target: int
    key: str = Field(min_length=64, max_length=64)
    action: Literal['approve', 'reject', 'revoke']
    note: str = Field(min_length=3, max_length=500)


@app.get('/api/catalog-groups')
def catalog_groups():
    catalog = {p['id']: p for p in get_data()['products']}
    state = read()
    rows = proposals(catalog)
    seen = {row['key'] for row in rows}
    for previous in state.get('catalog_group_decisions', {}).values():
        if previous['key'] not in seen and previous['source'] in catalog and previous['target'] in catalog:
            rows.append(previous)
    return [
        {**row, 'source_product': catalog[row['source']], 'target_product': catalog[row['target']],
         'decision': state.get('catalog_group_decisions', {}).get(row['key'])}
        for row in rows
    ]


@app.post('/api/catalog-groups')
def decide_catalog_group(body: CatalogGroupDecision):
    note = body.note.strip()
    if len(note) < 3:
        raise HTTPException(422, 'review_note_required')
    catalog = {p['id']: p for p in get_data(fresh=True)['products']}
    source, target = catalog.get(body.source), catalog.get(body.target)
    if not source or not target or source == target:
        raise HTTPException(409, 'stale_proposal')
    if body.action != 'revoke' and (
        body.key != pair_key(source, target)
        or not any(row['key'] == body.key for row in proposals(catalog))
    ):
        raise HTTPException(409, 'stale_proposal')

    def apply(state):
        decisions = state.setdefault('catalog_group_decisions', {})
        active = approved_targets(catalog, state)
        previous = decisions.get(body.key)
        if body.action == 'revoke':
            if not previous or previous['action'] != 'approve' or (
                previous['source'], previous['target']
            ) != (body.source, body.target):
                raise HTTPException(409, 'stale_proposal')
        elif body.action == 'reject' and previous and previous['action'] == 'approve':
            raise HTTPException(409, 'revoke_first')
        elif body.action == 'approve' and (
            active.get(body.source, body.target) != body.target
            or body.target in active or body.source in active.values()
        ):
            raise HTTPException(409, 'overlapping_group')
        decisions[body.key] = dict(source=body.source, target=body.target, key=body.key,
                                   action=body.action, note=note, at=stamp())
        return dict(kind='catalog_group', entry=body.source, chosen=body.target,
                    decision='catalog_'+body.action, note=note, at=decisions[body.key]['at'],
                    actor='local_operator', run_id='catalog', source_key=body.key)

    change(apply)
    return {'ok': True}


@app.get('/api/products')
def products(q:str=Query('',max_length=100),category:str=Query('',max_length=100),
             sort:Literal['name','price','sku']='name',page:int=Query(1,ge=1,le=2500)):
    data = get_data()
    display = catalog_display_names(data['products'])
    state = read()
    category_overrides = approved_categories({p['id']:p for p in data['products']}, state)
    products_with_categories = [dict(p,category=category_overrides.get(p['id'],p['category'])) for p in data['products']]
    reviews = state['reviews'].values()
    counts = {}
    for review in reviews:
        if review['state']=='approved':
            chosen = review['chosen']
            counts[chosen] = counts.get(chosen,0)+1
    if data.get('clean_mode'):
        catalog_ids = {p['id'] for p in data['products']}
        for item in data['items']:
            if item['product_id'] in catalog_ids and item.get('original_product_id') not in catalog_ids:
                counts[item['product_id']] = counts.get(item['product_id'],0)+1
    query_key = normalize(q)
    query_text = q.casefold()
    nearby_keys = set(spelling_keys(query_key))
    rows = []
    for product in products_with_categories:
        if category and product['category'] != category:
            continue
        name = product['name'] or ''
        name_key = normalize(name)
        direct = query_text in (name+' '+(product['sku'] or '')).casefold() or (
            bool(query_key) and query_key in name_key
        )
        if direct or nearby_keys.intersection(spelling_keys(name_key)):
            rows.append(dict(product, related_match=not direct))
    rows.sort(key=lambda p:(p['related_match'],p[{'price':'sale_price'}.get(sort,sort)]))
    by_id = {p['id']:p for p in products_with_categories}
    return {'rows':[dict(p,display_name=display[p['id']],mappings=counts.get(p['id'],0),
                         reporting_label=by_id.get(p.get('reporting_target'),p).get('reporting_label')) for p in rows[(page-1)*20:page*20]],
            'total':len(rows),'categories':sorted({p['category'] for p in products_with_categories if p['category']})}

@app.get('/api/products/{entry}')
def product_detail(entry:int):
    data = get_data()
    product = next((p for p in data['products'] if p['id']==entry),None)
    if product is None:
        raise HTTPException(404,'product_not_found')
    reviews = read()['reviews']
    catalog_ids = {p['id'] for p in data['products']}
    invoices = {i['id'] for i in data['invoices']}
    applied = []
    for item in data['items']:
        if data.get('clean_mode') and item['invoice_id'] in invoices and item['product_id']==entry \
                and item.get('original_product_id') not in catalog_ids:
            applied.append({'id':item['id'],'run_id':'clean','evidence':item['link_evidence']})
        if item['invoice_id'] not in invoices or item['product_id'] in catalog_ids:
            continue
        review = reviews.get(str(item['id']))
        if review and review['state']=='approved' and review['chosen']==entry and review['source_key']==identity(item):
            applied.append({'id':item['id'],'run_id':review['run_id'],'reviewed':review['reviewed']})
    return {'applied':applied[:20],'total':len(applied)}

@app.get('/api/invoices')
def invoices(q:str=Query('',max_length=100),page:int=Query(1,ge=1,le=2500)):
    rows = [dict(id=i['id'],number=i['number'],day=i['day'],total=i['total'],status=i['status'],
                 sales_person_id=i['sales_person_id']) for i in reversed(get_data()['invoices']) if q.casefold() in i['number'].casefold()]
    return {'rows':rows[(page-1)*20:page*20],'total':len(rows)}

@app.get('/api/invoices/{entry}')
def invoice(entry:int):
    data=get_data()
    row=next((i for i in data['invoices'] if i['id']==entry),None)
    if row is None:
        raise HTTPException(404,'invoice_not_found')
    catalog = {p['id']:p for p in data['products']}
    reviews = read()['reviews']
    display = catalog_display_names(data['products'])
    lines = []
    for item in data['items']:
        if item['invoice_id']!=entry:
            continue
        review = reviews.get(str(item['id']))
        chosen = review['chosen'] if review and review['state']=='approved' and review['source_key']==identity(item) else None
        product_id = chosen or item['product_id']
        catalog_name = catalog.get(product_id, {}).get('name')
        original = item['product_name']
        standard = not item['manual_product'] and (
            chosen in catalog or (bool(normalize(original)) and normalize(original) == normalize(catalog_name))
        )
        lines.append(dict(item, canonical=catalog_name,
                          display_name=display[product_id] if standard else original))
    details = {'subtotal': row['subtotal'], 'discount': row['discount_amount'],
               'shipping': row['shipping_price']} if data.get('clean_mode') else {}
    return {'number':row['number'],'total':row['total'],'paid':None if data.get('file_mode') else row['paid_amount'],
            'branch':row['branch'],'lines':lines,**details}

@app.get('/api/jobs')
def jobs():
    return read()['jobs']

def new_job(dry_run=False):
    return dict(id=uuid4().hex[:12],dry_run=dry_run,status='running',stage='snapshot',scanned=0,total=0,
                issues=0,manual=0,missing=0,candidates=0,ai_calls=0,ai_validated=0,issue_samples=[],
                started=stamp(),batch_size=BATCH)

@app.get('/api/imports')
def import_list():
    return file_list()

def import_data(body):
    if not isinstance(body,dict) or set(body)-{'name','sales','catalog'}:
        raise HTTPException(422,{'code':'invalid_payload'})
    name, sales, catalog = (body.get(k) for k in ('name','sales','catalog'))
    if not isinstance(name,str) or not name.strip() or len(name)>160 or not isinstance(sales,str) or (catalog is not None and not isinstance(catalog,str)):
        raise HTTPException(422,{'code':'invalid_payload'})
    try:
        dataset=parse_sales(sales,catalog)
    except ImportErrorDetail as exc:
        raise HTTPException(422,exc.detail) from None
    job=new_job()
    key=uuid4().hex
    info=dict(id=key,name=name.split('/')[-1].split(chr(92))[-1],at=stamp(),rows=len(dataset['items']),
              invoices=len(dataset['invoices']),catalog=dataset['catalog_provided'])
    if not create_file(info,dataset,job):
        raise HTTPException(409,{'code':'workspace_limit'})
    token=workspace.set(key)
    try:
        launch(job['id'])
    finally:
        workspace.reset(token)
    return {'workspace':info,'job':job['id']}

@app.post('/api/imports',status_code=202)
async def upload(request:Request):
    buffer=bytearray()
    async for block in request.stream():
        if len(buffer)+len(block)>MAX_UPLOAD_BYTES:
            raise HTTPException(413,{'code':'file_too_large'})
        buffer.extend(block)
    try:
        body=json.loads(buffer)
    except (UnicodeError,ValueError,RecursionError):
        raise HTTPException(422,{'code':'invalid_payload'}) from None
    return await run_in_threadpool(import_data,body)

@app.get('/api/jobs/{job_id}/report.csv')
def download_report(job_id:str):
    import csv
    from io import StringIO
    job=next((j for j in read()['jobs'] if j['id']==job_id),None)
    if not job or job['status']!='completed':
        raise HTTPException(404,'report_not_ready')
    report=StringIO()
    writer=csv.writer(report)
    writer.writerow(('metric','value'))
    for key in ('scanned','issues','manual','missing','catalog_duplicates','name_variant_count','candidates','ai_calls','ai_validated'):
        writer.writerow((key,job.get(key,0)))
    writer.writerow(())
    writer.writerow(('issue_type','count'))
    for key,count in sorted(job.get('issue_counts',{}).items()):
        writer.writerow((key,count))
    writer.writerow(())
    writer.writerow(('sample_item_id','csv_line','flags'))
    for item in job['issue_samples']:
        writer.writerow((item['id'],item.get('file_line',''),'|'.join(item['flags'])))
    return Response('\ufeff'+report.getvalue(),media_type='text/csv; charset=utf-8',
                    headers={'Content-Disposition':'attachment; filename="amira-quality-report.csv"'})

@app.get('/api/jobs/{job_id}/normalized.csv')
def download_normalized(job_id:str):
    import csv
    from io import StringIO
    job=next((j for j in read()['jobs'] if j['id']==job_id),None)
    if not job or job['status']!='completed' or 'name_variants' not in job:
        raise HTTPException(404,'normalized_export_not_ready')
    data=get_data(fresh=True)
    if snapshot_fingerprint(data)!=job.get('signature'):
        raise HTTPException(409,'source_changed')
    report=StringIO()
    writer=csv.writer(report)
    writer.writerow(('item_id','invoice_id','source_product_id','normalized_product_name'))
    for item in data['items']:
        writer.writerow((item['id'],item['invoice_id'],item['product_id'],normalize(item['product_name'])))
    return Response('\ufeff'+report.getvalue(),media_type='text/csv; charset=utf-8',
                    headers={'Content-Disposition':'attachment; filename="amira-normalized-names.csv"'})

@app.post('/api/jobs',status_code=202)
def start_run(payload:RunInput):
    if MODE=='file' and not workspace.get():
        raise HTTPException(409,'import_required')
    job=new_job(payload.dry_run)
    def create(state):
        if any(j['status']=='running' for j in state['jobs']):
            raise HTTPException(409,'job_running')
        state['jobs'] = ([job]+state['jobs'])[:20]
    change(create)
    launch(job['id'])
    return {'id':job['id']}

@app.post('/api/jobs/{job_id}/resume',status_code=202)
def resume(job_id:str):
    def retry(state):
        j=next((j for j in state['jobs'] if j['id']==job_id),None)
        if not j or j['status']!='failed' or j.get('error')=='source_changed' or any(x['status']=='running' for x in state['jobs']):
            raise HTTPException(409,'cannot_resume')
        j.update(status='running',stage='snapshot',error=None)
    change(retry)
    launch(job_id)
    return {'id':job_id}

@app.get('/api/reviews')
def reviews(page:int=Query(1,ge=1,le=2500)):
    rows = sorted(read()['reviews'].values(),key=lambda r:(r['state']!='pending',r['id']))
    return {'rows':rows[(page-1)*15:page*15],'total':len(rows)}

@app.post('/api/reviews/{entry}')
def decide(entry:int,decision:Decision):
    note = decision.note.strip()
    if len(note)<3:
        raise HTTPException(422,'review_note_required')
    data=get_data(fresh=True)
    item=next((i for i in data['items'] if i['id']==entry),None)
    catalog={p['id']:p for p in data['products']}
    if item is None:
        raise HTTPException(409,'stale_proposal')
    name, flags = classify(item,catalog,{i['id'] for i in data['invoices']})
    if not {'missing_link','invalid_product'}.intersection(flags) or 'invalid_invoice' in flags:
        raise HTTPException(409,'stale_proposal')
    current_key=proposal_identity(item,candidates_for(name,catalog))
    def accept(state):
        proposal=state['reviews'].get(str(entry))
        if not proposal or proposal['state']!='pending' or proposal['proposal_key']!=current_key or decision.proposal_key!=current_key:
            raise HTTPException(409,'stale_proposal')
        if decision.action=='approve' and decision.candidate_id not in {c['id'] for c in proposal['candidates']}:
            raise HTTPException(422,'candidate_required')
        chosen=decision.candidate_id if decision.action=='approve' else None
        new_state='approved' if chosen is not None else 'rejected'
        proposal.update(state=new_state,chosen=chosen,note=note,reviewed=stamp())
        return dict(entry=entry,chosen=chosen,decision=new_state,actor='local_operator',note=note,at=proposal['reviewed'],
                    run_id=proposal['run_id'],source_key=proposal['source_key'],proposal_key=current_key)
    change(accept)
    return {'saved':True}

@app.get('/api/audit')
def history():
    return audit()

@app.get('/api/forecast')
def projection(measure:Literal['sales','units']='sales'):
    metrics = dashboard()
    series = metrics['units_trend' if measure=='units' else 'trend']
    return dict(forecast(series),series=series)

@app.post('/api/twin')
def twin(request:Scenarios):
    observed=dashboard()
    return {'baseline':observed['line_sales'],'available':observed['available'],
            'a':simulate(observed,request.a),'b':simulate(observed,request.b)}

from backend.pos import router as pos_router
if POS_ENABLED:
    app.include_router(pos_router)

dist=Path(__file__).parent.parent/'frontend'/'dist'
if dist.exists():
    app.mount('/',StaticFiles(directory=dist,html=True),name='web')
