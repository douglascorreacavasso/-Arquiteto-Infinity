import tempfile, unittest, json, os
from pathlib import Path
from unittest.mock import patch
from engine import Engine, Providers
from credential_vault import WindowsVault, VaultError

class UnavailableVault:
    available=False
    def encrypt(self,data): raise VaultError('Unavailable')
    def decrypt(self,data): raise VaultError('Unavailable')

class FixtureVault:
    # Test double, not encryption for production.
    available=True
    def encrypt(self,data): return b'fixture:'+bytes(x^0xA7 for x in data)
    def decrypt(self,data):
        if not data.startswith(b'fixture:'): raise VaultError('Invalid')
        return bytes(x^0xA7 for x in data[8:])

class PreferencesTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'db.sqlite'
        self.engines=[]
    def tearDown(self):
        for e in self.engines: e.pool.shutdown()
        self.tmp.cleanup()
    def engine(self,vault=None):
        with patch.dict('os.environ',{},clear=True):
            e=Engine(self.path,vault=vault if vault is not None else FixtureVault())
        self.engines.append(e); return e
    def test_restart_keeps_models_not_keys(self):
        e=self.engine(UnavailableVault())
        e.configure_providers({'remember_models':True,'endpoint':'127.0.0.1:11435','local_models':['a:1','b:2'],'remote_models':{'openai':['model-a'],'gemini':['model-b'],'claude':['model-c']},'auto_local':True,'keys':{'openai':'test-only-secret'}})
        with e.db() as c:
            raw=c.execute('SELECT data FROM motor_preferences').fetchone()[0]
        self.assertNotIn('test-only-secret',raw)
        self.assertEqual(set(json.loads(raw)),{'endpoint','local_models','remote_models','auto_local'})
        other=self.engine(UnavailableVault())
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

    def test_keys_and_models_are_saved_by_default_and_restored(self):
        e=self.engine()
        keys={p:'dummy-unique-secret-'+p for p in e.providers.keys}
        e.configure_providers({'keys':keys,'local_models':['gemma3:4b'],'remote_models':{'openai':['gpt-test'],'openrouter':['openrouter/free']}})
        other=self.engine()
        self.assertTrue(other.remember_models)
        self.assertEqual(other.providers.keys,keys)
        self.assertEqual(other.providers.local_models,['gemma3:4b'])
        self.assertEqual(other.providers.remote_models['openrouter'],['openrouter/free'])
        self.assertTrue(all(other.provider_status()[p]['credential_saved'] for p in keys))
        for value in keys.values():
            self.assertNotIn(value,json.dumps(other.provider_status()))
            self.assertNotIn(value.encode(),self.path.read_bytes())
        other.configure_providers({'keys':{p:'' for p in keys},'local_models':['llama3.1:8b']})
        self.assertEqual(self.engine().providers.keys,keys)

    def test_replace_one_and_remove_one_without_touching_others(self):
        e=self.engine();e.configure_providers({'keys':{'openai':'first','gemini':'second','groq':'third'}})
        e.configure_providers({'keys':{'openai':'new','gemini':''},'clear_keys':['groq']})
        other=self.engine()
        self.assertEqual(other.providers.keys['openai'],'new')
        self.assertEqual(other.providers.keys['gemini'],'second')
        self.assertEqual(other.providers.keys['groq'],'')
        self.assertFalse(other.provider_status()['groq']['credential_saved'])

    def test_failed_encryption_preserves_existing_settings_and_keys(self):
        e=self.engine();e.configure_providers({'keys':{'openai':'first'},'local_models':['a:1']})
        with patch.object(e.vault,'encrypt',side_effect=VaultError('fixture')):
            with self.assertRaises(ValueError): e.configure_providers({'keys':{'openai':'new'},'local_models':['b:2']})
        self.assertEqual(e.providers.keys['openai'],'first')
        self.assertEqual(self.engine().providers.local_models,['a:1'])
        self.assertEqual(self.engine().providers.keys['openai'],'first')

    def test_unreadable_vault_is_not_overwritten(self):
        e=self.engine();e.configure_providers({'keys':{'openai':'first'}})
        other=self.engine(UnavailableVault())
        self.assertTrue(other.vault_locked)
        with self.assertRaises(ValueError): other.configure_providers({'keys':{'openai':'new'}})
        other.configure_providers({'local_models':['b:2']})
        self.assertEqual(self.engine().providers.keys['openai'],'first')

    def test_environment_keys_not_implicitly_saved(self):
        e=self.engine()
        e.providers.keys['openai']='env-only'
        e.configure_providers({'local_models':['a:1']})
        self.assertFalse(e.provider_status()['openai']['credential_saved'])
        self.assertEqual(self.engine().providers.keys['openai'],'')

    @unittest.skipUnless(os.name=='nt','Windows DPAPI')
    def test_actual_windows_dpapi_restart(self):
        e=self.engine(WindowsVault()); e.configure_providers({'keys':{'openai':'dpapi-test-only','gemini':'dpapi-second'},'local_models':['a:1']})
        other=self.engine(WindowsVault())
        self.assertEqual(other.providers.keys['openai'],'dpapi-test-only')
        self.assertEqual(other.providers.keys['gemini'],'dpapi-second')
        self.assertNotIn(b'dpapi-test-only',self.path.read_bytes())
        self.assertTrue(other.provider_status()['openai']['credential_saved'])
