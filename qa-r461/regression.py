import os,sys,pathlib,unittest,json,time,hashlib
D=pathlib.Path(__file__).resolve().parent;R=D.parent;T=D/'tmp';T.mkdir(exist_ok=True)
os.environ.update({'TEMP':str(T),'TMP':str(T),'LOCALAPPDATA':str(T),'PYTHONDONTWRITEBYTECODE':'1'})
sys.path[:0]=[str(R),str(R/'tests')]
import engine
class NoVault:
 available=False
engine.WindowsVault=NoVault
def audit(e,args):
 if e in ('socket.connect','socket.getaddrinfo','subprocess.Popen','os.system'):raise RuntimeError('offline test')
sys.addaudithook(audit)
names=['test_engine.Test.test_local_only_and_persistence','test_engine.Test.test_rejected_not_counted','test_engine.Test.test_invalid_not_counted','test_engine.Test.test_duplicate_not_counted','test_engine.Test.test_recovery','test_engine.Test.test_sessions_isolated_and_renewed','test_engine.Test.test_history_excludes_rejected_cycles','test_engine.Test.test_interrupted_call_recovery','test_engine.Test.test_automatic_team_executes_all_specialists']
start=time.perf_counter();suite=unittest.TestLoader().loadTestsFromNames(names);r=unittest.TextTestRunner(verbosity=1).run(suite)
o={'schema':'infinity-native-fake-regression-r1','tests':r.testsRun,'failures':len(r.failures),'errors':len(r.errors),'passed':r.wasSuccessful(),'network_prohibited':True,'vault_fake':True,'elapsed_s':time.perf_counter()-start};f=D/'REGRESSION.json';assert not f.exists();f.write_text(json.dumps(o,sort_keys=True,indent=2),encoding='utf8');print(json.dumps(o),'SHA',hashlib.sha256(f.read_bytes()).hexdigest(),flush=True);sys.exit(0 if r.wasSuccessful() else 1)
