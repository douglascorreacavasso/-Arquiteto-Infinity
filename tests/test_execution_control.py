import tempfile, unittest, threading, json, time
from pathlib import Path
from engine import Engine

class Fake:
    models={'ollama':'local:4b','openai':'remote-test','openrouter':'example/model:free'}
    def __init__(self): self.calls=[];self.entered=threading.Event();self.release=threading.Event();self.block=False
    def available(self,p): return True
    def call(self,p,system,prompt):
        self.calls.append(p)
        if self.block and len(self.calls)==1:
            self.entered.set();self.release.wait(5)
        if 'Responda somente JSON' in system:
            return json.dumps(dict(accepted=True,reason='ok',next='n',summary='s'))
        return 'Contribution '+str(len(self.calls))

class ControlTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.fake=Fake();self.e=Engine(Path(self.tmp.name)/'test.db',self.fake)
    def tearDown(self):
        self.fake.release.set();self.e.closed=True;self.e.pool.shutdown(wait=True);self.tmp.cleanup()
    def wait(self,p):
        for _ in range(200):
            if p not in self.e.active:return
            time.sleep(.025)
        self.fail('worker did not stop')
    def test_preflight_local_and_budget(self):
        p=self.e.create('X','Y',5,call_limit=2)
        r=self.e.preflight(p)
        self.assertEqual(r['minimum_remaining_calls'],15)
        self.assertEqual(r['remaining_calls'],2)
        self.assertEqual([x['provider'] for x in r['eligible']],['ollama'])
        self.assertTrue(r['warnings']);self.assertEqual(self.fake.calls,[])
        self.assertEqual(self.e.detail(p)['project']['calls_reserved'],0)
    def test_preflight_free_and_cooldown(self):
        p=self.e.create('X','Y',1,True)
        self.e.set_free_only(p,True)
        self.e.cooldowns['openrouter']=time.monotonic()+60
        r=self.e.preflight(p)
        self.assertEqual([x['provider'] for x in r['eligible']],['ollama'])
        self.assertEqual({x['provider'] for x in r['excluded']},{'openai','openrouter'})
    def test_pause_stops_new_calls_preserves_audit(self):
        p=self.e.create('X','Y',1)
        self.fake.block=True;self.e.start(p)
        try:
            self.assertTrue(self.fake.entered.wait(4));self.e.pause(p)
        finally:self.fake.release.set()
        self.wait(p);d=self.e.detail(p)
        self.assertEqual(len(self.fake.calls),1)
        self.assertEqual(d['project']['done'],0)
        self.assertEqual(d['project']['status'],'Pausado')
        self.assertEqual(d['counts'],{'Interrompido':1})
        self.assertEqual(d['project']['calls_reserved'],1)
        self.e.start(p);self.wait(p);d=self.e.detail(p)
        self.assertEqual(d['project']['done'],1)
        self.assertEqual(d['project']['calls_reserved'],4)
        self.assertEqual(d['counts'],{'Interrompido':1,'Validado':1})
