import json, tempfile, threading, time, unittest
from pathlib import Path
from engine import Engine

class Fixture:
    models={'ollama':'local-test','openai':'remote-test','openrouter':'openrouter/free'}
    def __init__(self): self.calls=[]
    def available(self,p): return p in self.models
    def call(self,p,system,prompt):
        self.calls.append(p)
        if 'Responda somente JSON' in system:
            return json.dumps(dict(accepted=True,reason='ok',next='n',summary='s'))
        return 'Contribuição '+str(len(self.calls))

class FusionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.fake=Fixture()
        self.e=Engine(Path(self.tmp.name)/'db.sqlite',self.fake)
        self.held=[]
    def tearDown(self):
        for slot in self.held:
            if slot.locked(): slot.release()
        self.e.close_recovery();self.e.pool.shutdown(wait=True);self.tmp.cleanup()
    def hold(self,p):
        slot=threading.Lock();slot.acquire()
        self.e.provider_slots[p]=slot;self.held.append(slot);return slot
    def wait(self,predicate):
        end=time.monotonic()+10
        while time.monotonic()<end:
            if predicate(): return
            time.sleep(.02)
        self.fail('Timeout')
    def project(self,remote=True):
        p=self.e.create('Projeto','Objetivo',1,remote)
        self.e.set_flexible_routing(p,True)
        return p
    def test_busy_provider_does_not_delay_free_alternative(self):
        p=self.project();self.hold('ollama')
        self.e.start(p);self.wait(lambda:p not in self.e.active)
        self.assertEqual(self.e.detail(p)['project']['done'],1)
        self.assertEqual(len(self.fake.calls),3)
        self.assertNotIn('ollama',self.fake.calls)
        self.assertTrue(self.e.provider_status()['ollama']['busy'])
        self.assertEqual(self.e.detail(p)['project']['calls_reserved'],3)
    def test_free_only_uses_only_free_alternative(self):
        p=self.project();self.e.set_free_only(p,True);self.hold('ollama')
        self.e.start(p);self.wait(lambda:p not in self.e.active)
        self.assertEqual(self.e.detail(p)['project']['done'],1)
        self.assertEqual(self.fake.calls,['openrouter']*3)
    def test_wait_all_busy_no_reservations_then_resume(self):
        p=self.project();self.fake.models={'ollama':'local-test'}
        slot=self.hold('ollama')
        self.e.start(p);self.wait(lambda:self.e.detail(p)['attempts'])
        time.sleep(.15)
        self.assertEqual(self.e.detail(p)['project']['calls_reserved'],0)
        slot.release();self.held.remove(slot)
        self.wait(lambda:p not in self.e.active)
        self.assertEqual(self.e.detail(p)['project']['done'],1)
        self.assertEqual(self.fake.calls,['ollama']*3)
    def test_pause_while_waiting_releases_worker(self):
        p=self.project();self.fake.models={'ollama':'local-test'};self.hold('ollama')
        self.e.start(p);self.wait(lambda:self.e.detail(p)['attempts'])
        self.e.pause(p);self.wait(lambda:p not in self.e.active)
        self.assertEqual(self.e.detail(p)['project']['status'],'Pausado')
        self.assertEqual(self.fake.calls,[])
        self.assertEqual(self.e.detail(p)['project']['calls_reserved'],0)
    def test_wait_deadline_is_bounded(self):
        from unittest.mock import patch
        p=self.project();self.fake.models={'ollama':'local-test'};self.hold('ollama')
        with patch('engine.FUSION_WAIT_SECONDS',.2):
            self.e.start(p);self.wait(lambda:p not in self.e.active)
        d=self.e.detail(p)
        self.assertEqual(d['project']['status'],'Bloqueado')
        self.assertEqual(d['project']['calls_reserved'],0)
        self.assertIn('tempo máximo',d['attempts'][0]['reason'])
    def test_suspended_busy_provider_does_not_wait(self):
        p=self.project();self.fake.models={'ollama':'local-test'};self.hold('ollama')
        self.e.auth_blocked.add('ollama')
        self.e.start(p);self.wait(lambda:p not in self.e.active)
        self.assertEqual(self.e.detail(p)['project']['calls_reserved'],0)
        self.assertIn('credencial suspensa',self.e.detail(p)['attempts'][0]['reason'])
    def test_local_only_does_not_route_external(self):
        p=self.project(False)
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(self.fake.calls,['ollama']*3)
    def test_preference_and_setting_persist(self):
        p=self.project()
        other=Engine(self.e.path,self.fake)
        try:
            self.assertEqual(other.detail(p)['project']['flexible_routing'],1)
            q=other.create('Outro','Objetivo',1)
            self.assertEqual(other.detail(q)['project']['flexible_routing'],0)
            with self.assertRaises(ValueError): other.set_flexible_routing(q,1)
        finally: other.close_recovery();other.pool.shutdown()

if __name__=='__main__': unittest.main()
