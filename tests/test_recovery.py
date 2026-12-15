import tempfile, time, unittest, json
from pathlib import Path
from engine import Engine, ProviderError

class Fixture:
    models={'ollama':'fixture','openai':'fixture'}
    def __init__(self): self.calls=[]; self.kind='rate'
    def available(self,p): return True
    def call(self,p,system,prompt):
        self.calls.append(p)
        if p=='openai' and self.kind: raise ProviderError('Falha simulada',self.kind,60)
        if p=='ollama' and 'remoto apenas' in prompt: raise ProviderError('Local indisponível','capability')
        if 'Responda somente JSON' in system: return json.dumps(dict(accepted=True,reason='ok',next='n',summary='s'))
        return 'Contribuição '+str(len(self.calls))

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.fake=Fixture();self.e=Engine(Path(self.tmp.name)/'test.db',self.fake)
    def tearDown(self):
        self.e.close_recovery();self.e.pool.shutdown(wait=True);self.tmp.cleanup()
    def wait(self,predicate):
        until=time.monotonic()+10
        while time.monotonic()<until:
            if predicate(): return
            time.sleep(.02)
        self.fail('Timeout aguardando recuperação')
    def project(self,limit=1,budget=0):
        p=self.e.create('Projeto','remoto apenas',1,True,call_limit=budget)
        self.e.set_recovery_limit(p,limit)
        return p
    def release(self,p):
        with self.e.lock:
            self.e.deferred[p]=time.monotonic()-1
            self.e.cooldowns.clear();self.e.rate_wait.clear()
            self.e._wake_recovery()
    def test_rate_wait_releases_worker_and_resumes(self):
        p=self.project();other=self.e.create('Outro','local',1)
        self.e.start(p);self.wait(lambda:p in self.e.deferred)
        q=self.e.queue_status()
        self.assertEqual(q['running'],[])
        self.assertEqual(q['deferred'][0]['id'],p)
        self.assertGreater(q['deferred'][0]['retry_in'],0)
        self.e.start(other);self.wait(lambda:other not in self.e.active)
        self.assertEqual(self.e.detail(other)['project']['done'],1)
        self.fake.kind='';self.release(p);self.wait(lambda:p not in self.e.active)
        d=self.e.detail(p)
        self.assertEqual(d['project']['done'],1)
        self.assertEqual(d['counts'],{'Falhou':1,'Validado':1})
    def test_available_alternative_does_not_wait(self):
        p=self.e.create('Projeto','local',1,True)
        self.e.set_recovery_limit(p,3)
        self.e.start(p);self.wait(lambda:p not in self.e.active)
        self.assertEqual(self.e.detail(p)['project']['done'],1)
        self.assertEqual(self.e.queue_status()['deferred'],[])
    def test_recovery_limit(self):
        p=self.project()
        self.e.start(p);self.wait(lambda:p in self.e.deferred)
        self.release(p);self.wait(lambda:p not in self.e.active)
        d=self.e.detail(p)
        self.assertEqual(d['project']['status'],'Bloqueado')
        self.assertEqual(d['counts'],{'Falhou':2})
    def test_pause_deferred_prevents_resume(self):
        p=self.project();self.e.start(p);self.wait(lambda:p in self.e.deferred)
        before=len(self.fake.calls)
        self.assertEqual(self.e.pause_many([p])['paused'],[p])
        self.e._wake_recovery()
        self.assertEqual(len(self.fake.calls),before)
        self.assertEqual(self.e.detail(p)['project']['status'],'Pausado')
        self.assertEqual(self.e.queue_status()['deferred'],[])
    def test_auth_quota_and_disabled_do_not_retry(self):
        for kind,limit in [('auth',1),('quota',1),('rate',0)]:
            with self.subTest(kind=kind):
                self.fake.kind=kind;self.e.auth_blocked.clear();self.e.cooldowns.clear();self.e.rate_wait.clear()
                p=self.project(limit);self.e.start(p);self.wait(lambda:p not in self.e.running and (p not in self.e.pending))
                self.assertNotIn(p,self.e.deferred)
                self.assertEqual(self.e.detail(p)['project']['status'],'Bloqueado')
    def test_budget_exhausted_never_requeues(self):
        p=self.project(budget=2);self.e.start(p);self.wait(lambda:p not in self.e.active)
        self.assertNotIn(p,self.e.deferred)
        self.assertEqual(self.e.detail(p)['project']['calls_reserved'],2)
    def test_close_and_restart_safe(self):
        p=self.project();self.e.start(p);self.wait(lambda:p in self.e.deferred)
        self.e.close_recovery()
        other=Engine(self.e.path,Fixture())
        try:
            d=other.detail(p)
            self.assertEqual(d['project']['status'],'Pausado')
            self.assertEqual(d['project']['recovery_limit'],1)
            self.assertEqual(other.queue_status()['deferred'],[])
        finally: other.close_recovery();other.pool.shutdown()

if __name__=='__main__': unittest.main()
