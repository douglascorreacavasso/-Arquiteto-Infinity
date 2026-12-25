"""Infinity R461 candidate: native role-board and learning readbacks on synthetic local histories only."""
import os,sys,pathlib,json,hashlib,sqlite3,time,math,importlib.util,secrets
import numpy as np
D=pathlib.Path(__file__).resolve().parent;R=D.parent;F=D/'factory-sources';sys.path.insert(0,str(R));from engine import Engine
canonical=lambda x:json.dumps(x,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(',',':'))
digest=lambda x:hashlib.sha256(canonical(x).encode()).hexdigest()
sha=lambda p:hashlib.file_digest(pathlib.Path(p).open('rb'),'sha256').hexdigest()
PINS={'engine.py':'6a7d331a9236366d5daead14fd77a1af4e4079a4281c6c22e052e4ac06cb99ea','role_scores.py':'f7ff6cd56a30c5df9dd7bf7cd68c11367493cebf192595d66a821d03c067064e','grafo_aprendizado.py':'982eb07e90a7efd20e717042561a876696b47d9d0d7ac7de67af95fe87ce47b6'}
# Accept checkout newline normalization only if exact Git blob matches pinned source; current local SHA pinned.
for f,h in PINS.items():assert sha(R/f)==h
assert hashlib.sha1(b'blob '+str((D/'PORTABLE-CONTRACT.json').stat().st_size).encode()+b'\0'+(D/'PORTABLE-CONTRACT.json').read_bytes()).hexdigest()=='2719b5ec994a81a503c03db02a23886ee58e9b0f'
SOURCE=digest(PINS);MODELS=['fixture-alpha','fixture-beta','fixture-gamma'];BASE=['Planejador','Especialista','Revisor'];EXTRA=['Arquiteto técnico','Analista de testes'];ROLES=BASE+EXTRA
# Known deterministic synthetic histories: role/model, useful count, failures, accepted, seconds, short count.
HISTORY={
 'Planejador':[(4,0,3,12,0),(2,2,1,8,0),(0,4,0,3,0)],
 'Especialista':[(2,1,1,15,1),(4,0,4,20,0),(1,3,0,4,0)],
 'Revisor':[(2,2,1,9,0),(1,3,0,4,0),(4,0,4,13,0)],
 'Arquiteto técnico':[(3,1,2,18,0),(2,2,1,15,0),(1,2,0,6,1)],
 'Analista de testes':[(1,2,1,12,1),(3,1,2,9,0),(2,2,2,8,0)]}
PROJECTS={'fixture-train-basic':BASE,'fixture-train-software':ROLES,'fixture-hold-basic':BASE,'fixture-hold-software':ROLES}
FIXTURE=digest({'history':HISTORY,'models':MODELS,'projects':PROJECTS})
class NoVault:
 available=False
class FakeProvider:
 models={'ollama':'fixture-alpha'}
 local_models=MODELS.copy()
 def __init__(self):self.calls=0;self.counter=0
 def profile(self,m):return {'weight':'Leve','purpose':'fixture-synthetic'}
 def available(self,p):return p=='ollama'
 def call(self,p,system,prompt):
  assert p=='ollama';self.calls+=1;self.counter+=1
  if 'Responda somente JSON' in system:return json.dumps({'accepted':True,'reason':'fixture simulated','next':'n','summary':'s'})
  return ('Synthetic civil software fixture contribution '+str(self.counter)+' ')*12
def expected_rank(role):
 rows=[]
 for i,m in enumerate(MODELS):
  good,fail,accept,secs,short=HISTORY[role][i];n=good+fail+short;rel=(good+1)/(n+2);acc=(accept+1)/(good+2);speed=1/(1+((secs if good else 120)/45));score=round(100*(.55*rel+.25*acc+.20*speed),1)
  status='excluído' if n>=3 and rel<.34 else 'histórico';rows.append({'model':m,'score':score,'status':status,'calls':n,'good':good,'short':short,'errors':fail,'accepted':accept})
 rows.sort(key=lambda x:(x['status']=='excluído',-x['score']));return rows
def expected_graph(role):
 rows=[]
 for i,m in enumerate(MODELS):
  good,fail,accept,secs,short=HISTORY[role][i];s=good+short;e=fail;n=s+e;z=1.96;p=s/n
  low=max(0.,(p+z*z/(2*n)-z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n))
  rows.append({'acao':'ollama/'+m,'destino':'respondido' if s else 'falhou','nota':round(low,6),'acertos':float(s),'erros':float(e)})
 rows.sort(key=lambda x:(-x['nota'],-x['acertos'],x['acao']));return rows
class Native:
 def __init__(self,folder):
  self.folder=pathlib.Path(folder);self.folder.mkdir(exist_ok=True);path=self.folder/'infinity-fixture.sqlite';was=path.exists();self.provider=FakeProvider();self.engine=Engine(path,self.provider,NoVault());self.calls=0
  if not was:
   self.ids={k:self.engine.create(k,'Synthetic civil software analysis fixture',1,False,'software' if roles==ROLES else 'basico') for k,roles in PROJECTS.items()};self.seed(self.ids['fixture-train-software'])
  else:
   with self.engine.db() as db:self.ids={r['name']:r['id'] for r in db.execute('SELECT name,id FROM projects')}
   assert set(self.ids)==set(PROJECTS)
 def seed(self,pid):
  # Deterministic structured fixture using native schema, not provider claims. Actual Engine._learn persists graph from each fixture call.
  pending=[]
  with self.engine.db() as db:
   cycle=1
   for role,arr in HISTORY.items():
    for model,(good,fail,accepted,secs,short) in zip(MODELS,arr):
     for kind,count in [('accepted',accepted),('good',good-accepted),('failed',fail),('short',short)]:
      for _ in range(count):
       state='Validado' if kind=='accepted' else ('Falhou' if kind=='failed' else 'Rejeitado');responded=kind!='failed';aid=db.execute("INSERT INTO attempts(project,cycle,status,started,finished,reason) VALUES(?,?,?,?,?,?)",(pid,cycle,state,1.,2.,'fixture')).lastrowid;cycle+=1
       mid=None
       if responded:
        content=('x'*400 if kind!='short' else 'x');mid=db.execute("INSERT INTO messages(project,attempt,role,provider,model,content,created,duration) VALUES(?,?,?,?,?,?,?,?)",(pid,aid,role,'ollama',model,content,1.,secs)).lastrowid
       sid=db.execute('SELECT id FROM agent_sessions WHERE project=? AND role=?',(pid,role)).fetchone();sid=sid[0] if sid else db.execute('INSERT INTO agent_sessions(project,role,opened) VALUES(?,?,?)',(pid,role,1.)).lastrowid
       cid=db.execute("INSERT INTO provider_calls(project,attempt,session,role,provider,model,status,started,finished,error,prompt,system,message) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",(pid,aid,sid,role,'ollama',model,'Respondido' if responded else 'Falhou',100.,100.+secs,'' if responded else 'fixture error','','',mid)).lastrowid
       pending.append((role,model,responded,cid))
  for role,model,responded,cid in pending:self.engine._learn(role,'ollama',model,'respondido' if responded else 'falhou',responded,cid)
 def operation(self,kind,q):
  self.calls+=1;role=q['role'];pid=self.ids[q['project']]
  if kind=='rank':
   board=self.engine.role_board(pid);r=next(x for x in board['roles'] if x['role']==role);obs=[{'model':a['model'],'score':a['score'],'status':a['status'],'calls':a['stats']['calls'],'good':a['stats']['good'],'short':a['stats']['short'],'errors':a['stats']['errors'],'accepted':a['stats']['accepted']} for a in r['ranking']]
   exp=expected_rank(role);ok=obs==exp and r['best']['model']==next(a['model'] for a in exp if a['status']!='excluído')
   return {'kind':kind,'native':True,'verified':ok,'summary':{'ranking':obs,'best':r['best']['model'],'role_count':len(board['roles'])}}
  if kind=='learning':
   data=self.engine.learning(role,limit=5);obs=data['roles'][role];exp=expected_graph(role);ok=obs==exp
   return {'kind':kind,'native':True,'verified':ok,'summary':{'suggestions':obs,'events':data['events']}}
  raise ValueError('unknown operation')
 def close(self):self.engine.closed=True;self.engine.pool.shutdown(wait=True)
def load_factory(name,rel,aliases=None):
 previous={k:sys.modules.get(k) for k in (aliases or {})}
 try:
  for k,v in (aliases or {}).items():sys.modules[k]=v
  spec=importlib.util.spec_from_file_location('infinity_factory_'+name,F/rel);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);return m
 finally:
  for k,v in previous.items():
   if v is None:sys.modules.pop(k,None)
   else:sys.modules[k]=v
class Factory:
 def __init__(self,db):
  pins=json.loads((F/'manifest.json').read_text())
  for f in pins:
   p=(F/f['dest']).resolve();b=p.read_bytes();assert p.is_relative_to(F.resolve()) and hashlib.sha256(b).hexdigest()==f['sha256'] and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==f['blob']
  self.revision=digest(pins);self.db=db
  mrc=load_factory('mrc','receita/mrc.py');fab=load_factory('fab','receita/fabrica.py',{'mrc':mrc});self.v31=load_factory('v31','receita/receitas_v31.py',{'fabrica':fab});self.v32=load_factory('v32','receita/receitas_v32.py',{'fabrica':fab,'receitas_v31':self.v31})
  self.formula=load_factory('formula','formula/engine.py');self.rules=load_factory('rules','regras/mre.py');self.meta=load_factory('meta','meta/evolucao.py');self.meta.setup(db);self.compiled=None
 def stage(self,f,fn,res):return {'factory':f,'operation':fn,'result':res,'revision':self.revision}
 def policy(self,facts,action):
  R=self.rules;req=tuple((k,True) for k in sorted(facts));rule=R.Regra('infinity-qa-'+action,(req,),f'permitir:{action}',1,'validado');m=R.MotorRegras();m.autorizar(rule);obs=[R.Observacao(k,v,'local-typed-infinity-adapter') for k,xs in facts.items() for v in xs];dec=m.decidir([rule],obs,action);values={k:R.valor_fato(obs,k).value for k in facts};return {'decision':dec,'facts':values,'approved':dec=='permitido' and all(v=='verdadeiro' for v in values.values()),'ruleSha':rule.assinatura()}
 def form(self,kind,req):
  if kind!='rank':return {'skipped':True,'reason':'Wilson rankings use native operation, no applicable scalar formula'}
  if self.compiled is None:self.compiled=self.formula.compile_expr('base+extra',['base','extra'])
  extra=2 if PROJECTS[req['project']]==ROLES else 0;expected=5 if extra else 3;actual=self.compiled([[3,extra]]);m=self.formula.metrics(actual,np.asarray([expected],dtype=float),atol=0,rtol=0);return {'skipped':False,'expr':'base+extra','expected':expected,'actual':float(actual[0]),'metrics':m,'approved':m['acerto']==1 and m['invalidos']==0}
 def plan(self,req):
  kinds=['rank'] if req['goal']=='rank' else ['rank','learning'];steps=[{'id':k,'kind':k,'deps':[] if i==0 else [kinds[i-1]],'request':req} for i,k in enumerate(kinds)];key=digest([self.revision,SOURCE,FIXTURE,req,steps]);chosen=self.meta.choose_recipe(limited=True);sel=chosen['escolhida'];ok=self.meta.validate(sel['passos']);assert ok[0];stages=[self.stage('metacognition','choose_recipe+validate',{'selected':sel,'valid':list(ok),'scope':chosen['escopo']})];per={}
  for s in steps:
   pol=self.policy({'typed':[True],'source':[req['source']==SOURCE],'fixture':[req['fixture']==FIXTURE],'local_only':[True],'role_allowed':[req['role'] in PROJECTS[req['project']]],'read_only':[True]},'qa_task');assert pol['approved'];form=self.form(s['kind'],req);assert form.get('skipped') or form['approved'];per[s['id']]=[self.stage('rules','MotorRegras.decidir+valor_fato',pol),self.stage('formulas','skip' if form['skipped'] else 'compile_expr+metrics',form)]
  graph=self.v32.grafo_receita({'nos':[s['id'] for s in steps],'arestas':[[a,s['id']] for s in steps for a in s['deps']]});stages.append(self.stage('recipes','grafo_receita',graph));return {'key':key,'revision':self.revision,'stages':stages,'perStep':per,'order':graph['ordem'],'steps':steps}
 def final(self,p,result,trace):
  conf=self.v31.conformidade({'variantes':[p['order']],'observado':trace});ok=result['oracle_verified'] and conf['conforme'] and p['revision']==self.revision;pol=self.policy({'native_verified':[ok],'source_current':[True],'no_external':[True]},'graph_evidence');m=self.meta.validate(p['stages'][0]['result']['selected']['passos']);return {'revision':self.revision,'preflightKey':p['key'],'approved':bool(ok and pol['approved'] and m[0]),'resultDigest':digest(result),'stages':[self.stage('recipes','conformidade',conf),self.stage('rules','MotorRegras.decidir',pol),self.stage('metacognition','validate',list(m))]}
def typed(q):
 return type(q) is dict and set(q)=={'source','fixture','project','role','goal'} and q['source']==SOURCE and q['fixture']==FIXTURE and q['goal'] in ('rank','rank_and_learning') and type(q['project']) is str and q['project'] in PROJECTS and type(q['role']) is str and q['role'] in PROJECTS[q['project']]
class Adapter:
 def __init__(self,path,native_folder):
  self.db=sqlite3.connect(path);assert self.db.execute('PRAGMA journal_mode=WAL').fetchone()[0]=='wal';self.db.execute('PRAGMA synchronous=FULL');assert self.db.execute('PRAGMA synchronous').fetchone()[0]==2
  self.db.executescript("""CREATE TABLE IF NOT EXISTS plans(key TEXT PRIMARY KEY,revision TEXT,body TEXT,body_sha TEXT);CREATE TABLE IF NOT EXISTS routes(route TEXT PRIMARY KEY,plan_key TEXT);CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,state TEXT,plan_key TEXT);CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,category TEXT,body TEXT);CREATE TABLE IF NOT EXISTS graph(key TEXT PRIMARY KEY,role TEXT,x REAL,y REAL,z REAL,weight REAL,proof TEXT);CREATE TABLE IF NOT EXISTS audit(key TEXT PRIMARY KEY,kind TEXT,body TEXT);""");self.f=Factory(self.db);self.db.execute("UPDATE jobs SET state='interrupted' WHERE state='queued'");self.db.commit();self.native=Native(native_folder);self.hits=0;self.misses=0
 def routekey(self,q):return digest([self.f.revision,SOURCE,FIXTURE,q])
 def run(self,q,partition='train',fast=True):
  if not typed(q) or partition not in ('train','holdout'):
   pol=self.f.policy({'typed':[False],'local_only':[True]},'qa_task');assert not pol['approved'];k=digest(['reject',repr(q)]);self.db.execute('INSERT OR IGNORE INTO audit VALUES(?,?,?)',(k,'negative',canonical(pol)));self.db.commit();return {'ok':False,'native_calls':0}
  route=self.routekey(q);row=self.db.execute('SELECT p.body,p.body_sha,p.key FROM routes r JOIN plans p ON r.plan_key=p.key WHERE r.route=? AND p.revision=?',(route,self.f.revision)).fetchone() if fast else None
  if row:p=json.loads(row[0]);assert digest(p)==row[1] and p['key']==row[2] and p['key']==digest([self.f.revision,SOURCE,FIXTURE,q,p['steps']]);self.hits+=1
  else:
   self.misses+=1;p=self.f.plan(q);self.db.execute('INSERT OR IGNORE INTO plans VALUES(?,?,?,?)',(p['key'],p['revision'],canonical(p),digest(p)));self.db.execute('INSERT OR IGNORE INTO routes VALUES(?,?)',(route,p['key']))
  # Durable link + queued marker in same transaction before native.
  jid=secrets.token_hex(16);self.db.execute('INSERT INTO jobs VALUES(?,?,?)',(jid,'queued',p['key']));self.db.commit();before=self.native.calls;results=[];trace=[]
  for k in p['order']:r=self.native.operation(k,q);results.append(r);trace.append(r['kind'])
  result={'oracle_verified':all(r['verified'] for r in results),'native_results':results};fin=self.f.final(p,result,trace);category='holdout' if partition=='holdout' else ('positive' if fin['approved'] else 'negative');rec={'id':jid,'plan_key':p['key'],'final':fin,'category':category,'result':result,'native_calls':self.native.calls-before,'trace':trace,'route_hit':row is not None};self.db.execute('INSERT INTO receipts VALUES(?,?,?)',(jid,category,canonical(rec)));self.db.execute('UPDATE jobs SET state=? WHERE id=?',('verified' if fin['approved'] else 'failed',jid))
  if category=='positive':
   k=digest([p['key'],fin['resultDigest']]);x=float(len(p['steps']));y=float(len(PROJECTS[q['project']]));z=float(len(results[0]['summary']['ranking']))
   added=self.db.execute('INSERT OR IGNORE INTO graph VALUES(?,?,?,?,?,?,?)',(k,q['role'],x,y,z,1.,jid)).rowcount
   if added:
    n=self.db.execute('SELECT count(*) FROM graph WHERE role=? AND x=? AND y=? AND z=?',(q['role'],x,y,z)).fetchone()[0];self.db.execute('UPDATE graph SET weight=? WHERE role=? AND x=? AND y=? AND z=?',(float(n),q['role'],x,y,z));self.f.meta.assertion(self.db,k,'typed_factory_verified',True,time.time(),None,fin['resultDigest'])
  elif category=='negative':
   k=digest([p['key'],fin['resultDigest']]);self.db.execute('INSERT OR IGNORE INTO audit VALUES(?,?,?)',(k,'negative',canonical(fin)));self.f.meta.reflect(self.db,'receita','infinity-r461',{'audit':k})
  self.db.commit();return {'ok':fin['approved'],'receipt':rec}
 def shortlist(self,role,x,y,z):
  return sorted([{'key':k,'score':w/(1+math.sqrt((a-x)**2+(b-y)**2+(c-z)**2))} for k,a,b,c,w in self.db.execute('SELECT key,x,y,z,weight FROM graph WHERE role=?',(role,))],key=lambda r:(-r['score'],r['key']))[:5]
 def status(self):
  return {'plans':self.db.execute('SELECT count(*) FROM plans').fetchone()[0],'receipts':dict(self.db.execute('SELECT category,count(*) FROM receipts GROUP BY category')),'graph':self.db.execute('SELECT count(*) FROM graph').fetchone()[0],'negative':self.db.execute('SELECT count(*) FROM audit').fetchone()[0],'hits':self.hits,'misses':self.misses,'native_calls':self.native.calls,'provider_calls':self.native.provider.calls,'interrupted':self.db.execute("SELECT count(*) FROM jobs WHERE state='interrupted'").fetchone()[0],'neural':'conditional-no-integrated-learning-weights'}
 def close(self):self.native.close();self.db.close()

