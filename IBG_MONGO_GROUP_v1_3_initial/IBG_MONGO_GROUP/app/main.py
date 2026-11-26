from __future__ import annotations
import csv, hashlib, io, json, os, re, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, UploadFile, File, Depends, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv('IBG_DATA_DIR', ROOT / 'data'))
EVIDENCE_DIR = Path(os.getenv('IBG_EVIDENCE_DIR', ROOT / 'evidence'))
DB_PATH = DATA_DIR / 'ibg.sqlite3'
API_KEY = os.getenv('IBG_API_KEY', 'local-dev-change-me')
MAX_UPLOAD = int(os.getenv('IBG_MAX_UPLOAD_MB', '15')) * 1024 * 1024
DATA_DIR.mkdir(parents=True, exist_ok=True); EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title='IBG — Intelligence Banking & Financial Tracking', version='1.3.0', description='Outil de traçabilité, rapprochement et gestion de preuves. Ne se connecte pas aux banques.')
app.mount('/static', StaticFiles(directory=ROOT/'app'/'static'), name='static')

SCHEMA = '''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS transactions (
 id TEXT PRIMARY KEY, reference TEXT, uetr TEXT, direction TEXT NOT NULL DEFAULT 'INCONNUE',
 sender TEXT NOT NULL, beneficiary TEXT NOT NULL, source_bank TEXT, destination_bank TEXT,
 source_country TEXT, destination_country TEXT, amount REAL NOT NULL, currency TEXT NOT NULL,
 received_amount REAL, received_currency TEXT, fees REAL DEFAULT 0, transaction_date TEXT,
 value_date TEXT, status TEXT NOT NULL DEFAULT 'A_VERIFIER', notes TEXT DEFAULT '',
 source_file TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tx_ref ON transactions(reference);
CREATE INDEX IF NOT EXISTS idx_tx_uetr ON transactions(uetr);
CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(transaction_date);
CREATE TABLE IF NOT EXISTS evidence (
 id TEXT PRIMARY KEY, transaction_id TEXT NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
 filename TEXT NOT NULL, stored_name TEXT NOT NULL, mime_type TEXT, size_bytes INTEGER NOT NULL,
 sha256 TEXT NOT NULL, description TEXT DEFAULT '', uploaded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
 id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT NOT NULL, action TEXT NOT NULL,
 entity_type TEXT NOT NULL, entity_id TEXT, details_json TEXT NOT NULL, occurred_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reconciliation_runs (
 id TEXT PRIMARY KEY, created_at TEXT NOT NULL, actor TEXT NOT NULL,
 candidate_count INTEGER NOT NULL, result_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reconciliation_decisions (
 id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES reconciliation_runs(id),
 transaction_a TEXT NOT NULL REFERENCES transactions(id), transaction_b TEXT NOT NULL REFERENCES transactions(id),
 decision TEXT NOT NULL, reason TEXT NOT NULL, actor TEXT NOT NULL, decided_at TEXT NOT NULL,
 UNIQUE(run_id, transaction_a, transaction_b)
);
CREATE TABLE IF NOT EXISTS ibg_cases (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'NOUVEAU',
 owner TEXT DEFAULT '', opened_at TEXT NOT NULL, updated_at TEXT NOT NULL, conclusion TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS case_transactions (
 case_id TEXT NOT NULL REFERENCES ibg_cases(id) ON DELETE CASCADE,
 transaction_id TEXT NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
 PRIMARY KEY(case_id,transaction_id)
);
CREATE TABLE IF NOT EXISTS case_entries (
 id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES ibg_cases(id) ON DELETE CASCADE,
 entry_type TEXT NOT NULL, content TEXT NOT NULL, actor TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS osint_sources (
 id TEXT PRIMARY KEY, subject TEXT NOT NULL, source_name TEXT NOT NULL, url TEXT NOT NULL,
 collected_at TEXT NOT NULL, collector TEXT NOT NULL, summary TEXT NOT NULL, classification TEXT NOT NULL DEFAULT 'A_VERIFIER'
);
CREATE TABLE IF NOT EXISTS siem_events (
 id TEXT PRIMARY KEY, event_time TEXT NOT NULL, source TEXT NOT NULL, event_type TEXT NOT NULL,
 severity TEXT NOT NULL, message TEXT NOT NULL, imported_at TEXT NOT NULL, raw_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_case_status ON ibg_cases(status);
CREATE INDEX IF NOT EXISTS idx_siem_severity ON siem_events(severity);
'''
def db():
 c=sqlite3.connect(DB_PATH); c.row_factory=sqlite3.Row; c.executescript(SCHEMA); return c

def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def audit(c, actor, action, entity_type, entity_id, details):
 c.execute('INSERT INTO audit_events(actor,action,entity_type,entity_id,details_json,occurred_at) VALUES(?,?,?,?,?,?)', (actor,action,entity_type,entity_id,json.dumps(details,ensure_ascii=False),now()))
def auth(x_ibg_key: Optional[str]=Header(default=None)):
 if not x_ibg_key or not hashlib.sha256(x_ibg_key.encode()).digest() == hashlib.sha256(API_KEY.encode()).digest():
  raise HTTPException(401, 'Clé d’accès IBG absente ou invalide.')
 return 'operateur-local'

class TxIn(BaseModel):
 reference: str=''; uetr: str=''; direction: str='INCONNUE'; sender: str=Field(min_length=1); beneficiary: str=Field(min_length=1)
 source_bank: str=''; destination_bank: str=''; source_country: str=''; destination_country: str=''
 amount: float=Field(gt=0); currency: str=Field(min_length=3,max_length=3)
 received_amount: Optional[float]=None; received_currency: str=''; fees: float=Field(default=0,ge=0)
 transaction_date: str=''; value_date: str=''; status: str='A_VERIFIER'; notes: str=''

@app.on_event('startup')
def startup():
 c=db(); c.commit(); c.close()

@app.get('/')
def home(): return FileResponse(ROOT/'app'/'static'/'index.html')
@app.get('/api/health')
def health(): return {'status':'ok','product':'IBG','version':app.version,'database':'sqlite-local','bank_connection':False}
@app.get('/api/transactions')
def list_transactions(q:str='', status:str='', limit:int=500, _:str=Depends(auth)):
 c=db(); sql='SELECT transactions.*, (SELECT COUNT(*) FROM evidence WHERE evidence.transaction_id=transactions.id) AS evidence_count FROM transactions WHERE 1=1'; args=[]
 if q:
  sql += ' AND (reference LIKE ? OR uetr LIKE ? OR sender LIKE ? OR beneficiary LIKE ? OR source_country LIKE ? OR destination_country LIKE ?)'; args += [f'%{q}%']*6
 if status: sql+=' AND status=?'; args.append(status)
 sql+=' ORDER BY created_at DESC LIMIT ?'; args.append(min(max(limit,1),2000))
 rows=[dict(r) for r in c.execute(sql,args).fetchall()]; c.close(); return rows
@app.post('/api/transactions')
def create_tx(payload:TxIn, actor:str=Depends(auth)):
 c=db(); tid=str(uuid.uuid4()); t=now(); data=payload.model_dump()
 cols=list(data.keys()); c.execute(f"INSERT INTO transactions(id,{','.join(cols)},created_at,updated_at) VALUES({','.join(['?']*(len(cols)+3))})", [tid]+[data[k] for k in cols]+[t,t])
 audit(c,actor,'CREATE','transaction',tid,data); c.commit(); row=dict(c.execute('SELECT * FROM transactions WHERE id=?',(tid,)).fetchone()); c.close(); return row
@app.get('/api/transactions/{tid}')
def get_tx(tid:str, _:str=Depends(auth)):
 c=db(); row=c.execute('SELECT * FROM transactions WHERE id=?',(tid,)).fetchone()
 if not row: c.close(); raise HTTPException(404,'Transaction introuvable')
 out=dict(row); out['evidence']=[dict(x) for x in c.execute('SELECT id,filename,mime_type,size_bytes,sha256,description,uploaded_at FROM evidence WHERE transaction_id=?',(tid,))]; c.close(); return out
@app.patch('/api/transactions/{tid}')
def update_tx(tid:str, payload:dict, actor:str=Depends(auth)):
 allowed=set(TxIn.model_fields.keys()); data={k:v for k,v in payload.items() if k in allowed}
 if not data: raise HTTPException(400,'Aucun champ modifiable fourni.')
 c=db(); old=c.execute('SELECT * FROM transactions WHERE id=?',(tid,)).fetchone()
 if not old: c.close(); raise HTTPException(404,'Transaction introuvable')
 data['updated_at']=now(); c.execute('UPDATE transactions SET '+','.join(f'{k}=?' for k in data)+' WHERE id=?',list(data.values())+[tid]); audit(c,actor,'UPDATE','transaction',tid,{'before':dict(old),'changes':data}); c.commit(); row=dict(c.execute('SELECT * FROM transactions WHERE id=?',(tid,)).fetchone()); c.close(); return row
@app.post('/api/transactions/{tid}/evidence')
async def upload_evidence(tid:str, file:UploadFile=File(...), description:str='', actor:str=Depends(auth)):
 raw=await file.read(MAX_UPLOAD+1)
 if len(raw)>MAX_UPLOAD: raise HTTPException(413,'Fichier trop volumineux.')
 c=db(); exists=c.execute('SELECT id FROM transactions WHERE id=?',(tid,)).fetchone()
 if not exists: c.close(); raise HTTPException(404,'Transaction introuvable')
 eid=str(uuid.uuid4()); stored=f'{eid}_{Path(file.filename or "piece").name}'; (EVIDENCE_DIR/stored).write_bytes(raw); digest=hashlib.sha256(raw).hexdigest()
 c.execute('INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?,?)',(eid,tid,file.filename or stored,stored,file.content_type,len(raw),digest,description,now()))
 audit(c,actor,'UPLOAD_EVIDENCE','evidence',eid,{'transaction_id':tid,'filename':file.filename,'sha256':digest,'size':len(raw)}); c.commit(); c.close()
 return {'id':eid,'filename':file.filename,'size_bytes':len(raw),'sha256':digest,'message':'Pièce enregistrée. Son contenu n’est pas automatiquement authentifié.'}
@app.get('/api/evidence/{eid}')
def download_evidence(eid:str, _:str=Depends(auth)):
 c=db(); row=c.execute('SELECT * FROM evidence WHERE id=?',(eid,)).fetchone(); c.close()
 if not row: raise HTTPException(404,'Pièce introuvable')
 path=EVIDENCE_DIR/row['stored_name']; return FileResponse(path,filename=row['filename'],media_type=row['mime_type'] or 'application/octet-stream')

@app.post('/api/import/csv')
async def import_csv(file:UploadFile=File(...), actor:str=Depends(auth)):
 raw=await file.read(MAX_UPLOAD+1)
 if len(raw)>MAX_UPLOAD: raise HTTPException(413,'Fichier trop volumineux.')
 try: text=raw.decode('utf-8-sig')
 except UnicodeDecodeError: raise HTTPException(400,'CSV attendu en UTF-8.')
 sample=text[:4096]; dialect=csv.Sniffer().sniff(sample,delimiters=',;\t') if sample.strip() else csv.excel
 reader=csv.DictReader(io.StringIO(text),dialect=dialect)
 aliases={'reference':'reference','uetr':'uetr','direction':'direction','sender':'sender','emetteur':'sender','beneficiary':'beneficiary','beneficiaire':'beneficiary','source_bank':'source_bank','banque_source':'source_bank','destination_bank':'destination_bank','banque_destination':'destination_bank','source_country':'source_country','pays_source':'source_country','destination_country':'destination_country','pays_destination':'destination_country','amount':'amount','montant':'amount','currency':'currency','devise':'currency','received_amount':'received_amount','montant_recu':'received_amount','received_currency':'received_currency','devise_recue':'received_currency','fees':'fees','frais':'fees','transaction_date':'transaction_date','date':'transaction_date','value_date':'value_date','date_valeur':'value_date','status':'status','statut':'status','notes':'notes'}
 count=0; errors=[]; c=db()
 for line,row in enumerate(reader,2):
  norm={aliases.get((k or '').strip().lower(),(k or '').strip().lower()):(v or '').strip() for k,v in row.items() if k}
  try:
   sender=norm.get('sender',''); beneficiary=norm.get('beneficiary',''); amount=float(norm.get('amount','').replace(' ','').replace(',','.')); currency=norm.get('currency','').upper()
   if not sender or not beneficiary or amount<=0 or len(currency)!=3: raise ValueError('émetteur, bénéficiaire, montant positif et devise ISO à 3 lettres requis')
   tid=str(uuid.uuid4()); t=now(); keys=['reference','uetr','direction','sender','beneficiary','source_bank','destination_bank','source_country','destination_country','amount','currency','received_amount','received_currency','fees','transaction_date','value_date','status','notes']
   vals=[norm.get(k) or (None if k=='received_amount' else 0 if k=='fees' else 'INCONNUE' if k=='direction' else 'A_VERIFIER' if k=='status' else '') for k in keys]
   vals[keys.index('amount')]=amount
   if norm.get('received_amount'): vals[keys.index('received_amount')]=float(norm['received_amount'].replace(' ','').replace(',','.'))
   vals[keys.index('fees')]=float((norm.get('fees') or '0').replace(' ','').replace(',','.'))
   c.execute(f"INSERT INTO transactions(id,{','.join(keys)},source_file,created_at,updated_at) VALUES({','.join(['?']*(len(keys)+4))})",[tid]+vals+[file.filename,t,t]); count+=1
  except Exception as e: errors.append({'line':line,'error':str(e)})
 audit(c,actor,'IMPORT_CSV','transaction',None,{'filename':file.filename,'imported':count,'errors':len(errors)}); c.commit(); c.close(); return {'imported':count,'errors':errors[:100],'error_count':len(errors)}

class ReconciliationDecisionIn(BaseModel):
 transaction_a: str
 transaction_b: str
 decision: str = Field(pattern='^(CONFIRMER|REJETER|A_VERIFIER)$')
 reason: str = Field(min_length=10, max_length=2000)

@app.post('/api/reconcile')
def reconcile(actor:str=Depends(auth)):
 c=db(); rows=[dict(x) for x in c.execute('SELECT * FROM transactions ORDER BY transaction_date, created_at').fetchall()]; candidates=[]
 def norm(v): return re.sub(r'\s+',' ',str(v or '').strip().casefold())
 for i,a in enumerate(rows):
  for b in rows[i+1:]:
   reasons=[]; score=0; signals=[]
   if norm(a['uetr']) and norm(a['uetr'])==norm(b['uetr']): score+=40; reasons.append('UETR identique'); signals.append('uetr')
   if norm(a['reference']) and norm(a['reference'])==norm(b['reference']): score+=25; reasons.append('Référence identique'); signals.append('reference')
   sa,sb,ba,bb=map(norm,(a['sender'],b['sender'],a['beneficiary'],b['beneficiary']))
   if (sa and bb and sa==bb) or (sb and ba and sb==ba) or (sa and sb and ba and bb and sa==sb and ba==bb):
    score+=15; reasons.append('Parties cohérentes'); signals.append('parties')
   aa=float(a['amount'] or 0); ab=float(b['amount'] or 0)
   same_currency=bool(norm(a['currency'])) and norm(a['currency'])==norm(b['currency'])
   close=abs(aa-ab)<=max(1.0,0.01*max(aa,ab))
   if close: score+=10; reasons.append('Montants proches'); signals.append('amount')
   if same_currency: score+=5; reasons.append('Devise identique'); signals.append('currency')
   da,dbb=norm(a['direction']).upper(),norm(b['direction']).upper()
   outgoing={'SORTANT','SORTANTE','OUTGOING','DEBIT','DÉBIT'}; incoming={'ENTRANT','ENTRANTE','INCOMING','CREDIT','CRÉDIT'}
   compatible=(da in outgoing and dbb in incoming) or (dbb in outgoing and da in incoming)
   if compatible: score+=5; reasons.append('Sens sortant / entrant complémentaire'); signals.append('direction')
   if score>=50 and ('uetr' in signals or 'reference' in signals):
    candidates.append({'transaction_a':a['id'],'transaction_b':b['id'],'score':min(score,100),'reasons':reasons,'signals':signals,'direction_compatible':compatible,'amount_difference':round(abs(aa-ab),2),'currency_identical':same_currency,'decision':'A_VALIDER_MANUELLEMENT'})
 rid=str(uuid.uuid4()); created=now(); result={'candidates':candidates,'method':'Score indicatif pondéré : UETR 40, référence 25, parties 15, montant 10, devise 5, sens 5. Un score ne constitue jamais une preuve. Validation humaine et justificatifs requis.'}
 c.execute('INSERT INTO reconciliation_runs VALUES(?,?,?,?,?)',(rid,created,actor,len(candidates),json.dumps(result,ensure_ascii=False))); audit(c,actor,'RECONCILIATION_RUN','reconciliation',rid,{'candidate_count':len(candidates)}); c.commit(); c.close(); return {'id':rid,'created_at':created,**result}

@app.post('/api/reconciliations/{run_id}/decision')
def decide_reconciliation(run_id:str, payload:dict, actor:str=Depends(auth)):
 decision=str(payload.get('decision','')).upper(); reason=str(payload.get('reason','')).strip()
 if decision not in {'CONFIRMER','REJETER','A_VERIFIER'}: raise HTTPException(400,'Décision invalide.')
 if decision in {'CONFIRMER','REJETER'} and len(reason)<8: raise HTTPException(400,'Un motif détaillé (8 caractères minimum) est obligatoire.')
 a=str(payload.get('transaction_a','')); b=str(payload.get('transaction_b',''))
 if not a or not b or a==b: raise HTTPException(400,'Paire de transactions invalide.')
 c=db(); run=c.execute('SELECT result_json FROM reconciliation_runs WHERE id=?',(run_id,)).fetchone()
 if not run: c.close(); raise HTTPException(404,'Analyse introuvable.')
 result=json.loads(run['result_json']); pair=next((x for x in result.get('candidates',[]) if {x['transaction_a'],x['transaction_b']}=={a,b}),None)
 if not pair: c.close(); raise HTTPException(404,'Cette paire ne figure pas dans les correspondances de cette analyse.')
 did=str(uuid.uuid4()); decided=now()
 try: c.execute('INSERT INTO reconciliation_decisions VALUES(?,?,?,?,?,?,?,?)',(did,run_id,pair['transaction_a'],pair['transaction_b'],decision,reason,actor,decided))
 except sqlite3.IntegrityError: c.close(); raise HTTPException(409,'Une décision existe déjà pour cette paire dans cette analyse.')
 audit(c,actor,'RECONCILIATION_DECISION','reconciliation',run_id,{'transaction_a':a,'transaction_b':b,'decision':decision,'reason':reason})
 c.commit(); c.close(); return {'id':did,'run_id':run_id,'decision':decision,'reason':reason,'actor':actor,'decided_at':decided,'message':'Décision humaine enregistrée. Elle ne modifie pas automatiquement le statut bancaire des transactions.'}

@app.get('/api/reconciliations/{run_id}/decisions')
def get_reconciliation_decisions(run_id:str, _:str=Depends(auth)):
 c=db(); rows=[dict(r) for r in c.execute('SELECT * FROM reconciliation_decisions WHERE run_id=? ORDER BY decided_at DESC',(run_id,)).fetchall()]; c.close(); return rows

@app.get('/api/dashboard')
def dashboard(_:str=Depends(auth)):
 c=db(); rows=c.execute('SELECT * FROM transactions').fetchall(); total=len(rows); amount=sum(float(r['amount'] or 0) for r in rows); anomalies=sum(1 for r in rows if r['status'] in ('A_VERIFIER','ANOMALIE','INCOMPLET'))
 currencies={}
 for r in rows: currencies[r['currency']]=currencies.get(r['currency'],0)+float(r['amount'] or 0)
 evidence=c.execute('SELECT COUNT(*) n FROM evidence').fetchone()['n']; events=c.execute('SELECT COUNT(*) n FROM audit_events').fetchone()['n']; c.close()
 return {'transactions':total,'total_amount_by_currency':currencies,'to_review':anomalies,'evidence':evidence,'audit_events':events,'demo_data':False}

@app.get('/api/export/transactions.csv')
def export_transactions(_:str=Depends(auth)):
 c=db(); rows=[dict(r) for r in c.execute('SELECT * FROM transactions ORDER BY transaction_date').fetchall()]; c.close()
 output=io.StringIO(); fields=['id','reference','uetr','direction','sender','beneficiary','source_bank','destination_bank','source_country','destination_country','amount','currency','received_amount','received_currency','fees','transaction_date','value_date','status','notes','source_file','created_at','updated_at']
 writer=csv.DictWriter(output,fieldnames=fields); writer.writeheader(); writer.writerows(rows)
 from fastapi.responses import Response
 return Response(content='\ufeff'+output.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="ibg_transactions.csv"'})

@app.get('/api/audit')
def get_audit(limit:int=200, _:str=Depends(auth)):
 c=db(); rows=[dict(r) for r in c.execute('SELECT * FROM audit_events ORDER BY occurred_at DESC LIMIT ?',(min(max(limit,1),1000),))]; c.close()
 for r in rows: r['details']=json.loads(r.pop('details_json'))
 return rows
@app.get('/api/reconciliations')
def runs(limit:int=50, _:str=Depends(auth)):
 c=db(); rows=[dict(r) for r in c.execute('SELECT * FROM reconciliation_runs ORDER BY created_at DESC LIMIT ?',(min(max(limit,1),200),))]; c.close()
 for r in rows:r['result']=json.loads(r.pop('result_json'))
 return rows

@app.get('/api/reconciliations/{run_id}/decisions')
def list_reconciliation_decisions(run_id:str, _:str=Depends(auth)):
 c=db(); rows=[dict(r) for r in c.execute('SELECT * FROM reconciliation_decisions WHERE run_id=? ORDER BY decided_at DESC',(run_id,)).fetchall()]; c.close(); return rows


# ---------------- IBG 1.3 — modules API (local records only) ----------------
class CaseIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default='', max_length=10000)
    owner: str = Field(default='', max_length=200)
    status: str = Field(default='NOUVEAU', pattern='^(NOUVEAU|EN_COURS|EN_ATTENTE_VERIFICATION|EN_ANALYSE|CLOTURE|ARCHIVE)$')
    conclusion: str = Field(default='', max_length=10000)

class CaseEntryIn(BaseModel):
    entry_type: str = Field(pattern='^(OBSERVATION|HYPOTHESE|VERIFICATION|CONCLUSION|NOTE)$')
    content: str = Field(min_length=3, max_length=10000)

class OSINTIn(BaseModel):
    subject: str = Field(min_length=2, max_length=300)
    source_name: str = Field(min_length=2, max_length=300)
    url: str = Field(min_length=4, max_length=2000)
    summary: str = Field(min_length=3, max_length=10000)
    classification: str = Field(default='A_VERIFIER', pattern='^(FAIT_DOCUMENTE|A_VERIFIER|HYPOTHESE|CONTRADICTOIRE)$')

@app.get('/api/cases')
def cases_list(_:str=Depends(auth)):
    c=db(); rows=[dict(r) for r in c.execute('SELECT * FROM ibg_cases ORDER BY updated_at DESC').fetchall()]
    for item in rows: item['transaction_count']=c.execute('SELECT COUNT(*) FROM case_transactions WHERE case_id=?',(item['id'],)).fetchone()[0]
    c.close(); return rows

@app.post('/api/cases')
def case_create(payload:CaseIn, actor:str=Depends(auth)):
    c=db(); cid=str(uuid.uuid4()); t=now(); d=payload.model_dump()
    c.execute('INSERT INTO ibg_cases(id,title,description,status,owner,opened_at,updated_at,conclusion) VALUES(?,?,?,?,?,?,?,?)',(cid,d['title'],d['description'],d['status'],d['owner'],t,t,d['conclusion']))
    audit(c,actor,'CASE_CREATE','case',cid,d); c.commit(); row=dict(c.execute('SELECT * FROM ibg_cases WHERE id=?',(cid,)).fetchone()); c.close(); return row

@app.get('/api/cases/{case_id}')
def case_detail(case_id:str, _:str=Depends(auth)):
    c=db(); row=c.execute('SELECT * FROM ibg_cases WHERE id=?',(case_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'Dossier introuvable')
    out=dict(row); out['transactions']=[dict(x) for x in c.execute('SELECT t.* FROM transactions t JOIN case_transactions ct ON ct.transaction_id=t.id WHERE ct.case_id=?',(case_id,))]
    out['entries']=[dict(x) for x in c.execute('SELECT * FROM case_entries WHERE case_id=? ORDER BY created_at DESC',(case_id,))]; c.close(); return out

@app.patch('/api/cases/{case_id}')
def case_update(case_id:str,payload:dict,actor:str=Depends(auth)):
    allowed={'title','description','status','owner','conclusion'}; updates={k:v for k,v in payload.items() if k in allowed}
    if not updates: raise HTTPException(400,'Aucun champ valide à modifier')
    if 'status' in updates and updates['status'] not in {'NOUVEAU','EN_COURS','EN_ATTENTE_VERIFICATION','EN_ANALYSE','CLOTURE','ARCHIVE'}: raise HTTPException(400,'Statut de dossier invalide')
    c=db(); old=c.execute('SELECT * FROM ibg_cases WHERE id=?',(case_id,)).fetchone()
    if not old: c.close(); raise HTTPException(404,'Dossier introuvable')
    updates['updated_at']=now(); c.execute('UPDATE ibg_cases SET '+','.join(f'{k}=?' for k in updates)+' WHERE id=?',list(updates.values())+[case_id]); audit(c,actor,'CASE_UPDATE','case',case_id,{'before':dict(old),'changes':updates}); c.commit(); row=dict(c.execute('SELECT * FROM ibg_cases WHERE id=?',(case_id,)).fetchone()); c.close(); return row

@app.post('/api/cases/{case_id}/entries')
def case_entry_add(case_id:str,payload:CaseEntryIn,actor:str=Depends(auth)):
    c=db(); exists=c.execute('SELECT id FROM ibg_cases WHERE id=?',(case_id,)).fetchone()
    if not exists: c.close(); raise HTTPException(404,'Dossier introuvable')
    eid=str(uuid.uuid4()); t=now(); d=payload.model_dump(); c.execute('INSERT INTO case_entries VALUES(?,?,?,?,?,?)',(eid,case_id,d['entry_type'],d['content'],actor,t)); c.execute('UPDATE ibg_cases SET updated_at=? WHERE id=?',(t,case_id)); audit(c,actor,'CASE_ENTRY','case_entry',eid,{'case_id':case_id,**d}); c.commit(); c.close(); return {'id':eid,'case_id':case_id,'created_at':t,**d}

@app.post('/api/cases/{case_id}/transactions/{transaction_id}')
def case_link_transaction(case_id:str,transaction_id:str,actor:str=Depends(auth)):
    c=db(); case_exists=c.execute('SELECT 1 FROM ibg_cases WHERE id=?',(case_id,)).fetchone(); tx_exists=c.execute('SELECT 1 FROM transactions WHERE id=?',(transaction_id,)).fetchone()
    if not case_exists or not tx_exists: c.close(); raise HTTPException(404,'Dossier ou transaction introuvable')
    try: c.execute('INSERT INTO case_transactions VALUES(?,?)',(case_id,transaction_id))
    except sqlite3.IntegrityError: c.close(); raise HTTPException(409,'Transaction déjà liée à ce dossier')
    audit(c,actor,'CASE_LINK_TRANSACTION','case',case_id,{'transaction_id':transaction_id}); c.commit(); c.close(); return {'case_id':case_id,'transaction_id':transaction_id,'linked':True}

@app.get('/api/osint/sources')
def osint_list(_:str=Depends(auth)):
    c=db(); rows=[dict(r) for r in c.execute('SELECT * FROM osint_sources ORDER BY collected_at DESC').fetchall()]; c.close(); return rows


@app.post('/api/osint/sources')
def osint_add(payload:OSINTIn,actor:str=Depends(auth)):
    sid=str(uuid.uuid4()); t=now(); d=payload.model_dump(); c=db(); c.execute('INSERT INTO osint_sources VALUES(?,?,?,?,?,?,?,?)',(sid,d['subject'],d['source_name'],d['url'],t,actor,d['summary'],d['classification'])); audit(c,actor,'OSINT_SOURCE_CREATE','osint_source',sid,d); c.commit(); c.close(); return {'id':sid,'collected_at':t,'collector':actor,**d}

@app.get('/api/network/graph')
def network_graph(_:str=Depends(auth)):
    c=db(); nodes={}; edges=[]
    rows=[dict(r) for r in c.execute('SELECT * FROM transactions').fetchall()]
    def addnode(kind,label):
        key=kind+':'+str(label).strip().casefold()
        if label and key not in nodes: nodes[key]={'id':key,'label':str(label),'type':kind}
        return key
    for tx in rows:
        s=addnode('actor',tx['sender']); b=addnode('actor',tx['beneficiary']);
        if s in nodes and b in nodes: edges.append({'source':s,'target':b,'type':'transaction','transaction_id':tx['id'],'reference':tx['reference'],'amount':tx['amount'],'currency':tx['currency'],'confidence':'DOCUMENTE_DANS_REGISTRE'})
        for bank,role in ((tx['source_bank'],'banque_source'),(tx['destination_bank'],'banque_destination')):
            if bank:
                bk=addnode('bank',bank); edges.append({'source':s if role=='banque_source' else b,'target':bk,'type':role,'transaction_id':tx['id'],'confidence':'SAISIE_REGISTRE'})
    c.close(); return {'nodes':list(nodes.values()),'edges':edges,'basis':'Relations dérivées des transactions saisies dans le registre local; pas de validation externe.'}

@app.get('/api/siem/events')
def siem_list(severity:str='',limit:int=500,_:str=Depends(auth)):
    c=db(); sql='SELECT * FROM siem_events'; args=[]
    if severity: sql+=' WHERE severity=?'; args.append(severity)
    sql+=' ORDER BY event_time DESC LIMIT ?'; args.append(min(max(limit,1),2000))
    rows=[dict(r) for r in c.execute(sql,args).fetchall()]; c.close(); return rows

@app.post('/api/siem/import')
async def siem_import(file:UploadFile=File(...),actor:str=Depends(auth)):
    raw=await file.read(MAX_UPLOAD+1)
    if len(raw)>MAX_UPLOAD: raise HTTPException(413,'Fichier trop volumineux')
    try:
        decoded=raw.decode('utf-8-sig'); rows=[]
        if (file.filename or '').lower().endswith('.json'):
            data=json.loads(decoded); rows=data if isinstance(data,list) else data.get('events',[])
        elif (file.filename or '').lower().endswith(('.jsonl','.ndjson')):
            rows=[json.loads(line) for line in decoded.splitlines() if line.strip()]
        else:
            dialect=csv.Sniffer().sniff(decoded[:4096],delimiters=',;\t') if decoded.strip() else csv.excel
            rows=list(csv.DictReader(io.StringIO(decoded),dialect=dialect))
    except Exception as exc: raise HTTPException(400,f'Fichier de journaux illisible: {exc}')
    if not isinstance(rows,list): raise HTTPException(400,'Le format doit contenir une liste d’événements')
    c=db(); imported=0
    for r in rows[:5000]:
        if not isinstance(r,dict): continue
        msg=str(r.get('message') or r.get('event') or r.get('description') or json.dumps(r,ensure_ascii=False))
        sev=str(r.get('severity') or r.get('level') or '').upper()
        if sev not in {'INFO','LOW','MEDIUM','HIGH','CRITICAL'}:
            sev='CRITICAL' if any(x in msg.lower() for x in ('critical','fatal','malware','unauthorized')) else 'HIGH' if any(x in msg.lower() for x in ('failed login','denied','error','blocked')) else 'MEDIUM' if any(x in msg.lower() for x in ('warning','suspicious','alert')) else 'INFO'
        eid=str(uuid.uuid4()); et=str(r.get('timestamp') or r.get('time') or r.get('event_time') or now()); source=str(r.get('source') or r.get('host') or r.get('hostname') or 'source_inconnue')
        typ=str(r.get('event_type') or r.get('type') or 'IMPORT')
        c.execute('INSERT INTO siem_events VALUES(?,?,?,?,?,?,?,?)',(eid,et,source,typ,sev,msg,now(),json.dumps(r,ensure_ascii=False)))
        audit(c,actor,'SIEM_IMPORT_EVENT','siem_event',eid,{'source':source,'severity':sev}); imported+=1
    c.commit(); c.close(); return {'imported':imported,'limit':5000,'note':'Analyse de règles simples sur le texte; aucune connexion SIEM distante n’a été effectuée.'}
