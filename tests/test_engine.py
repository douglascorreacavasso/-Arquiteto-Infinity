import tempfile, unittest, time, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import Engine, ProviderError
class Fake:
    models={'ollama':'fixture','openai':'fixture','gemini':'fixture'}
    def __init__(self): self.calls=[]; self.fail=set(); self.verdict=True; self.n=0; self.invalid=False; self.repeat=False
    def available(self,p): return True
    def call(self,p,system,prompt):
        self.calls.append(p)
        if p in self.fail: raise ProviderError('HTTP 429')
        if 'Responda somente JSON' in system:
            return 'invalid' if self.invalid else json.dumps(dict(accepted=self.verdict,reason='Parecer de teste',next='Próximo',summary='Resumo'))
        if 'Execute a análise' in system:
            self.n+=1; return 'Trabalho '+str(0 if self.repeat else self.n)
        return 'Plano de teste'
class Test(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.fake=Fake(); self.e=Engine(Path(self.tmp.name)/'test.db',self.fake)
    def tearDown(self): self.e.closed=True; self.e.pool.shutdown(wait=True); self.tmp.cleanup()
    def make(self,remote=False,target=2): return self.e.create('Projeto','Investigar arquitetura',target,remote)
    def test_local_only_and_persistence(self):
        p=self.make(); self.assertTrue(self.e.cycle(p)); self.assertTrue(self.e.cycle(p)); self.assertFalse(self.e.cycle(p)); self.assertEqual(self.e.detail(p)['project']['done'],2); self.assertEqual(self.fake.calls,['ollama']*6); self.assertIn('Trabalho 2',self.e.export(p))
    def test_remote_fallback(self):
        p=self.make(True); self.fake.fail={'openai'}; self.assertTrue(self.e.cycle(p)); d=self.e.detail(p); self.assertEqual([m['provider'] for m in d['messages']],['ollama','gemini','ollama']); self.assertIn('openai',self.fake.calls)
    def test_rejected_not_counted(self):
        p=self.make(); self.fake.verdict=False; self.assertFalse(self.e.cycle(p)); self.assertEqual(self.e.detail(p)['project']['done'],0)
    def test_invalid_not_counted(self):
        p=self.make(); self.fake.invalid=True; self.assertFalse(self.e.cycle(p)); self.assertEqual(self.e.detail(p)['counts'],{'Falhou':1})
    def test_duplicate_not_counted(self):
        p=self.make(); self.fake.repeat=True; self.assertTrue(self.e.cycle(p)); self.assertFalse(self.e.cycle(p)); self.assertEqual(self.e.detail(p)['project']['done'],1)
    def test_worker_finishes(self):
        p=self.make(target=1); self.e.start(p)
        for _ in range(100):
            if p not in self.e.active: break
            time.sleep(.02)
        self.assertEqual(self.e.detail(p)['project']['status'],'Concluído (texto)')
    def test_recovery(self):
        p=self.make(); self.e.cycle(p)
        with self.e.db() as c: c.execute("INSERT INTO attempts(project,cycle,status,started) VALUES(?,2,'Executando',?)",(p,time.time())); c.execute("UPDATE projects SET status='Executando' WHERE id=?",(p,))
        other=Engine(self.e.path,self.fake)
        try:
            d=other.detail(p); self.assertEqual(d['project']['done'],1); self.assertEqual(d['project']['status'],'Pausado'); self.assertEqual(d['counts']['Interrompido'],1)
        finally: other.pool.shutdown()
if __name__=='__main__': unittest.main()
