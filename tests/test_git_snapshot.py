import hashlib, json, shutil, subprocess, tempfile, unittest, zipfile
from pathlib import Path
from engine import Engine, ProviderError
from git_snapshot import read_snapshot, snapshot_digest
from deliveries import create_delivery

class Fixture:
    models={'ollama':'fixture','openai':'fixture'}
    def __init__(self): self.calls=[]; self.fail_review=False
    def available(self,p): return p in self.models
    def call(self,p,system,prompt):
        self.calls.append((p,system,prompt))
        if 'Responda somente JSON' in system:
            if self.fail_review: raise ProviderError('Limite temporário','rate',60)
            return json.dumps(dict(accepted=True,reason='OK',next='n',summary='s'))
        return 'Contribuição '+str(len(self.calls))

@unittest.skipUnless(shutil.which('git'),'Git instalado necessário')
class GitSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name);self.repo=self.root/'repo';self.repo.mkdir()
        self.git('init','-q');self.git('config','user.email','fixture@example.invalid');self.git('config','user.name','Fixture')
        (self.repo/'main.py').write_text('def total(a,b):\n    return a+b\n',encoding='utf-8')
        (self.repo/'README.md').write_text('Projeto de teste',encoding='utf-8')
        (self.repo/'secret.txt').write_text('private fixture',encoding='utf-8')
        (self.repo/'binary.txt').write_bytes(b'abc\x00def')
        (self.repo/'huge.txt').write_bytes(b'a'*12001)
        self.git('add','.');self.git('commit','-qm','initial')
        self.fake=Fixture(); self.e=Engine(self.root/'db.sqlite',self.fake)
    def tearDown(self):
        self.e.close_recovery(); self.e.pool.shutdown(wait=True); self.tmp.cleanup()
    def git(self,*args):
        return subprocess.check_output(['git','-C',str(self.repo),*args],stderr=subprocess.STDOUT).decode().strip()
    def test_reads_commit_not_working_tree(self):
        (self.repo/'main.py').write_text('UNCOMMITTED',encoding='utf-8')
        before=self.git('status','--porcelain')
        snapshot=read_snapshot(str(self.repo),['main.py','README.md'])
        self.assertEqual(snapshot['commit'],self.git('rev-parse','HEAD'))
        self.assertIn('return a+b',snapshot['files'][0]['text'])
        self.assertNotIn('UNCOMMITTED',snapshot['files'][0]['text'])
        self.assertEqual(hashlib.sha256(snapshot['files'][0]['text'].encode()).hexdigest(),snapshot['files'][0]['sha256'])
        self.assertEqual(self.git('status','--porcelain'),before)
    def test_rejects_unsafe_paths_and_nontext(self):
        for path in ['../main.py','/main.py','.git/config','secret.txt','binary.txt','huge.txt','missing.py','main.py:other']:
            with self.subTest(path=path),self.assertRaises(ValueError):
                read_snapshot(str(self.repo),[path])
    def test_local_cycle_actual_content_and_export(self):
        pid=self.e.create('X','Analise código',1)
        meta=self.e.import_source(pid,str(self.repo),['main.py'])
        self.assertNotIn('text',meta['files'][0])
        self.assertTrue(self.e.cycle(pid))
        self.assertEqual({p for p,_,_ in self.fake.calls},{'ollama'})
        self.assertTrue(all('return a+b' in prompt and meta['commit'] in prompt for _,_,prompt in self.fake.calls))
        self.assertEqual(self.e.detail(pid)['attempts'][0]['source_snapshot_id'],meta['id'])
        self.assertIn(meta['digest'],self.e.export(pid))
        delivery=create_delivery(self.e,pid,self.root/'out')
        with zipfile.ZipFile(delivery['path']) as z:
            row=json.loads(z.read('ciclos.jsonl'));self.assertEqual(row['source_snapshot']['digest'],meta['digest'])
        self.e.clear_source(pid)
        self.assertIsNone(self.e.detail(pid)['source_snapshot'])
        self.assertIn(meta['digest'],self.e.export(pid))
    def test_remote_requires_explicit_consent(self):
        p=self.e.create('X','Y',1,True)
        with self.assertRaises(ValueError): self.e.import_source(p,str(self.repo),['main.py'])
        self.assertEqual(self.fake.calls,[])
        meta=self.e.import_source(p,str(self.repo),['main.py'],True)
        self.assertTrue(meta['remote_share'])
        self.assertTrue(self.e.cycle(p))
        self.assertTrue(any(provider=='openai' and 'return a+b' in prompt for provider,_,prompt in self.fake.calls))
    def test_new_commit_invalidates_checkpoint(self):
        p=self.e.create('X','Y',1)
        self.e.set_recovery_limit(p,1)
        a=self.e.import_source(p,str(self.repo),['main.py'])
        self.fake.fail_review=True;self.assertFalse(self.e.cycle(p))
        (self.repo/'main.py').write_text('value = 42',encoding='utf-8')
        self.git('add','main.py');self.git('commit','-qm','changed')
        b=self.e.import_source(p,str(self.repo),['main.py'])
        self.assertNotEqual(a['digest'],b['digest'])
        self.fake.fail_review=False;self.e.cooldowns.clear();self.e.rate_wait.clear()
        before=len(self.fake.calls);self.assertTrue(self.e.cycle(p))
        self.assertEqual(len(self.fake.calls)-before,3)
        self.assertTrue(all('value = 42' in prompt for _,_,prompt in self.fake.calls[before:]))
    def test_tampered_capture_is_not_used(self):
        p=self.e.create('X','Y',1);m=self.e.import_source(p,str(self.repo),['main.py'])
        with self.e.db() as c: c.execute("UPDATE source_snapshots SET payload='{}' WHERE id=?",(m['id'],))
        self.assertFalse(self.e.cycle(p));self.assertEqual(self.fake.calls,[])
        self.assertIn('inválida',self.e.detail(p)['source_snapshot']['error'])
        self.assertIn('Integridade',self.e.detail(p)['attempts'][0]['reason'])
        self.e.clear_source(p);self.assertIsNone(self.e.detail(p)['source_snapshot'])

if __name__=='__main__': unittest.main()
