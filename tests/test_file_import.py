import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from backend.file_import import ImportErrorDetail, parse_sales

SALES='invoice_number,invoice_date,product_name,quantity,unit_price,sku\nS-1,2026-11-01,دبدوب وردى,2,100,\nS-1,2026-11-01,بطانية نجوم,1,250,BL\n'
CATALOG='sku,product_name,catalog_price\nTB,دبدوب وردي,100\nBL,بطانية نجوم,135\n'

class FileImport(unittest.TestCase):
    def test_validation_and_totals(self):
        data=parse_sales(SALES,CATALOG)
        self.assertEqual(data['invoices'][0]['total'],450)
        self.assertEqual([item['product_id'] for item in data['items']],[None,2])
        self.assertEqual([item['file_line'] for item in data['items']],[2,3])
        data=parse_sales(SALES.replace(',',';'))
        self.assertEqual(len(data['products']),2)
        for source,code in [
            (SALES.replace('invoice_date','date'),'missing_column'),
            (SALES.replace('2026-11-01','01/11/2026',1),'invalid_value'),
            (SALES.replace('2026-11-01','2026-11-02',1),'date_conflict'),
            (SALES.replace(',2,100,',',2,NaN,'),'invalid_value'),
        ]:
            with self.subTest(code=code),self.assertRaises(ImportErrorDetail) as caught:
                parse_sales(source,CATALOG)
            self.assertEqual(caught.exception.detail['code'],code)

    def test_upload_starts_processing_and_keeps_datasets_separate(self):
        from backend.app import app
        from backend.storage import file_engine
        from fastapi.testclient import TestClient

        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,{'AMIRA_FILE_DB':str(Path(root)/'files.sqlite3')}),patch('ai_engine.pipeline.model_health',return_value=False),patch('backend.app.model_health',return_value=False):
            file_engine.cache_clear()
            try:
                with TestClient(app,base_url='http://127.0.0.1') as client:
                    session={'x-amira-session':client.get('/api/health').json()['session']}
                    first=client.post('/api/imports',headers=session,json={'name':'invalid.csv','sales':'bad\n1'})
                    self.assertEqual(first.status_code,422)
                    self.assertEqual(client.get('/api/imports').json(),[])
                    uploaded=client.post('/api/imports',headers=session,json={'name':'sales.csv','sales':SALES,'catalog':CATALOG})
                    self.assertEqual(uploaded.status_code,202,uploaded.text)
                    key=uploaded.json()['workspace']['id']
                    ws={**session,'x-amira-workspace':key}
                    self.assertEqual(client.get('/api/health',headers=ws).json()['mode'],'file')
                    job=self.wait(client,ws)
                    self.assertEqual(job['scanned'],2)
                    self.assertEqual(job['issue_counts'],{'missing_link':1,'price_outlier':1})
                    self.assertEqual(client.get('/api/dashboard',headers=ws).json()['revenue'],450)
                    self.assertEqual(client.get('/api/reviews',headers=ws).json()['total'],1)
                    report=client.get('/api/jobs/'+job['id']+'/report.csv',headers=ws)
                    self.assertEqual(report.status_code,200)
                    self.assertIn('price_outlier,1',report.text)
                    second=client.post('/api/imports',headers=session,json={'name':'separate.csv','sales':SALES})
                    self.assertEqual(second.status_code,202)
                    ws2={**session,'x-amira-workspace':second.json()['workspace']['id']}
                    self.wait(client,ws2)
                    self.assertEqual(client.get('/api/reviews',headers=ws2).json()['total'],0)
                    self.assertEqual(client.get('/api/reviews',headers=ws).json()['total'],1)
                    self.assertEqual(client.get('/api/imports',headers=ws2).json()[1]['id'],key)
                    self.assertEqual(client.get('/api/jobs/'+job['id']+'/report.csv',headers=ws2).status_code,404)
                    self.assertEqual(client.get('/api/dashboard',headers=ws2).json()['gross_margin'],None)
            finally:
                file_engine().dispose()
                file_engine.cache_clear()

    def wait(self,client,headers):
        for _ in range(100):
            job=client.get('/api/jobs',headers=headers).json()[0]
            if job['status']!='running':
                self.assertEqual(job['status'],'completed',job)
                return job
            time.sleep(.02)
        self.fail('Processing did not complete')
