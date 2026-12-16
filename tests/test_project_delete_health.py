import tempfile
import time
import unittest
from pathlib import Path
from engine import Engine, Providers, ProviderError
from test_scheduler import Fixture

class ProjectDeleteHealthTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.e=Engine(Path(self.tmp.name)/'test.sqlite',Fixture())
    def tearDown(self):
        self.e.close_recovery()
        self.e.pool.shutdown(wait=True)
        self.tmp.cleanup()
    def test_delete_old_project_preserves_other_and_never_reuses_id(self):
        keep=self.e.create('Keep','Goal',1)
        pid=self.e.create('Old','Goal',2)
        self.e.send_feedback(pid,'Feedback')
        self.e.edit_goal(pid,'Revised',0)
        self.e.set_model_position(pid,'ollama|fixture',100,100)
        self.assertTrue(self.e.cycle(pid))
        self.assertTrue(self.e.cycle(keep))
        with self.assertRaises(ValueError): self.e.delete_project(pid,'wrong')
        self.assertEqual(self.e.detail(pid)['project']['done'],1)
        self.assertTrue(self.e.delete_project(pid,'Old')['ok'])
        with self.assertRaises(ValueError): self.e.detail(pid)
        with self.e.db() as c:
            for table in ('projects','agents','attempts','messages','provider_calls','agent_sessions','model_layout','goal_revisions','source_snapshots','routing_decisions','user_feedback'):
                col='id' if table=='projects' else 'project'
                self.assertEqual(c.execute('SELECT count(*) FROM '+table+' WHERE '+col+'=?',(pid,)).fetchone()[0],0,table)
            self.assertFalse(c.execute('PRAGMA foreign_key_check').fetchall())
        self.assertEqual(self.e.detail(keep)['project']['done'],1)
        self.assertGreater(self.e.create('New','Goal',1),pid)
    def test_active_and_queued_cannot_be_deleted(self):
        pid=self.e.create('Old','Goal',2)
        self.e.active.add(pid)
        with self.assertRaises(ValueError): self.e.delete_project(pid,'Old')
        self.e.active.discard(pid)
        self.e.pending[pid]=(1,0)
        with self.assertRaises(ValueError): self.e.delete_project(pid,'Old')
        self.e.pending.clear()
        self.assertEqual(self.e.detail(pid)['project']['name'],'Old')
    def test_rank_known_good_ahead_of_failed_heavy(self):
        pid=self.e.create('Old','Goal',2)
        self.assertTrue(self.e.cycle(pid))
        self.e.set_adaptive_routing(pid,True)
        with self.e.db() as c:
            c.execute("UPDATE provider_calls SET model='gemma3:4b' WHERE project=?",(pid,))
        real=Providers()
        real.local_models=['llama3.1:70b','gemma3:4b','qwen2.5vl:7b']
        self.e.providers=real
        with self.e.db() as c:
            p=dict(c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone())
        choices=[('ollama',m) for m in real.local_models]
        self.assertEqual(self.e._prioritize_local_health(p,choices)[0],('ollama','gemma3:4b'))
    def test_uncertain_timeout_blocks_only_that_model(self):
        # v0.29.2: timeout local bloqueia o modelo por 300 s, nao o Ollama inteiro;
        # depois do timeout so modelos leves/medios sao tentados no mesmo papel.
        pid=self.e.create('Old','Goal',2)
        real=Providers()
        real.configure({'local_models':['gemma3:4b','llama3.1:70b']})
        self.e.providers=real
        called=[]
        def fail(provider,model,system,prompt):
            called.append(model)
            raise ProviderError('Tempo de espera Ollama esgotado','uncertain')
        real.call_model=fail
        self.assertFalse(self.e.cycle(pid))
        self.assertEqual(called,['gemma3:4b'])
        status=self.e.provider_status()['ollama']
        self.assertEqual(status['cooldown_seconds'],0)
        self.assertIn('gemma3:4b',status['model_cooldowns'])
        self.assertNotIn('llama3.1:70b',status['model_cooldowns'])
        self.assertEqual(self.e.detail(pid)['project']['done'],0)
