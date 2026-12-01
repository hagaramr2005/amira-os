import os
import tempfile
import time
import unittest
from unittest.mock import patch
from pathlib import Path

# Force isolation from any operator configuration.
temporary = tempfile.TemporaryDirectory()
os.environ['AMIRA_MODE']='demo'
os.environ['AMIRA_DEMO_DB']=str(Path(temporary.name)/'test.sqlite3')

from fastapi.testclient import TestClient
from backend.app import app
from ai_engine.pipeline import assess, normalize
from backend.source import demo

class Workflow(unittest.TestCase):
    def test_01_demo_end_to_end(self):
        with patch('ai_engine.pipeline.model_health',return_value=False), patch('backend.app.model_health',return_value=False):
            with TestClient(app,base_url='http://127.0.0.1') as c:
                health=c.get('/api/health').json()
                self.assertEqual((health['mode'],health['source'],health['target'],health['ollama']),('demo',True,True,False))
                headers={'x-amira-session':health['session']}
                before=c.get('/api/dashboard').json()
                self.assertEqual(before['revenue'],sum(i['total'] for i in demo()['invoices']))
                self.assertEqual((before['count'],before['unresolved'],before['discrepancy']),(84,5,10))
                fixture=demo()
                line_cost=sum(i['quantity']*i['unit_cost_price'] for i in fixture['items'])
                self.assertEqual(before['line_cost'],line_cost)
                self.assertAlmostEqual(before['gross_margin'],100*(before['line_sales']-line_cost)/before['line_sales'])
                self.assertEqual(before['net_collected'],sum(p['amount'] for p in fixture['payments'])-sum(r['amount'] for r in fixture['refunds']))
                self.assertEqual(sum(p['value'] for p in before['segments']),before['customers'])
                self.assertEqual(before['discrepancy_count'],1)
                self.assertEqual(c.get('/api/dashboard?start=2026-09-01&end=2026-09-01').json()['count'],1)
                self.assertEqual(c.get('/api/dashboard?start=2026-09-02&end=2026-09-01').status_code,422)
                self.assertEqual(c.get('/api/invoices?page=2').json()['total'],84)
                self.assertNotIn('customer_id',c.get('/api/invoices/3').json())
                self.assertEqual(c.get('/api/products?q=نجوم').json()['total'],1)
                self.assertEqual(c.post('/api/jobs',json={}).status_code,403)
                self.assertEqual(c.get('/api/health',headers={'host':'example.test'}).status_code,403)

                def run(dry):
                    response=c.post('/api/jobs',json={'dry_run':dry},headers=headers)
                    self.assertEqual(response.status_code,202,response.text)
                    for _ in range(100):
                        job=c.get('/api/jobs').json()[0]
                        if job['status']!='running':
                            self.assertEqual(job['status'],'completed',job)
                            return job
                        time.sleep(.03)
                    self.fail('Job did not finish')

                dry=run(True)
                self.assertEqual(c.get('/api/reviews').json()['total'],0)
                job=run(False)
                self.assertEqual((job['scanned'],job['issues'],job['manual'],job['candidates'],job['ai_validated']),(84,5,1,4,0))
                self.assertEqual(dry['issues'],job['issues'])
                rows=c.get('/api/reviews').json()['rows']
                self.assertTrue(all(r['ai']['status']=='unavailable' for r in rows))
                for review,action in zip(rows,('approve','reject')):
                    payload={'action':action,'candidate_id':review['candidates'][0]['id'],'note':'قرار اختبار',
                             'proposal_key':review['proposal_key']}
                    response=c.post(f"/api/reviews/{review['id']}",headers=headers,json=payload)
                    self.assertEqual(response.status_code,200,response.text)
                    self.assertEqual(c.post(f"/api/reviews/{review['id']}",headers=headers,json=payload).status_code,409)
                self.assertEqual([r['decision'] for r in c.get('/api/audit').json()],['rejected','approved'])
                self.assertEqual(c.get('/api/dashboard').json()['unresolved'],4)
                self.assertEqual(c.get('/api/dashboard').json()['mapped'],1)
                self.assertEqual(c.get('/api/products/3').json()['total'],1)
                self.assertEqual(c.get('/api/dashboard').json()['revenue'],before['revenue'])
                self.assertEqual(c.get('/api/invoices/3').json()['lines'][0]['canonical'],'دبدوب وردي')
                self.assertEqual(c.get('/api/forecast').json()['holdout'],7)
                self.assertEqual(sum(p['value'] for p in c.get('/api/forecast?measure=units').json()['series']),before['units'])
                scenarios={'a':{'demand':0,'price':0,'growth':0},'b':{'demand':20,'price':5,'growth':0}}
                twin=c.post('/api/twin',headers=headers,json=scenarios).json()
                self.assertEqual(twin['a']['revenue'],twin['baseline'])
                self.assertAlmostEqual(twin['b']['revenue'],round(twin['baseline']*1.26,2))
                self.assertIn('stock_gap',twin['b'])
                run(False)
                self.assertEqual(c.get('/api/dashboard').json()['mapped'],1)
                self.assertEqual(len(c.get('/api/audit').json()),2)

    def test_02_resume_from_committed_batch(self):
        from ai_engine.pipeline import classify
        calls=0
        def fail_after_first_batch(*args):
            nonlocal calls
            calls += 1
            if calls==26:
                raise RuntimeError('Synthetic worker interruption')
            return classify(*args)
        with patch('ai_engine.pipeline.model_health',return_value=False), patch('backend.app.model_health',return_value=False):
            with TestClient(app,base_url='http://127.0.0.1') as c:
                headers={'x-amira-session':c.get('/api/health').json()['session']}
                def finished():
                    for _ in range(100):
                        job=c.get('/api/jobs').json()[0]
                        if job['status']!='running':
                            return job
                        time.sleep(.03)
                    self.fail('Job did not finish')
                with patch('ai_engine.pipeline.classify',side_effect=fail_after_first_batch):
                    job_id=c.post('/api/jobs',headers=headers,json={}).json()['id']
                    job=finished()
                    self.assertEqual((job['status'],job['scanned']),('failed',25))
                self.assertEqual(c.post(f'/api/jobs/{job_id}/resume',headers=headers,json={}).status_code,202)
                job=finished()
                self.assertEqual((job['status'],job['scanned'],job['issues']),('completed',84,5))
                self.assertEqual([c['scanned'] for c in job['checkpoints']],[25,50,75,84])

    def test_03_normalization_and_model_contract(self):
        self.assertEqual(normalize(' بطانيَة  Stars '),'بطانيه نجوم')
        candidates=[{'id':3,'name':'دبدوب وردي'}]
        item={'product_name':'دبدوب وردى'}
        with patch('ai_engine.pipeline.local_call',return_value={'message':{'content':'{"candidate_id":3,"assessment":"plausible","reason":"مطابقة لغوية"}'}}) as call:
            self.assertEqual(assess(item,candidates)['status'],'validated')
            self.assertEqual(call.call_args.args[0],'/api/chat')
            self.assertEqual(call.call_args.args[1]['model'],'qwen2.5:3b')
        for malformed in ('{}','{"candidate_id":41,"assessment":"plausible","reason":"x"}',
                          '{"candidate_id":"3","assessment":"plausible","reason":"x"}'):
            with patch('ai_engine.pipeline.local_call',return_value={'message':{'content':malformed}}):
                self.assertEqual(assess(item,candidates)['status'],'invalid')

if __name__=='__main__':
    unittest.main(verbosity=2)
