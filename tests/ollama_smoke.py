"""Exercise actual loopback model inference using only AMIRA's synthetic fixture."""
import os
from pathlib import Path
import tempfile
import time
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as staging:
    os.environ['AMIRA_MODE']='demo'
    os.environ['AMIRA_DEMO_DB']=str(Path(staging)/'ollama.sqlite3')
    from backend.app import app
    with TestClient(app,base_url='http://127.0.0.1') as c:
        health=c.get('/api/health').json()
        assert health['ollama'],'Configured local Ollama model is unavailable'
        headers={'x-amira-session':health['session']}
        response=c.post('/api/jobs',headers=headers,json={})
        assert response.status_code==202,response.text
        deadline=time.monotonic()+180
        while time.monotonic()<deadline:
            job=c.get('/api/jobs').json()[0]
            if job['status']!='running':
                break
            time.sleep(.75)
        rows=c.get('/api/reviews').json()['rows']
        states=[r['ai']['status'] for r in rows]
        print({'status':job['status'],'scanned':job['scanned'],'issues':job['issues'],
               'proposals':job['candidates'],'sent':job['ai_calls'],'validated':job['ai_validated'],
               'assessment_statuses':states},flush=True)
        assert job['status']=='completed' and job['ai_calls']>0 and job['ai_validated']>0
        assert all(r['state']=='pending' for r in rows)
