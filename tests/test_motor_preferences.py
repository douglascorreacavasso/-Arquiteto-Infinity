import tempfile, unittest, json
from pathlib import Path
from unittest.mock import patch
from engine import Engine, Providers

class PreferencesTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'db.sqlite'
        self.engines=[]
    def tearDown(self):
        for e in self.engines: e.pool.shutdown()
        self.tmp.cleanup()
    def engine(self):
        with patch.dict('os.environ',{},clear=True):
            e=Engine(self.path)
        self.engines.append(e); return e
    def test_restart_keeps_models_not_keys(self):
        e=self.engine()
        e.configure_providers({'remember_models':True,'endpoint':'127.0.0.1:11435','local_models':['a:1','b:2'],'remote_models':{'openai':['model-a'],'gemini':['model-b'],'claude':['model-c']},'auto_local':True,'keys':{'openai':'test-only-secret'}})
        with e.db() as c:
            raw=c.execute('SELECT data FROM motor_preferences').fetchone()[0]
        self.assertNotIn('test-only-secret',raw)
        self.assertEqual(set(json.loads(raw)),{'endpoint','local_models','remote_models','auto_local'})
        other=self.engine()
        self.assertTrue(other.remember_models)
        self.assertEqual(other.providers.local_models,['a:1','b:2'])
        self.assertEqual(other.providers.endpoint,'http://127.0.0.1:11435')
        self.assertEqual(other.providers.remote_models['claude'],['model-c'])
        self.assertTrue(other.providers.auto_local)
        self.assertFalse(other.provider_status()['openai']['credential_present'])
    def test_disable_persistence_preserves_projects(self):
        e=self.engine(); pid=e.create('Projeto','objetivo',1)
        e.configure_providers({'remember_models':True,'local_models':['a:1']})
        e.configure_providers({'remember_models':False,'local_models':['b:2']})
        other=self.engine()
        self.assertFalse(other.remember_models)
        self.assertEqual(other.providers.local_models,[])
        self.assertEqual(other.detail(pid)['project']['name'],'Projeto')
    def test_invalid_settings_leave_old_values(self):
        e=self.engine();e.configure_providers({'remember_models':True,'local_models':['a:1']})
        with self.assertRaises(ValueError): e.configure_providers({'endpoint':'https://remote.example'})
        self.assertEqual(e.providers.local_models,['a:1'])
        self.assertEqual(self.engine().providers.local_models,['a:1'])
    def test_bad_saved_data_recovers(self):
        e=self.engine()
        with e.db() as c: c.execute("INSERT INTO motor_preferences VALUES(1,?)",('{"keys":{"openai":"bad"}}',))
        other=self.engine()
        self.assertFalse(other.remember_models);self.assertTrue(other.preference_warning)
        self.assertEqual(other.providers.keys['openai'],'')
    def test_active_project_prevents_changes(self):
        e=self.engine();e.active.add(1)
        with self.assertRaises(ValueError): e.configure_providers({'remember_models':True})
        e.active.clear()
