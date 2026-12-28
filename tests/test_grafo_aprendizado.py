import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from engine import Engine, Providers, ProviderError


class LearningGraphTests(unittest.TestCase):
    def test_calls_teach_survive_restart_suggest_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'data.db'
            def open_engine():
                p=Providers();p.configure({'local_models':['gemma3:4b','llama3.1:8b']})
                return Engine(db,p)
            e=open_engine()
            try:
                pid=e.create('Projeto','Objetivo secreto',1)
                def reply(endpoint,payload,timeout=120):
                    if payload['model']=='gemma3:4b': raise ProviderError('Modelo incompatível com texto','capability')
                    system=payload['messages'][0]['content']
                    text=json.dumps({'accepted':True,'reason':'ok','next':'n','summary':'s'}) if 'Responda somente JSON' in system else 'Contribuição'
                    return {'message':{'content':text},'done':True}
                with patch('engine.guarded_local_chat',side_effect=reply): self.assertTrue(e.cycle(pid))
            finally: e.pool.shutdown()
            e=open_engine()
            try:
                data=e.learning()
                self.assertEqual(data['events'],4)
                self.assertEqual(set(data['roles']),{'Planejador','Especialista','Revisor'})
                self.assertEqual(data['roles']['Revisor'][0]['acao'],'ollama/llama3.1:8b')
                failed=[x for r in data['roles'].values() for x in r if x['acao']=='ollama/gemma3:4b']
                self.assertEqual([(x['acertos'],x['erros']) for x in failed],[(0,1)])
                events=e.learning_export()
                self.assertEqual({'project','task','schema_id','x','y','event_id','source'}-set(events[0]),set())
                self.assertNotIn('secreto',json.dumps(events))
            finally: e.pool.shutdown()

    def test_broken_graph_does_not_stop_the_engine(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'data.db';e=Engine(db,Providers())
            try:
                db.with_name('grafo-aprendizado.sqlite').write_bytes(b'lixo'*400)
                e._learn('Revisor','ollama','m','respondeu',True,1)
            finally: e.pool.shutdown()


    def test_corrupt_graph_constructor_releases_handle(self):
        import sqlite3
        from grafo_aprendizado import GrafoAprendizado
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'corrupt.sqlite'; raw=b'corrupt-fixture'*200; p.write_bytes(raw)
            with self.assertRaises(sqlite3.DatabaseError): GrafoAprendizado(p,'fixture')
            self.assertEqual(p.read_bytes(),raw)
            p.rename(Path(tmp)/'preserved.sqlite')

if __name__=='__main__': unittest.main()
