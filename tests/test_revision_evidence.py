import unittest, tempfile, json, zipfile
from pathlib import Path
from engine import Engine, ProviderError
from deliveries import create_delivery

class Fixture:
    models={'ollama':'local-fixture','openai':'remote-fixture'}
    def __init__(self): self.calls=0;self.fail_remote=False;self.accept=True
    def available(self,p): return True
    def call(self,p,system,prompt):
        self.calls+=1
        if p=='openai' and self.fail_remote: raise ProviderError('HTTP 429')
        if 'Responda somente JSON' in system:
            return json.dumps(dict(accepted=self.accept,reason='Parecer',next='Próximo',summary='Resumo',user_report='Entrega de teste'))
        return 'Contribuição '+str(self.calls)

class RevisionEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name);self.fake=Fixture();self.e=Engine(self.root/'data.db',self.fake)
    def tearDown(self):
        self.e.closed=True;self.e.pool.shutdown(wait=True);self.tmp.cleanup()
    def test_edit_labels_previous_result(self):
        p=self.e.create('X','Original',1)
        self.assertTrue(self.e.cycle(p))
        self.assertTrue(self.e.final_report(p)['final'])
        self.e.edit_goal(p,'Novo objetivo',0)
        r=self.e.final_report(p)
        self.assertFalse(r['final']);self.assertFalse(r['result_current'])
        self.assertEqual(r['goal_revision'],1);self.assertEqual(r['last_accepted_revision'],0)
        self.assertEqual(r['accepted_current_revision'],0);self.assertEqual(r['accepted_previous_revisions'],1)
        self.assertEqual(r['revision_calls'],{})
        self.assertTrue(self.e.cycle(p))
        r=self.e.final_report(p)
        self.assertTrue(r['result_current']);self.assertTrue(r['final'])
        self.assertEqual(r['accepted_current_revision'],1);self.assertEqual(r['accepted_previous_revisions'],1)
        self.assertEqual(r['revision_calls'],{'Respondido':3})
    def test_no_calls_for_evidence_and_export(self):
        p=self.e.create('X','Original',1,True)
        self.fake.fail_remote=True;self.assertTrue(self.e.cycle(p))
        n=self.fake.calls;r=self.e.final_report(p)
        self.assertEqual(r['revision_calls'],{'Falhou':1,'Respondido':3})
        self.assertEqual(len(r['last_accepted_calls']),4)
        self.assertEqual(len(r['last_accepted_digest']),64)
        self.e.export(p);create_delivery(self.e,p,self.root/'out')
        self.assertEqual(n,self.fake.calls)
    def test_delivery_revision_marker(self):
        p=self.e.create('X','Original',1);self.assertTrue(self.e.cycle(p))
        self.e.edit_goal(p,'Novo objetivo',0)
        result=create_delivery(self.e,p,self.root/'out')
        with zipfile.ZipFile(result['path']) as z:
            m=json.loads(z.read('manifesto.json'))
            self.assertEqual(m['goal_revision'],1)
            self.assertEqual(m['accepted_current_revision'],0)
            self.assertEqual(m['accepted_previous_revisions'],1)
            self.assertFalse(m['review_complete'])
            self.assertIn('nenhum resultado aceito para o objetivo atual',z.read('entrega.html').decode())
        self.assertIn('Nenhum resultado aceito para o objetivo atual',self.e.export(p))
    def test_failed_revision_isolated(self):
        p=self.e.create('X','Original',1);self.assertTrue(self.e.cycle(p))
        self.e.edit_goal(p,'Novo objetivo',0);self.fake.accept=False
        self.assertFalse(self.e.cycle(p))
        r=self.e.final_report(p)
        self.assertEqual(r['revision_attempts'],{'Rejeitado':1})
        self.assertEqual(r['accepted_current_revision'],0)
        self.assertEqual(r['last_accepted_revision'],0)
        self.assertFalse(r['final'])
