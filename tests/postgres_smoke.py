"""Run after postgres_fixture.sql, source_grants.sql and the target migration."""
import os
import time
from unittest.mock import patch
import psycopg
from fastapi.testclient import TestClient
from backend.app import app

def prohibited(dsn,sql):
    with psycopg.connect(dsn.replace('postgresql+psycopg://','postgresql://')) as c:
        try:
            c.execute(sql)
        except psycopg.errors.InsufficientPrivilege:
            c.rollback()
        else:
            raise AssertionError('Permission unexpectedly granted')

source=os.environ['AMIRA_SOURCE_DSN']
target=os.environ['AMIRA_TARGET_DSN']
for sql in ("update public.products set name='test'", 'create temp table denied(id int)', 'select name from public.sales_people'):
    prohibited(source,sql)
for sql in ('delete from amira_audit.os_review_audit','update amira_audit.os_review_audit set payload=null',
            'create table amira_clean.denied(id int)'):
    prohibited(target,sql)

with patch('ai_engine.pipeline.model_health',return_value=False), patch('backend.app.model_health',return_value=False):
    with TestClient(app,base_url='http://127.0.0.1') as c:
        health=c.get('/api/health').json()
        assert health['mode']=='real' and health['source'] and health['target'],health
        headers={'x-amira-session':health['session']}
        assert c.get('/api/dashboard').json()['revenue']==100
        assert c.post('/api/jobs',headers=headers,json={}).status_code==202
        for _ in range(100):
            job=c.get('/api/jobs').json()[0]
            if job['status']!='running':
                break
            time.sleep(.03)
        assert (job['status'],job['scanned'],job['candidates'])==('completed',1,1),job
        proposal=c.get('/api/reviews').json()['rows'][0]
        response=c.post('/api/reviews/1',headers=headers,json={'action':'approve','note':'synthetic PG approval',
            'candidate_id':1,'proposal_key':proposal['proposal_key']})
        assert response.status_code==200,response.text
        assert c.get('/api/dashboard').json()['mapped']==1
        assert c.get('/api/audit').json()[0]['chosen']==1
    with TestClient(app,base_url='http://127.0.0.1') as c:
        assert c.get('/api/dashboard').json()['mapped']==1
print('PostgreSQL: least-privilege denials, source extraction, target writes, audit and persistence verified with synthetic rows.')
