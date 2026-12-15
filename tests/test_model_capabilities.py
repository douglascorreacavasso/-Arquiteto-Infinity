import unittest, tempfile, json
from pathlib import Path
from unittest.mock import patch
from engine import Engine, Providers, ProviderError
from model_capabilities import capability

class CapabilityTests(unittest.TestCase):
    def test_specialized_models_never_qualify(self):
        for name in ['gpt-image-1','dall-e-3','gemini-2.5-flash-image','imagen-4.0-generate-001','black-forest-labs/flux.1-schnell:free','stable-diffusion-xl','qwen-image-edit','nomic-embed-text:latest','text-embedding-3-small','whisper-large-v3','gpt-4o-mini-tts','veo-3','sora-2','llama-guard-3']:
            with self.subTest(name=name): self.assertIs(capability(name)['text_eligible'],False)
    def test_vision_is_not_image_generation(self):
        for name in ['qwen2.5vl:7b','gemma3:4b','llava:7b','gpt-4o','gemini-2.5-flash','llama3.1:8b']:
            with self.subTest(name=name): self.assertIs(capability(name)['text_eligible'],True)
        self.assertIs(capability('unknown',{'capabilities':['completion','vision']})['text_eligible'],True)
        self.assertIs(capability('llama-custom',{'capabilities':['embedding']})['text_eligible'],False)
        self.assertIs(capability('gemini-alias',{'architecture':{'input_modalities':['text'],'output_modalities':['image']}})['text_eligible'],False)
        self.assertIsNone(capability('unknown-alias')['text_eligible'])
    def test_select_all_mixed_catalog_and_no_incompatible_reservations(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Providers()
            p.configure({'local_models':['flux:latest','gemma3:4b','nomic-embed-text:latest','unknown-alias'],
                         'remote_models':{'openai':['gpt-image-1','gpt-test'],'gemini':['gemini-2.5-flash-image']},
                         'keys':{'openai':'fixture','gemini':'fixture'}})
            e=Engine(Path(tmp)/'db',p)
            try:
                pid=e.create('Projeto','Objetivo',1,True)
                e.set_agent(pid,'Especialista','Texto','openai|gpt-image-1')
                e.set_agent(pid,'Planejador','Texto','ollama|flux:latest')
                before=e.preflight(pid)
                self.assertEqual({m['model'] for m in before['eligible']},{'gemma3:4b','gpt-test'})
                self.assertTrue({'flux:latest','unknown-alias','gpt-image-1','gemini-2.5-flash-image'}.issubset({m.get('model') for m in before['excluded']}))
                calls=[]
                def reply(payload):
                    calls.append(payload['model'])
                    system=payload['messages'][0]['content'] if 'messages' in payload else payload.get('instructions','')
                    return json.dumps({'accepted':True,'reason':'OK','next':'Próximo','summary':'Resumo'}) if 'Responda somente JSON' in system else 'Contribuição textual'
                def local(endpoint,payload,timeout=120): return {'message':{'content':reply(payload)},'done':True}
                def remote(url,payload,headers): return {'status':'completed','output':[{'content':[{'type':'output_text','text':reply(payload)}]}]}
                with patch('engine.guarded_local_chat',side_effect=local),patch('engine.request_json',side_effect=remote):
                    self.assertTrue(e.cycle(pid))
                self.assertEqual(len(calls),3)
                self.assertTrue(set(calls)<={'gemma3:4b','gpt-test'})
                self.assertEqual(e.detail(pid)['project']['calls_reserved'],3)
            finally: e.pool.shutdown()
    def test_known_media_rejected_before_network_even_manual(self):
        p=Providers();p.configure({'local_models':['flux:latest'],'remote_models':{'openai':['gpt-image-1']},'keys':{'openai':'fixture'}})
        with patch('engine.local_json') as local,patch('engine.request_json') as remote:
            with self.assertRaises(ValueError): p.benchmark_local('flux:latest')
            with self.assertRaises(ValueError): p.test_remote('openai','gpt-image-1')
            with self.assertRaises(ProviderError): p.call_model('ollama','flux:latest','s','p')
            with self.assertRaises(ProviderError): p.call_model('openai','gpt-image-1','s','p')
            local.assert_not_called();remote.assert_not_called()
    def test_gateway_metadata_and_unknown_alias(self):
        p=Providers();p.configure({'keys':{'groq':'fixture'},'remote_models':{'groq':['custom-a','custom-b','custom-c']}})
        rows=[{'id':'custom-a','architecture':{'input_modalities':['text'],'output_modalities':['text']}},
              {'id':'custom-b','architecture':{'input_modalities':['text'],'output_modalities':['image']}},
              {'id':'custom-c'}]
        with patch('engine.request_json',return_value={'data':rows}):
            d=p.discover_remote('groq')
        self.assertEqual(d['models'],['custom-a'])
        self.assertEqual(p.candidates('groq','Revisor',0),['custom-a'])
        self.assertEqual(len(d['excluded']),2)
        with patch('engine.request_json',return_value={'choices':[{'finish_reason':'stop','message':{'content':'OK'}}]}):
            self.assertTrue(p.test_remote('groq','custom-c')['ok'])
        self.assertEqual(set(p.candidates('groq','Revisor',0)),{'custom-a','custom-c'})
        p.configure({'keys':{'groq':'other'}})
        self.assertEqual(p.candidates('groq','Revisor',0),[])
    def test_only_incompatible_no_generation_or_budget_reservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Providers();p.configure({'local_models':['sdxl:latest','unknown-alias']})
            e=Engine(Path(tmp)/'db',p)
            try:
                pid=e.create('Projeto','Objetivo',1)
                with patch('engine.guarded_local_chat') as gen:
                    self.assertEqual(e.start_many([pid])['started'],[])
                    with self.assertRaises(ValueError): e.start(pid)
                    self.assertFalse(e.cycle(pid));gen.assert_not_called()
                self.assertEqual(e.detail(pid)['project']['calls_reserved'],0)
                self.assertEqual(e.detail(pid)['project']['done'],0)
            finally: e.pool.shutdown()
if __name__=='__main__': unittest.main()
