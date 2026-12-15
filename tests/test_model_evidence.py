import io, json, tempfile, time, unittest, urllib.error
from pathlib import Path
from unittest.mock import patch
from engine import Engine, Providers, ProviderError, http_error, openai_text, gemini_text, ollama_text
from model_evidence import ModelEvidence, POSITIVE_TTL

class EvidenceTests(unittest.TestCase):
    def test_database_released_after_initialization_and_write(self):
        import sqlite3
        connections=[]
        connect=sqlite3.connect
        def tracked(*args,**kwargs):
            con=connect(*args,**kwargs); connections.append(con); return con
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'evidence.sqlite'
            with patch('model_evidence.sqlite3.connect',side_effect=tracked):
                cache=ModelEvidence(db)
                cache.put(('ollama','localhost','fixture'),'probe',True)
            self.assertEqual(len(connections),2)
            for con in connections:
                with self.assertRaises(sqlite3.ProgrammingError): con.execute('SELECT 1')
            db.rename(Path(tmp)/'renamed.sqlite')

    def test_metadata_survives_restart_and_credentials_are_scoped(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'data.db'
            def open_engine(key):
                p=Providers();p.configure({'keys':{'groq':key},'remote_models':{'groq':['custom-text','custom-image']}})
                return Engine(db,p)
            e=open_engine('fixture-secret')
            try:
                rows=[{'id':'custom-text','architecture':{'input_modalities':['text'],'output_modalities':['text']}},
                      {'id':'custom-image','architecture':{'input_modalities':['text'],'output_modalities':['image']}}]
                with patch('engine.request_json',return_value={'data':rows}): e.providers.discover_remote('groq')
            finally: e.pool.shutdown()
            e=open_engine('fixture-secret')
            try:
                self.assertEqual(e.providers.candidates('groq','Revisor',0),['custom-text'])
                self.assertFalse(e.providers.model_capability('groq','custom-image')['text_eligible'])
                self.assertNotIn(b'fixture-secret',db.read_bytes())
            finally: e.pool.shutdown()
            e=open_engine('different-secret')
            try: self.assertEqual(e.providers.candidates('groq','Revisor',0),[])
            finally: e.pool.shutdown()

    def test_expired_positive_does_not_erase_negative(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'evidence.sqlite';cache=ModelEvidence(db)
            yes=('ollama','localhost','custom-text');no=('ollama','localhost','custom-media')
            with patch('model_evidence.time.time',return_value=time.time()-POSITIVE_TTL-1):
                cache.put(yes,'probe',True);cache.put(no,'rejection',False)
            other=ModelEvidence(db)
            self.assertIsNone(other.get(yes))
            self.assertEqual(other.get(no)[:2],('rejection',False))

    def test_explicit_rejection_persists_and_fallback_continues(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'data.db'
            def open_engine():
                p=Providers();p.configure({'local_models':['gemma3:4b','llama3.1:8b']})
                return Engine(db,p)
            e=open_engine();calls=[]
            try:
                pid=e.create('Projeto','Objetivo',1)
                def reply(endpoint,payload,timeout=120):
                    name=payload['model'];calls.append(name)
                    if name=='gemma3:4b': raise ProviderError('Modelo incompatível com texto','capability')
                    system=payload['messages'][0]['content']
                    text=json.dumps({'accepted':True,'reason':'ok','next':'n','summary':'s'}) if 'Responda somente JSON' in system else 'Contribuição'
                    return {'message':{'content':text},'done':True}
                with patch('engine.guarded_local_chat',side_effect=reply): self.assertTrue(e.cycle(pid))
                self.assertEqual(calls.count('gemma3:4b'),1)
                self.assertEqual(calls.count('llama3.1:8b'),3)
                self.assertEqual(e.detail(pid)['project']['calls_reserved'],4)
            finally: e.pool.shutdown()
            e=open_engine()
            try:
                self.assertEqual(e.providers.candidates('ollama','Planejador',0),['llama3.1:8b'])
                c=e.providers.model_capability('ollama','gemma3:4b')
                self.assertFalse(c['text_eligible']);self.assertTrue(c['can_test'])
                e.providers.remember_catalog('ollama','gemma3:4b',{'capabilities':['completion']})
                self.assertFalse(e.providers.model_capability('ollama','gemma3:4b')['text_eligible'])
                with patch('engine.local_json',return_value={'done':True,'message':{'content':'azul, verde, vermelho'}}):
                    self.assertTrue(e.providers.benchmark_local('gemma3:4b')['ok'])
                self.assertTrue(e.providers.model_capability('ollama','gemma3:4b')['text_eligible'])
            finally: e.pool.shutdown()

    def test_structured_media_is_never_accepted_as_text(self):
        examples=[(openai_text,{'status':'completed','output':[{'type':'image_generation_call','result':'fixture'}]}),
                  (gemini_text,{'candidates':[{'finishReason':'STOP','content':{'parts':[{'inlineData':{'mimeType':'image/png','data':'fixture'}}]}}]}),
                  (ollama_text,{'message':{'content':'','images':['fixture']},'done':True})]
        for parser,payload in examples:
            with self.subTest(parser=parser.__name__):
                with self.assertRaises(ProviderError) as caught: parser(payload)
                self.assertEqual(caught.exception.kind,'capability')
        self.assertEqual(gemini_text({'candidates':[{'content':{'parts':[{'text':'interpretação'},{'inlineData':{'mimeType':'image/png'}}]}}]}).strip(),'interpretação')

    def test_only_explicit_http_capability_errors_are_permanent(self):
        for status,body,kind in [(400,{'error':'model does not support chat'},'capability'),
                                 (400,{'error':{'message':'invalid parameter'}},'request'),
                                 (429,{'error':{'message':'rate limit'}},'rate'),
                                 (401,{'error':'invalid key'},'auth')]:
            err=urllib.error.HTTPError('https://example.invalid',status,'fixture',{},io.BytesIO(json.dumps(body).encode()))
            self.assertEqual(http_error(err).kind,kind)

    def test_failed_remote_probe_does_not_validate_incomplete_response(self):
        p=Providers();p.configure({'keys':{'openai':'fixture'},'remote_models':{'openai':['unknown-alias']}})
        data={'status':'incomplete','incomplete_details':{'reason':'max_output_tokens'},'output':[{'content':[{'type':'output_text','text':'partial'}]}]}
        with patch('engine.request_json',return_value=data):
            self.assertFalse(p.test_remote('openai','unknown-alias')['ok'])
        self.assertEqual(p.candidates('openai','Revisor',0),[])
        with patch('engine.request_json',return_value={'status':'completed','output':[{'content':[{'type':'output_text','text':'OK'}]}]}):
            self.assertTrue(p.test_remote('openai','unknown-alias')['ok'])
        self.assertEqual(p.candidates('openai','Revisor',0),['unknown-alias'])

    def test_waiting_project_rechecks_rejection_before_reservation(self):
        import threading
        with tempfile.TemporaryDirectory() as tmp:
            p=Providers();p.configure({'local_models':['gemma3:4b','llama3.1:8b']})
            e=Engine(Path(tmp)/'data.db',p)
            pid=e.create('Projeto','Objetivo',1)
            slot=threading.Lock();slot.acquire();e.provider_slots['ollama']=slot
            ready=threading.Event();checks=[0];seen=[];out=[]
            original=p.model_capability
            def inspect(provider,model,*args,**kwargs):
                result=original(provider,model,*args,**kwargs)
                if model=='gemma3:4b':
                    checks[0]+=1
                    if checks[0]>=2: ready.set()
                return result
            def reply(endpoint,payload,timeout=120):
                seen.append(payload['model'])
                system=payload['messages'][0]['content']
                answer=json.dumps({'accepted':True,'reason':'ok','next':'n','summary':'s'}) if 'Responda somente JSON' in system else 'Contribuição'
                return {'message':{'content':answer},'done':True}
            try:
                with patch.object(p,'model_capability',side_effect=inspect),patch('engine.guarded_local_chat',side_effect=reply):
                    worker=threading.Thread(target=lambda:out.append(e.cycle(pid)))
                    worker.start()
                    try:
                        self.assertTrue(ready.wait(5))
                        p.evidence.put(p.evidence_identity('ollama','gemma3:4b'),'rejection',False)
                    finally:
                        slot.release();worker.join(10)
                    self.assertFalse(worker.is_alive())
                    self.assertEqual(out,[True])
                    self.assertEqual(seen,['llama3.1:8b']*3)
                    self.assertEqual(e.detail(pid)['project']['calls_reserved'],3)
            finally: e.pool.shutdown()

if __name__=='__main__': unittest.main()
