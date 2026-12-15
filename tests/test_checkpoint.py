import tempfile, unittest, json, zipfile, threading
from pathlib import Path
from engine import Engine, ProviderError
from deliveries import create_delivery
from model_evidence import ModelEvidence

class Fixture:
    models={'ollama':'local-test','openai':'remote-test'}
    def __init__(self): self.calls=[];self.fail_role='Revisor';self.accept=True;self.lock=threading.Lock()
    def available(self,p): return p in self.models
    def call(self,p,system,prompt):
        role=('Revisor' if 'Responda somente JSON' in system else
              'Planejador' if 'Transforme o objetivo' in system else
              'Especialista' if 'Execute a análise intelectual' in system else
              'Analista de testes' if 'Defina verificações' in system else 'Arquiteto técnico')
        with self.lock: self.calls.append((role,p)); n=len(self.calls)
        if role==self.fail_role: raise ProviderError('Limite temporário','rate',60)
        if role=='Revisor': return json.dumps(dict(accepted=self.accept,reason='OK',next='Próximo',summary='Resumo'))
        return role+' contribuição '+str(n)

class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.fake=Fixture();self.e=Engine(self.root/'db.sqlite',self.fake)
    def tearDown(self):
        self.e.close_recovery();self.e.pool.shutdown(wait=True);self.tmp.cleanup()
    def project(self,team='basico',parallel=False):
        p=self.e.create('Projeto','Objetivo',1,True,team=team)
        self.e.set_recovery_limit(p,2)
        if parallel: self.e.set_parallel_experts(p,True)
        return p
    def clear_wait(self):
        self.e.cooldowns.clear();self.e.rate_wait.clear();self.fake.fail_role=''
    def test_review_failure_reuses_completed_work_after_restart(self):
        p=self.project()
        self.assertFalse(self.e.cycle(p))
        first=self.e.detail(p)
        self.assertGreater(first['attempts'][0]['retry_after'],0)
        original={m['role']:m['id'] for m in first['messages']}
        before=len(self.fake.calls)
        self.e.close_recovery();self.e.pool.shutdown(wait=True)
        self.e=Engine(self.root/'db.sqlite',self.fake);self.clear_wait()
        self.assertTrue(self.e.cycle(p))
        self.assertEqual([role for role,_ in self.fake.calls[before:]],['Revisor'])
        d=self.e.detail(p)
        self.assertEqual(d['project']['calls_reserved'],before+1)
        self.assertEqual(d['project']['done'],1)
        copies=[m for m in d['messages'] if m['reused_from']]
        self.assertEqual({m['role']:m['reused_from'] for m in copies},original)
        self.assertIn('Reaproveitada da mensagem',self.e.export(p))
        result=create_delivery(self.e,p,self.root/'out')
        with zipfile.ZipFile(result['path']) as z:
            row=json.loads(z.read('ciclos.jsonl'))
            self.assertEqual(sum(bool(m['reused_from']) for m in row['messages']),2)
            self.assertIsNone(z.testzip())
        with self.e.db() as c:
            c.execute("UPDATE messages SET content='alterado' WHERE id=?",(original['Especialista'],))
        with self.assertRaisesRegex(ValueError,'Origem do checkpoint'): create_delivery(self.e,p,self.root/'out')
    def test_changed_goal_invalidates_checkpoint(self):
        p=self.project();self.assertFalse(self.e.cycle(p))
        self.e.edit_goal(p,'Objetivo novo',0);before=len(self.fake.calls);self.clear_wait()
        self.assertTrue(self.e.cycle(p))
        self.assertEqual([r for r,_ in self.fake.calls[before:]],['Planejador','Especialista','Revisor'])
        self.assertFalse(any(m['reused_from'] for m in self.e.detail(p)['messages']))
    def test_changed_feedback_invalidates_checkpoint(self):
        p=self.project();self.assertFalse(self.e.cycle(p))
        self.e.send_feedback(p,'Novo requisito');before=len(self.fake.calls);self.clear_wait()
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(len(self.fake.calls)-before,3)
    def test_parallel_partial_contribution_is_reused(self):
        p=self.project('software',True);self.fake.fail_role='Analista de testes'
        self.assertFalse(self.e.cycle(p))
        before=self.e.detail(p)
        # A sibling may finish before rate limiting, or be excluded by the same cooldown.
        saved={m['role'] for m in before['messages']}
        self.assertTrue({'Planejador','Especialista'}.issubset(saved))
        start=len(self.fake.calls);self.clear_wait()
        self.assertTrue(self.e.cycle(p))
        self.assertEqual({role for role,_ in self.fake.calls[start:]},{'Planejador','Especialista','Arquiteto técnico','Analista de testes','Revisor'}-saved)
        self.assertEqual(create_delivery(self.e,p,self.root/'out')['accepted_cycles'],1)
    def test_repeated_failure_preserves_original_provenance(self):
        p=self.project();self.assertFalse(self.e.cycle(p))
        initial={m['role']:m['id'] for m in self.e.detail(p)['messages']}
        self.e.cooldowns.clear();self.e.rate_wait.clear()
        self.assertFalse(self.e.cycle(p))
        self.clear_wait();self.assertTrue(self.e.cycle(p))
        d=self.e.detail(p);latest=d['attempts'][0]['id']
        self.assertEqual({m['role']:m['reused_from'] for m in d['messages'] if m['attempt']==latest and m['reused_from']},initial)
    def test_changed_corrective_context_does_not_reuse_checkpoint(self):
        p=self.project();self.fake.fail_role='';self.fake.accept=False
        self.assertFalse(self.e.cycle(p))
        self.fake.accept=True;self.fake.fail_role='Revisor'
        self.assertFalse(self.e.cycle(p))
        before=len(self.fake.calls);self.clear_wait()
        self.assertTrue(self.e.cycle(p))
        self.assertEqual([r for r,_ in self.fake.calls[before:]],['Planejador','Especialista','Revisor'])
    def test_evidence_releases_database_handle(self):
        path=self.root/'evidence.db';cache=ModelEvidence(path)
        cache.put(('ollama','localhost','fixture'),'probe',True)
        path.unlink()
        self.assertFalse(path.exists())

if __name__=='__main__': unittest.main()
