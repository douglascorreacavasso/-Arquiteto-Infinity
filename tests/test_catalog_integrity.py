import unittest, json, subprocess, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from unittest.mock import patch
from engine import Providers, ProviderError, local_profile

class CatalogIntegrity(unittest.TestCase):
    def test_cli_only_model_is_eligible_for_test(self):
        p=Providers(); p.local_models=[]
        def response(url,*args,**kwargs):
            if url.endswith('/tags'): raise ProviderError('offline')
            return {'done':True,'message':{'content':'azul, verde, vermelho'},'eval_count':6,'eval_duration':1000000000}
        with patch('engine.local_json',side_effect=response),patch('engine.shutil.which',return_value='ollama'),patch('engine.subprocess.run',return_value=subprocess.CompletedProcess([],0,'NAME ID SIZE MODIFIED\nlocal:7b abc 4 GB today\n','')):
            r=p.discover_local()
            self.assertEqual(r['profiles'][0]['sources'],['cli'])
            result=p.benchmark_local('local:7b')
            self.assertTrue(result['ok']);self.assertEqual(result['tokens_per_second'],6)
    def test_empty_and_unavailable_clear_old_catalog(self):
        p=Providers()
        with patch('engine.shutil.which',return_value='ollama'),patch('engine.subprocess.run',return_value=subprocess.CompletedProcess([],1,'','')):
            with patch('engine.local_json',return_value={'models':[{'name':'x:1'}]}): self.assertEqual(p.discover_local()['state'],'ready')
            with patch('engine.local_json',return_value={'models':[]}): self.assertEqual(p.discover_local()['state'],'empty')
            self.assertEqual(p.catalog[p.endpoint],{})
            with patch('engine.local_json',side_effect=ProviderError('offline')): self.assertEqual(p.discover_local()['state'],'unavailable')
    def test_invalid_metadata_and_metrics(self):
        self.assertEqual(local_profile('x:1',{'details':'invalid'})['name'],'x:1')
        p=Providers();p.local_models=['x:1']
        with patch('engine.local_json',return_value={'done':True,'message':{'content':'ok'},'eval_count':'unknown','eval_duration':'unknown'}):
            self.assertIsNone(p.benchmark_local('x:1')['tokens_per_second'])
        with patch('engine.local_json',return_value={'done':True,'done_reason':'length','message':{'content':'partial'}}):
            self.assertFalse(p.benchmark_local('x:1')['ok'])
    def test_real_loopback_catalog(self):
        names=['model-'+str(i)+':7b' for i in range(45)]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_GET(self):
                if self.path!='/api/tags': self.send_error(404);return
                data=json.dumps({'models':[{'name':n,'details':{'parameter_size':'7B'}} for n in names]}).encode()
                self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            p=Providers();p.configure({'endpoint':'127.0.0.1:'+str(server.server_port),'local_models':[names[0],'absent:1']})
            with patch('engine.shutil.which',return_value='ollama'),patch('engine.subprocess.run',return_value=subprocess.CompletedProcess([],1,'','')):
                r=p.discover_local()
            self.assertEqual(set(r['models']),set(names));self.assertEqual(r['sources']['api'],45)
            self.assertEqual(r['selected_missing'],['absent:1']);self.assertEqual(len(r['profiles']),45)
        finally: server.shutdown();server.server_close();thread.join()
    def test_disagreeing_sources_are_labeled(self):
        p=Providers()
        with patch('engine.local_json',return_value={'models':[{'name':'api:1'},{'name':'both:1'}]}),patch('engine.shutil.which',return_value='ollama'),patch('engine.subprocess.run',return_value=subprocess.CompletedProcess([],0,'NAME ID SIZE MODIFIED\nboth:1 abc 1 GB today\ncli:1 def 1 GB today\n','')):
            r=p.discover_local()
        profiles={x['name']:x['sources'] for x in r['profiles']}
        self.assertEqual(profiles,{'api:1':['api'],'both:1':['api','cli'],'cli:1':['cli']})
        self.assertTrue(any('diferentes' in x for x in r['diagnostics']))
