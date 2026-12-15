import unittest, tempfile, json, subprocess
from pathlib import Path
from unittest.mock import patch
from engine import Providers, Engine, ProviderError, github_repo, local_endpoint

class LocalCatalogTests(unittest.TestCase):
    def test_catalog_combines_api_and_cli_without_inventing(self):
        p=Providers()
        with patch('engine.local_json',return_value={'models':[{'name':'gemma3:4b'},{'model':'qwen:7b'}]}),patch('engine.shutil.which',return_value='ollama'),patch('engine.subprocess.run',return_value=subprocess.CompletedProcess([],0,'NAME ID SIZE MODIFIED\nqwen:7b abc 4 GB today\nllama:8b def 5 GB today\n','')) as run:
            result=p.discover_local('http://localhost:11435')
            self.assertEqual(result['models'],['gemma3:4b','llama:8b','qwen:7b'])
            self.assertEqual(result['sources'],{'api':2,'cli':2})
            self.assertEqual(run.call_args.kwargs['env']['OLLAMA_HOST'],'http://localhost:11435')
    def test_api_unavailable_cli_recovers(self):
        p=Providers()
        with patch('engine.local_json',side_effect=ProviderError('offline')),patch('engine.shutil.which',return_value='ollama'),patch('engine.subprocess.run',return_value=subprocess.CompletedProcess([],0,'NAME ID SIZE MODIFIED\nllama:8b def 5 GB today\n','')):
            r=p.discover_local()
            self.assertEqual(r['models'],['llama:8b']);self.assertIn('offline',r['diagnostics'][0])
    def test_selection_executes_real_model_argument(self):
        p=Providers()
        p.configure({'local_models':['a:1','b:2','c:3'],'endpoint':'127.0.0.1:11435'})
        p.catalog[p.endpoint]={n:{'capabilities':['completion']} for n in p.local_models}
        self.assertEqual(p.candidates('ollama','Especialista',0),['b:2','c:3','a:1'])
        with patch('engine.local_json',return_value={'message':{'content':'ok'}}) as req:
            self.assertEqual(p.call_model('ollama','b:2','s','q'),'ok')
            self.assertEqual(req.call_args.args[0],'http://127.0.0.1:11435/api/chat')
            self.assertEqual(req.call_args.args[1]['model'],'b:2')
    def test_project_repo_and_round_robin(self):
        p=Providers();p.configure({'local_models':['a:1','b:2','c:3']})
        p.catalog[p.endpoint]={n:{'capabilities':['completion']} for n in p.local_models}
        def answer(url,data,**kw):
            if data['model']=='b:2': return {'message':{'content':'work'}}
            if data['model']=='c:3': return {'message':{'content':json.dumps({'accepted':True,'reason':'ok','next':'n','summary':'s'})}}
            return {'message':{'content':'plan'}}
        with tempfile.TemporaryDirectory() as d:
            e=Engine(Path(d)/'a.db',p)
            try:
                id=e.create('test','goal',1,repo_url='https://github.com/example/repo')
                with patch('engine.local_json',side_effect=answer): self.assertTrue(e.cycle(id))
                self.assertEqual([m['model'] for m in e.detail(id)['messages']],['a:1','b:2','c:3'])
                self.assertIn('https://github.com/example/repo',e.export(id))
                e.set_repo(id,'');self.assertEqual(e.detail(id)['project']['repo_url'],'')
            finally: e.pool.shutdown()
    def test_endpoint_and_repo_validation(self):
        for u in ['https://example.org','http://192.168.0.1:11434','http://127.0.0.1:11434/a']:
            with self.assertRaises(ValueError): local_endpoint(u)
        for u in ['http://github.com/example/repo','https://github.com/example/repo?token=a','https://evil.test/example/repo']:
            with self.assertRaises(ValueError): github_repo(u)
        self.assertEqual(github_repo(''),'')
