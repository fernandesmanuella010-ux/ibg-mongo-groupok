"""Test de fumée minimal. Lancer avec: pytest -q"""
import os, tempfile
from fastapi.testclient import TestClient

def test_health_and_transaction():
    tmp=tempfile.mkdtemp()
    os.environ['IBG_API_KEY']='test-only-key'
    os.environ['IBG_DATA_DIR']=tmp
    os.environ['IBG_EVIDENCE_DIR']=tmp+'/evidence'
    from app.main import app
    client=TestClient(app)
    assert client.get('/api/health').status_code==200
    headers={'X-IBG-Key':'test-only-key'}
    payload={'sender':'Entité A','beneficiary':'Entité B','amount':1200,'currency':'EUR','reference':'TEST-1'}
    assert client.post('/api/transactions',headers=headers,json=payload).status_code==200
    assert client.get('/api/dashboard',headers=headers).json()['transactions']==1

# Extension smoke tests for the local 1.3 APIs.
def test_ibg13_local_modules(monkeypatch):
    import os, tempfile
    from fastapi.testclient import TestClient
    os.environ['IBG_API_KEY']='ibg13-test-key'
    tmp=tempfile.mkdtemp()
    os.environ['IBG_DATA_DIR']=tmp
    os.environ['IBG_EVIDENCE_DIR']=tmp+'/evidence'
    import app.main as main
    monkeypatch.setattr(main,'API_KEY','ibg13-test-key')
    monkeypatch.setattr(main,'DB_PATH',__import__('pathlib').Path(tmp)/'ibg.sqlite3')
    monkeypatch.setattr(main,'EVIDENCE_DIR',__import__('pathlib').Path(tmp)/'evidence')
    main.EVIDENCE_DIR.mkdir(parents=True,exist_ok=True)
    client=TestClient(main.app)
    h={'X-IBG-Key':'ibg13-test-key'}
    case=client.post('/api/cases',headers=h,json={'title':'Dossier de test','description':'test de route','owner':'Test'}).json()
    assert case['id']
    entry=client.post(f"/api/cases/{case['id']}/entries",headers=h,json={'entry_type':'OBSERVATION','content':'Observation test vérifiable'}).json()
    assert entry['entry_type']=='OBSERVATION'
    osint=client.post('/api/osint/sources',headers=h,json={'subject':'Entité test','source_name':'Site officiel','url':'https://example.org','summary':'Source notée pour vérification','classification':'A_VERIFIER'}).json()
    assert osint['id']
    graph=client.get('/api/network/graph',headers=h).json()
    assert isinstance(graph['nodes'],list) and isinstance(graph['edges'],list)
    siem=client.post('/api/siem/import',headers=h,files={'file':('sample.json',b'{"events":[{"timestamp":"2026-01-01T12:00:00Z","source":"test-host","event_type":"login","message":"failed login attempt","severity":"HIGH"}]}','application/json')}).json()
    assert siem['imported']==1
    assert client.get('/api/siem/events',headers=h).json()[0]['severity']=='HIGH'
