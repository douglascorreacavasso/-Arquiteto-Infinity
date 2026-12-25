import os,sys,pathlib,json,time,statistics,math
D=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(D))
os.environ.update({'OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'})
import cognitive_infinity as c
def save(p,v):
 assert not p.exists();p.write_text(json.dumps(v,sort_keys=True,indent=2,ensure_ascii=True),encoding='utf8')
def req(proj,role,goal):return {'source':c.SOURCE,'fixture':c.FIXTURE,'project':proj,'role':role,'goal':goal}
train=[req('fixture-train-basic',r,'rank') for r in c.BASE]+[req('fixture-train-software',r,'rank_and_learning') for r in c.ROLES]
hold=[req('fixture-hold-basic',r,'rank') for r in c.BASE]+[req('fixture-hold-software',r,'rank_and_learning') for r in c.ROLES]
bad=[{**train[0],'source':'wrong'},{**train[0],'fixture':'wrong'},{**train[0],'project':'production'},{**train[0],'role':'unknown'},{**train[0],'goal':'provider_call'},{**train[0],'credential':'none'},None]
assert not {c.digest(x) for x in train}&{c.digest(x) for x in hold}
pre={'schema':'infinity-r461-native-prereg-r1','source':c.SOURCE,'fixture':c.FIXTURE,'train':len(train),'holdout':len(hold),'negatives':len(bad),'scope':'known synthetic provider history and actual native role_board / learning readbacks; fake providers/vault, no env credentials/calls; one separate actual native cycle fake provider fixture; not real model quality or generalization','oracle':'independent arithmetic rank from deterministic synthetic counts and Wilson formula; manual accepted/rejected outcome; no native score helper used by oracle','gates':'exact all observations, native provider calls zero in adapter; typed negatives no native or graph; holdout never graph; warm native fresh; restart audit-only; warm p50/p95 vs cold reported; native baseline; no neural promotion','plan_digest':c.digest([train,hold,bad])};save(D/'PREREG.json',pre);print('prereg',c.sha(D/'PREREG.json'),flush=True)
def audit(e,args):
 if e in ('socket.connect','socket.getaddrinfo','subprocess.Popen','os.system'):raise RuntimeError('offline Infinity QA')
sys.addaudithook(audit)
def stats(x):v=sorted(x);return {'n':len(v),'p50_ms':statistics.median(v),'p95_ms':v[max(0,math.ceil(.95*len(v))-1)]}
# Actual native cycle with fixture provider separate from benchmark histories; no provider network.
cyclepath=D/'cycle-fixture';cyclepath.mkdir();fake=c.FakeProvider();e=c.Engine(cyclepath/'engine.sqlite',fake,c.NoVault())
try:
 pid=e.create('civil-fixture','Plan a software documentation test',1,False,'basico');assert e.cycle(pid);detail=e.detail(pid);assert detail['project']['done']==1 and fake.calls==3;g=e.learning();assert g['events']==3
 cyc={'accepted':True,'fake_provider_calls':fake.calls,'graph_events':g['events'],'real_provider_calls':0}
finally:e.closed=True;e.pool.shutdown(wait=True)
A=None;path=D/'qa-graph.sqlite';native=D/'native-fixtures';assert not path.exists() and not native.exists();cold=[];warm=[];raw=[];held=[]
try:
 A=c.Adapter(path,native)
 for q in train:
  t=time.perf_counter();kinds=['rank'] if q['goal']=='rank' else ['rank','learning'];rs=[A.native.operation(k,q) for k in kinds];raw.append((time.perf_counter()-t)*1000);assert all(r['verified'] for r in rs),(q,rs)
 for q in train:
  t=time.perf_counter();r=A.run(q);cold.append((time.perf_counter()-t)*1000);assert r['ok'] and not r['receipt']['route_hit'],(q,r)
 s1=A.status()
 for q in train:
  before=A.native.calls;t=time.perf_counter();r=A.run(q);warm.append((time.perf_counter()-t)*1000);assert r['ok'] and r['receipt']['route_hit'] and A.native.calls-before==len(r['receipt']['trace'])
 s2=A.status();assert s2['graph']==s1['graph']==len(train)
 for q in hold:
  t=time.perf_counter();r=A.run(q,partition='holdout');held.append((time.perf_counter()-t)*1000);assert r['ok'] and r['receipt']['category']=='holdout' and not r['receipt']['route_hit']
 s3=A.status();assert s3['graph']==s2['graph'] and s3['provider_calls']==0
 before=A.native.calls
 for q in bad:
  r=A.run(q);assert not r['ok'] and r['native_calls']==0
 assert A.native.calls==before and A.status()['graph']==s3['graph']
 unknown=A.f.policy({'typed':[],'local_only':[True]},'qa_task');conflict=A.f.policy({'typed':[True,False],'local_only':[True]},'qa_task');assert not unknown['approved'] and not conflict['approved'] and unknown['facts']['typed']!='falso'
 # exact durable route tamper rejection and restoration.
 q=train[0];k=A.db.execute('SELECT plan_key FROM routes WHERE route=?',(A.routekey(q),)).fetchone()[0];old=A.db.execute('SELECT body FROM plans WHERE key=?',(k,)).fetchone()[0];A.db.execute("UPDATE plans SET body='{}' WHERE key=?",(k,));A.db.commit();before=A.native.calls
 try:A.run(q);raise RuntimeError('tamper accepted')
 except (KeyError,AssertionError):pass
 assert A.native.calls==before;A.db.execute('UPDATE plans SET body=? WHERE key=?',(old,k));A.db.commit();shortlist=A.shortlist('Planejador',1.,3.,3.);assert shortlist
 A.db.execute("INSERT INTO jobs VALUES('simulated-interruption','queued',?)",(k,));A.db.commit();s4=A.status();A.close();A=None
 A=c.Adapter(path,native);s5=A.status();assert s5['native_calls']==0 and s5['provider_calls']==0 and s5['graph']==s4['graph'] and s5['receipts']==s4['receipts'] and s5['plans']==s4['plans'] and s5['interrupted']==1
 r=A.run(train[0]);assert r['ok'] and r['receipt']['route_hit'] and r['receipt']['native_calls']==1 and A.status()['graph']==s5['graph'];assert A.db.execute('PRAGMA integrity_check').fetchone()[0]=='ok';sf=A.status();A.close();A=None
except:
 if A:A.close()
 raise
timing={'raw_natively_verified':stats(raw),'cold_candidate':stats(cold),'warm_candidate':stats(warm),'holdout_candidate':stats(held)};gates={'all_native_oracle_exact':True,'typed_negatives_no_native':True,'holdout_never_graph':True,'fresh_native_repeat':True,'restart_audit_only':True,'no_provider_calls':True,'actual_native_cycle_fixture':True,'warm_p50_less_cold':timing['warm_candidate']['p50_ms']<timing['cold_candidate']['p50_ms'],'warm_p95_less_cold':timing['warm_candidate']['p95_ms']<timing['cold_candidate']['p95_ms'],'no_integrated_neural_claim':True}
out={'schema':'infinity-r461-native-proof-r1','prereg_sha':c.sha(D/'PREREG.json'),'source':c.SOURCE,'fixture':c.FIXTURE,'adapter_sha':c.sha(D/'cognitive_infinity.py'),'native_source_pins':c.PINS,'train_cases':len(train),'holdout_cases':len(hold),'negative_typed':len(bad),'cycle_fixture':cyc,'timing':timing,'gates':gates,'passed':all(gates.values()),'candidate_faster_raw_p50':timing['warm_candidate']['p50_ms']<timing['raw_natively_verified']['p50_ms'],'before_restart':s4,'after_restart':s5,'final':sf,'unknown':unknown,'conflict':conflict,'tamper_rejected':True,'shortlist':shortlist,'neural_conditional':True,'production_active':False,'real_provider_calls':0,'gui_verified':False};save(D/'PROOF.json',out);print(json.dumps(out),'SHA',c.sha(D/'PROOF.json'),flush=True)
