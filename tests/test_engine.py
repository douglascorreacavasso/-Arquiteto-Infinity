import tempfile, unittest, time, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import Engine, ProviderError
class Fake:
    models={'ollama':'fixture','openai':'fixture','gemini':'fixture'}
    def __init__(self): self.calls=[]; self.fail=set(); self.verdict=True; self.n=0; self.invalid=False; self.repeat=False; self.prompts=[]
    def available(self,p): return True
    def call(self,p,system,prompt):
        self.calls.append(p); self.prompts.append((system,prompt))
        if p in self.fail: raise ProviderError('HTTP 429')
        if 'Responda somente JSON' in system:
            return 'invalid' if self.invalid else json.dumps(dict(accepted=self.verdict,reason='Parecer de teste',next='Próximo',summary='Resumo'))
        if 'Execute a análise' in system:
            self.n+=1; return 'Trabalho '+str(0 if self.repeat else self.n)
        return 'Plano de teste'
class Test(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.fake=Fake(); self.e=Engine(Path(self.tmp.name)/'test.db',self.fake)
    def tearDown(self): self.e.closed=True; self.e.pool.shutdown(wait=True); self.tmp.cleanup()
    def make(self,remote=False,target=2): return self.e.create('Projeto','Investigar arquitetura',target,remote)
    def test_local_only_and_persistence(self):
        p=self.make(); self.assertTrue(self.e.cycle(p)); self.assertTrue(self.e.cycle(p)); self.assertFalse(self.e.cycle(p)); self.assertEqual(self.e.detail(p)['project']['done'],2); self.assertEqual(self.fake.calls,['ollama']*6); self.assertIn('Trabalho 2',self.e.export(p))
    def test_remote_fallback(self):
        p=self.make(True); self.fake.fail={'openai'}; self.assertTrue(self.e.cycle(p)); d=self.e.detail(p); self.assertEqual([m['provider'] for m in d['messages']],['ollama','gemini','ollama']); self.assertIn('openai',self.fake.calls)
    def test_rejected_not_counted(self):
        p=self.make(); self.fake.verdict=False; self.assertFalse(self.e.cycle(p)); self.assertEqual(self.e.detail(p)['project']['done'],0)
    def test_invalid_not_counted(self):
        p=self.make(); self.fake.invalid=True; self.assertFalse(self.e.cycle(p)); self.assertEqual(self.e.detail(p)['counts'],{'Falhou':1})
    def test_duplicate_not_counted(self):
        p=self.make(); self.fake.repeat=True; self.assertTrue(self.e.cycle(p)); self.assertFalse(self.e.cycle(p)); self.assertEqual(self.e.detail(p)['project']['done'],1)
    def test_worker_finishes(self):
        p=self.make(target=1); self.e.start(p)
        for _ in range(100):
            if p not in self.e.active: break
            time.sleep(.02)
        self.assertEqual(self.e.detail(p)['project']['status'],'Concluído (texto)')
    def test_recovery(self):
        p=self.make(); self.e.cycle(p)
        with self.e.db() as c: c.execute("INSERT INTO attempts(project,cycle,status,started) VALUES(?,2,'Executando',?)",(p,time.time())); c.execute("UPDATE projects SET status='Executando' WHERE id=?",(p,))
        other=Engine(self.e.path,self.fake)
        try:
            d=other.detail(p); self.assertEqual(d['project']['done'],1); self.assertEqual(d['project']['status'],'Pausado'); self.assertEqual(d['counts']['Interrompido'],1)
        finally: other.pool.shutdown()
    def test_sessions_isolated_and_renewed(self):
        p=self.make(target=3); q=self.make()
        self.e.session_budget=1
        self.assertTrue(self.e.cycle(p)); self.assertTrue(self.e.cycle(p))
        d=self.e.detail(p); self.assertEqual(len(d['sessions']),6)
        for role in ('Planejador','Especialista','Revisor'):
            sessions=[x for x in d['sessions'] if x['role']==role]
            self.assertEqual(sessions[0]['predecessor'],sessions[1]['id'])
            self.assertIsNone(sessions[0]['closed']); self.assertIsNotNone(sessions[1]['closed'])
        self.assertEqual(d['call_counts'],{'Respondido':6})
        self.assertIn('Memória individual',self.fake.prompts[3][1])
        self.assertTrue(self.e.cycle(q))
        self.assertNotIn('Memória individual',self.fake.prompts[6][1])
        self.assertEqual(len(self.e.detail(q)['sessions']),3)
    def test_provider_cooldown_and_failed_call_audit(self):
        p=self.make(True); self.fake.fail={'openai'}
        self.assertTrue(self.e.cycle(p)); self.assertTrue(self.e.cycle(p))
        self.assertEqual(self.fake.calls.count('openai'),1)
        self.assertEqual(self.e.detail(p)['call_counts'],{'Falhou':1,'Respondido':6})
        self.assertGreater(self.e.provider_status()['openai']['cooldown_seconds'],0)
        self.assertIn('HTTP 429',self.e.export(p))
    def test_history_excludes_rejected_cycles(self):
        p=self.make(); self.fake.verdict=False
        self.assertFalse(self.e.cycle(p))
        self.fake.verdict=True; self.assertTrue(self.e.cycle(p))
        self.assertNotIn('Memória individual',self.fake.prompts[3][1])
    def test_interrupted_call_recovery(self):
        p=self.make(); self.assertTrue(self.e.cycle(p))
        with self.e.db() as c:
            c.execute("UPDATE provider_calls SET status='Executando',finished=NULL WHERE id=(SELECT max(id) FROM provider_calls)")
        other=Engine(self.e.path,self.fake)
        try:
            self.assertEqual(other.detail(p)['call_counts'],{'Interrompido':1,'Respondido':2})
            self.assertEqual(other.detail(p)['project']['done'],1)
        finally: other.pool.shutdown()
    def test_automatic_team_executes_all_specialists(self):
        p=self.e.create('Software','Melhorar arquitetura',1,False,'auto')
        self.assertEqual(len(self.e.detail(p)['agents']),5)
        self.assertTrue(self.e.cycle(p))
        d=self.e.detail(p)
        self.assertEqual(d['project']['done'],1)
        self.assertEqual([m['role'] for m in d['messages']],['Planejador','Especialista','Arquiteto técnico','Analista de testes','Revisor'])
        self.assertIn('Arquiteto técnico:',self.fake.prompts[-1][1])
        self.assertEqual(len(d['sessions']),5)
        self.assertEqual(self.fake.calls,['ollama']*5)
    def test_custom_agent_and_isolation(self):
        p=self.make(); q=self.make()
        self.e.add_agent(p,'Especialista 3D','Analise malhas')
        with self.assertRaises(ValueError): self.e.add_agent(p,'especialista 3d','Duplicado')
        with self.assertRaises(ValueError): self.e.add_agent(p,'Revisor','Duplicado')
        self.e.set_agent(p,'Especialista 3D','Analise colisões')
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(len(self.e.detail(p)['sessions']),4)
        self.assertEqual(len(self.e.detail(q)['agents']),3)
        self.assertIn('Analise colisões',self.fake.prompts[2][0])
    def test_team_limits_and_invalid_project(self):
        p=self.make()
        for i in range(8): self.e.add_agent(p,f'Extra {i}','Investigue')
        with self.assertRaises(ValueError): self.e.add_agent(p,'Excesso','Investigue')
        with self.assertRaises(ValueError): self.e.add_agent(9999,'Extra','Investigue')
        with self.assertRaises(ValueError): self.e.create('X','Y',1,False,'invalido')
    def wait_worker(self,p):
        for _ in range(300):
            if p not in self.e.active: return
            time.sleep(.01)
        self.fail('Worker não encerrou')
    def test_corrective_retry_recovers_without_double_count(self):
        p=self.make(target=1); self.e.set_retries(p,2)
        original=self.fake.call
        reviews=[]
        def call(provider,system,prompt):
            if 'Responda somente JSON' in system:
                reviews.append(prompt); self.fake.verdict=len(reviews)>1
            return original(provider,system,prompt)
        self.fake.call=call
        self.e.start(p); self.wait_worker(p)
        d=self.e.detail(p)
        self.assertEqual(d['project']['done'],1)
        self.assertEqual(d['counts'],{'Rejeitado':1,'Validado':1})
        self.assertEqual({a['cycle'] for a in d['attempts']},{1})
        self.assertIn('Revisão corretiva',self.fake.prompts[3][1])
        self.assertIn('Trabalho 1',self.fake.prompts[3][1])
        self.assertNotIn('Memória individual',self.fake.prompts[3][1])
    def test_retry_ceiling_and_persistence(self):
        p=self.e.create('X','Y',1,False,'basico',2)
        self.fake.verdict=False
        self.e.start(p); self.wait_worker(p)
        d=self.e.detail(p)
        self.assertEqual(d['counts'],{'Rejeitado':3})
        self.assertEqual(d['project']['done'],0)
        self.assertEqual(d['project']['auto_retries'],2)
        self.assertEqual(d['project']['status'],'Bloqueado')
        with self.assertRaises(ValueError): self.e.set_retries(p,6)
        with self.assertRaises(ValueError): self.e.set_retries(p,True)
    def test_retry_does_not_repeat_provider_failure(self):
        p=self.make(target=1); self.e.set_retries(p,5)
        self.fake.fail={'ollama'}
        self.e.start(p); self.wait_worker(p)
        self.assertEqual(self.e.detail(p)['counts'],{'Falhou':1})
        self.assertEqual(self.e.detail(p)['project']['done'],0)
    def test_pause_during_rejection_prevents_retry(self):
        import threading
        p=self.make(target=1); self.e.set_retries(p,5)
        entered=threading.Event(); release=threading.Event()
        original=self.fake.call
        def call(provider,system,prompt):
            if 'Responda somente JSON' in system:
                entered.set(); release.wait(3); self.fake.verdict=False
            return original(provider,system,prompt)
        self.fake.call=call
        self.e.start(p)
        try:
            self.assertTrue(entered.wait(3)); self.e.pause(p)
        finally: release.set()
        self.wait_worker(p)
        self.assertEqual(self.e.detail(p)['counts'],{'Rejeitado':1})
        self.assertEqual(self.e.detail(p)['project']['status'],'Pausado')
    def test_budget_blocks_midcycle_without_counting(self):
        p=self.e.create('X','Y',1,call_limit=2)
        self.e.start(p); self.wait_worker(p)
        d=self.e.detail(p)
        self.assertEqual(d['project']['calls_reserved'],2)
        self.assertEqual(d['project']['done'],0)
        self.assertEqual(d['project']['status'],'Bloqueado')
        self.assertEqual(len(self.fake.calls),2)
        self.assertIn('Limite de chamadas',d['attempts'][0]['reason'])
        with self.assertRaises(ValueError): self.e.start(p)
        self.e.set_call_limit(p,5)
        self.e.start(p); self.wait_worker(p)
        self.assertEqual(self.e.detail(p)['project']['done'],1)
        self.assertEqual(self.e.detail(p)['project']['calls_reserved'],5)
    def test_budget_includes_failed_fallback(self):
        p=self.e.create('X','Y',1,True,call_limit=2)
        self.fake.fail={'openai'}
        self.assertFalse(self.e.cycle(p))
        d=self.e.detail(p)
        self.assertEqual(d['project']['calls_reserved'],2)
        self.assertEqual(d['call_counts'],{'Falhou':1,'Respondido':1})
        self.assertEqual(len(self.fake.calls),2)
        self.assertEqual(sum(m['reserved'] for m in d['provider_metrics']),2)
        self.assertEqual(sum(m['failed'] for m in d['provider_metrics']),1)
    def test_budget_persistence_and_project_isolation(self):
        p=self.e.create('X','Y',1,call_limit=3); q=self.make()
        self.assertTrue(self.e.cycle(p))
        other=Engine(self.e.path,self.fake)
        try:
            self.assertEqual(other.detail(p)['project']['calls_reserved'],3)
            self.assertEqual(other.detail(q)['project']['calls_reserved'],0)
            self.assertEqual(other.detail(p)['project']['call_limit'],3)
            self.assertIn('Chamadas reservadas: 3 / 3',other.export(p))
        finally: other.pool.shutdown()
    def test_budget_validation(self):
        p=self.make()
        for bad in (-1,True,100000001,1.5,'3'):
            with self.assertRaises(ValueError): self.e.set_call_limit(p,bad)
        with self.assertRaises(ValueError): self.e.set_call_limit(99999,3)
        with self.assertRaises(ValueError): self.e.create('X','Y',1,call_limit=-1)
    def test_adaptive_planner_calibration_and_isolation(self):
        p=self.make(target=10); q=self.make()
        self.e.set_adaptive_routing(p,True)
        self.assertTrue(self.e.cycle(p))
        with self.e.db() as c:
            project=dict(c.execute('SELECT * FROM projects WHERE id=?',(p,)).fetchone())
            aid=c.execute('SELECT id FROM attempts WHERE project=?',(p,)).fetchone()[0]
        self.assertEqual(self.e._rank_local_planners(project,aid,['fixture','new']),['new','fixture'])
        d=self.e.detail(p)
        self.assertEqual(d['routing_decisions'][0]['policy'],'calibracao')
        self.assertEqual(self.e.detail(q)['routing_decisions'],[])
        self.assertEqual(self.e.detail(q)['project']['adaptive_routing'],0)
        self.e.set_adaptive_routing(p,False)
        with self.e.db() as c: project=dict(c.execute('SELECT * FROM projects WHERE id=?',(p,)).fetchone())
        self.assertEqual(self.e._rank_local_planners(project,aid,['fixture','new']),['fixture','new'])
    def test_adaptive_planner_prefers_reliable_model(self):
        p=self.make(target=10); self.e.set_adaptive_routing(p,True)
        self.assertTrue(self.e.cycle(p))
        with self.e.db() as c:
            row=c.execute("SELECT * FROM provider_calls WHERE project=? AND role='Planejador'",(p,)).fetchone()
            for model,status,seconds in [('fast','Falhou',1)]*3+[('stable','Respondido',8)]*3:
                c.execute("""INSERT INTO provider_calls(project,attempt,session,role,provider,model,status,started,finished,prompt,system)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?)""",(p,row['attempt'],row['session'],'Planejador','ollama',model,status,100,100+seconds,'test','test'))
            project=dict(c.execute('SELECT * FROM projects WHERE id=?',(p,)).fetchone())
        self.assertEqual(self.e._rank_local_planners(project,row['attempt'],['fast','stable']),['stable','fast'])
        self.assertEqual(self.e.detail(p)['routing_decisions'][0]['policy'],'adaptativo')
        project['done']=4
        self.assertEqual(self.e._rank_local_planners(project,row['attempt'],['fast','stable']),['fast','stable'])
        self.assertEqual(self.e.detail(p)['routing_decisions'][0]['policy'],'exploracao')
        with self.assertRaises(ValueError): self.e.set_adaptive_routing(p,1)
    def test_adaptive_route_is_used_by_cycle_only_for_planner(self):
        p=self.make(target=3)
        self.e.set_adaptive_routing(p,True)
        selected=[]
        self.fake.candidates=lambda provider,role,cycle: ['a','b'] if provider=='ollama' else ['fixture']
        def call_model(provider,model,system,prompt):
            selected.append((provider,model))
            return self.fake.call(provider,system,prompt)
        self.fake.call_model=call_model
        self.assertTrue(self.e.cycle(p))
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(selected,[('ollama','a')]*3+[('ollama','b'),('ollama','a'),('ollama','a')])
        self.assertEqual(self.e.detail(p)['project']['done'],2)
        self.assertEqual(len(self.e.detail(p)['routing_decisions']),2)
    def test_history_filters_paginates_and_isolates(self):
        p=self.make(target=3); q=self.make()
        self.assertTrue(self.e.cycle(p)); self.assertTrue(self.e.cycle(p)); self.assertTrue(self.e.cycle(q))
        first=self.e.history(p,limit=2)
        second=self.e.history(p,before=first['next_before'],limit=2)
        third=self.e.history(p,before=second['next_before'],limit=2)
        ids=[m['id'] for page in (first,second,third) for m in page['messages']]
        self.assertEqual(len(set(ids)),6); self.assertIsNone(third['next_before'])
        self.assertEqual(len(self.e.history(p,role='Especialista',query='trabalho',status='Validado')['messages']),2)
        self.assertEqual(len(self.e.history(q)['messages']),3)
        self.assertEqual(self.e.history(p,query="' OR 1=1 --")['messages'],[])
        with self.assertRaises(ValueError): self.e.history(p,limit=51)
        with self.assertRaises(ValueError): self.e.history(99999)
    def test_archive_recall_only_accepted_archived_same_agent(self):
        p=self.e.create('X','Investigar arquitetura',4)
        self.e.set_archive_recall(p,True); self.e.session_budget=1
        original=self.fake.call
        def call(provider,system,prompt):
            out=original(provider,system,prompt)
            return out+' arquitetura' if 'Execute a análise' in system else out
        self.fake.call=call
        self.assertTrue(self.e.cycle(p)); self.fake.verdict=False
        self.assertFalse(self.e.cycle(p)); self.fake.verdict=True
        self.assertTrue(self.e.cycle(p))
        with self.e.db() as c:
            project=dict(c.execute('SELECT * FROM projects WHERE id=?',(p,)).fetchone())
            sid=c.execute("SELECT id FROM agent_sessions WHERE project=? AND role='Especialista' AND closed IS NULL",(p,)).fetchone()[0]
        text=self.e._archive_context(project,'Especialista',sid)
        self.assertIn('Trabalho 1 arquitetura',text)
        self.assertNotIn('Trabalho 2 arquitetura',text)
        self.assertIn('Recuperação lexical',self.fake.prompts[7][1])
        self.e.set_archive_recall(p,False)
        with self.e.db() as c: project=dict(c.execute('SELECT * FROM projects WHERE id=?',(p,)).fetchone())
        self.assertEqual(self.e._archive_context(project,'Especialista',sid),'')
    def test_archive_recall_validation_and_persistence(self):
        p=self.make(); self.e.set_archive_recall(p,True)
        with self.assertRaises(ValueError): self.e.set_archive_recall(p,1)
        other=Engine(self.e.path,self.fake)
        try: self.assertEqual(other.detail(p)['project']['archive_recall'],1)
        finally: other.pool.shutdown()
    def test_remote_catalogs_use_headers_and_filter(self):
        from unittest.mock import patch
        from engine import Providers
        p=Providers()
        with patch('engine.request_json',return_value={'data':[{'id':'gpt-6.2-sol'},{'id':'text-embedding-test'}]}) as req:
            self.assertEqual(p.discover_remote('openai','fixture-key')['models'],['gpt-6.2-sol'])
            self.assertEqual(req.call_args.kwargs['headers']['Authorization'],'Bearer fixture-key')
            self.assertNotIn('fixture-key',req.call_args.args[0])
        pages=[{'models':[{'name':'models/gemini-test','supportedGenerationMethods':['generateContent']},{'name':'models/embedding','supportedGenerationMethods':['embedContent']}],'nextPageToken':'next'},{'models':[{'name':'models/gemini-other','supportedGenerationMethods':['generateContent']}]}]
        with patch('engine.request_json',side_effect=pages) as req:
            self.assertEqual(p.discover_remote('gemini','fixture-key')['models'],['gemini-other','gemini-test'])
            self.assertEqual(req.call_count,2)
            self.assertIn('pageToken=next',req.call_args.args[0])
            self.assertEqual(req.call_args.kwargs['headers']['x-goog-api-key'],'fixture-key')
        with self.assertRaises(ValueError): p.discover_remote('invalid','key')
    def test_local_profiles_and_automatic_assignment(self):
        from engine import Providers, local_profile
        p=Providers()
        p.configure({'local_models':['llama3.1:8b','gemma3:4b','qwen2.5-coder:32b','nomic-embed-text:latest'],'auto_local':True})
        self.assertNotIn('nomic-embed-text:latest',p.local_models)
        self.assertEqual(p.candidates('ollama','Planejador',0)[0],'gemma3:4b')
        self.assertEqual(p.candidates('ollama','Especialista',0)[0],'llama3.1:8b')
        self.assertEqual(local_profile('gemma3:4b',{'size':3300000000,'details':{'parameter_size':'4.0B','quantization_level':'Q4_K_M'}})['size_gb'],3.3)
        self.assertTrue(local_profile('qwen2.5vl:7b')['parameters_b']==7)
        with self.assertRaises(ValueError): p.configure({'models':{'gemini':'Gemini API Key'}})
    def test_benchmark_and_remote_response_checks(self):
        from unittest.mock import patch
        from engine import Providers
        p=Providers(); p.configure({'local_models':['gemma3:4b'],'models':{'openai':'gpt-test'},'keys':{'openai':'fixture'}})
        with patch('engine.local_json',return_value={'done':True,'message':{'content':'azul, verde, vermelho'},'eval_count':20,'eval_duration':1000000000}) as req:
            result=p.benchmark_local('gemma3:4b')
            self.assertEqual(result['tokens_per_second'],20)
            self.assertTrue(result['ok']); self.assertEqual(req.call_args.args[1]['keep_alive'],0)
            self.assertTrue(req.call_args.args[0].endswith('/api/chat'))
        with patch('engine.request_json',return_value={'output':[{'content':[{'type':'output_text','text':'OK'}]}]}) as req:
            self.assertTrue(p.test_remote('openai','gpt-test')['ok'])
            self.assertEqual(req.call_args.args[1]['input'],'Responda apenas OK.')
            self.assertNotIn('fixture',req.call_args.args[0])
        with self.assertRaises(ValueError): p.test_remote('gemini','Gemini API Key','fixture')
    def test_auto_team_preserves_existing_instructions(self):
        p=self.e.create('Software','Melhorar código',1,team='software')
        self.e.set_agent(p,'Arquiteto técnico','Minha instrução')
        result=self.e.auto_team(p)
        self.assertEqual(result['total'],7)
        self.assertEqual(self.e.auto_team(p)['added'],[])
        self.assertEqual(next(a for a in self.e.detail(p)['agents'] if a['role']=='Arquiteto técnico')['instructions'],'Minha instrução')
    def test_activity_reports_actual_model_and_diagnostic_exclusion(self):
        p=self.make(target=1)
        with self.e.diagnostic():
            with self.assertRaises(ValueError): self.e.start(p)
            with self.assertRaises(ValueError):
                with self.e.diagnostic(): pass
        self.assertTrue(self.e.cycle(p))
        rows=self.e.detail(p)['agent_activity']
        self.assertEqual(len(rows),3)
        self.assertEqual({x['status'] for x in rows},{'Respondido'})
        self.assertEqual({x['model'] for x in rows},{'fixture'})
    def test_user_feedback_reopens_project_without_editing_goal(self):
        p=self.make(target=1); q=self.make(target=1)
        self.e.start(p); self.wait_worker(p)
        self.assertTrue(self.e.final_report(p)['final'])
        msg=self.e.send_feedback(p,'Corrigir a interface específica',0)
        self.assertEqual(msg['target'],2)
        self.assertEqual(self.e.detail(p)['project']['goal'],'Investigar arquitetura')
        self.assertFalse(self.e.final_report(p)['final'])
        self.assertEqual(self.e.detail(q)['feedback'],[])
        self.e.start(p); self.wait_worker(p)
        self.assertIn('Corrigir a interface específica',self.fake.prompts[3][1])
        self.assertTrue(self.e.final_report(p)['final'])
        self.assertEqual(self.e.detail(p)['feedback'][0]['included'],1)
    def test_feedback_arriving_during_cycle_is_used_on_next_attempt(self):
        p=self.make(target=1)
        original=self.fake.call; sent=[]
        def call(provider,system,prompt):
            if not sent:
                sent.append(self.e.send_feedback(p,'Nova orientação durante execução'))
            return original(provider,system,prompt)
        self.fake.call=call
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(self.e.detail(p)['project']['target'],2)
        self.assertEqual(self.e.detail(p)['feedback'][0]['included'],0)
        self.assertNotIn('Nova orientação durante execução',self.fake.prompts[1][1])
        self.assertTrue(self.e.cycle(p))
        self.assertIn('Nova orientação durante execução',self.fake.prompts[3][1])
    def test_feedback_until_review_extends_only_to_cap(self):
        p=self.make(target=1)
        msg=self.e.send_feedback(p,'Revisar até atender',2,until_review=True)
        self.assertEqual(msg['max_cycle'],3)
        self.e.start(p); self.wait_worker(p)
        report=self.e.final_report(p)
        self.assertEqual(report['done'],3)
        self.assertEqual(report['pending_feedback'],1)
        self.assertFalse(report['final'])
    def test_feedback_review_resolution_and_user_report(self):
        p=self.make(target=1)
        msg=self.e.send_feedback(p,'Verifique critérios',5,until_review=True)
        original=self.fake.call
        def call(provider,system,prompt):
            out=original(provider,system,prompt)
            if 'Responda somente JSON' in system:
                verdict=json.loads(out); verdict.update(user_report='Resposta ao usuário',resolved_feedback=[msg['id'],9999])
                return json.dumps(verdict)
            return out
        self.fake.call=call
        self.assertTrue(self.e.cycle(p))
        report=self.e.final_report(p)
        self.assertTrue(report['final'])
        self.assertEqual(report['target'],1)
        self.assertEqual(report['user_report'],'Resposta ao usuário')
        self.assertEqual(self.e.detail(p)['feedback'][0]['resolved_cycle'],1)
    def test_image_feedback_preserves_attachment_and_blocks_without_vision(self):
        import base64
        p=self.make(target=1); q=self.make()
        png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jPioAAAAASUVORK5CYII='
        msg=self.e.send_feedback(p,'Analise a captura',image={'name':'tela.png','mime':'image/png','data':png})
        mime,raw=self.e.feedback_image(p,msg['id'])
        self.assertEqual(mime,'image/png'); self.assertEqual(raw,base64.b64decode(png))
        with self.assertRaises(ValueError): self.e.feedback_image(q,msg['id'])
        self.assertFalse(self.e.cycle(p)); self.assertEqual(self.e.detail(p)['project']['done'],0)
        with self.assertRaises(ValueError): self.e.send_feedback(p,'Inválida',image={'name':'x','mime':'image/png','data':'AAAA'})
        self.fake.profile=lambda model: {'vision':True}
        seen=[]
        def image_call(provider,model,system,prompt,images):
            seen.extend(images); return self.fake.call(provider,system,prompt)
        self.fake.call_image_model=image_call
        self.assertTrue(self.e.cycle(p)); self.assertEqual(seen[0]['image_data'],raw)
        self.assertEqual(self.e.final_report(p)['pending_feedback'],0)
    def test_agent_preference_does_not_bypass_local_only(self):
        p=self.make(target=1)
        self.e.set_agent(p,'Planejador','Planejamento','openai|fixture')
        self.assertTrue(self.e.cycle(p)); self.assertEqual(self.fake.calls,['ollama']*3)
        self.assertEqual(next(a for a in self.e.detail(p)['agents'] if a['role']=='Planejador')['preferred_model'],'openai|fixture')
        with self.assertRaises(ValueError): self.e.set_agent(p,'Planejador','Planejamento','invalid')
    def test_model_layout_is_persistent_and_isolated(self):
        p=self.make(); q=self.make()
        self.e.set_model_position(p,'ollama|gemma3:4b',120,250)
        self.e.set_model_position(p,'ollama|gemma3:4b',130,260)
        self.assertEqual(self.e.detail(p)['model_layout'],{'ollama|gemma3:4b':[130,260]})
        self.assertEqual(self.e.detail(q)['model_layout'],{})
        with self.assertRaises(ValueError): self.e.set_model_position(p,'ollama|gemma3:4b',900,260)
    def test_image_provider_payloads_include_actual_bytes(self):
        from unittest.mock import patch
        from engine import Providers
        p=Providers(); p.configure({'local_models':['gemma3:4b'],'models':{'openai':'gpt-test','gemini':'gemini-test'},'keys':{'openai':'fixture','gemini':'fixture'}})
        img=[{'image_data':b'abc','image_mime':'image/png'}]
        with patch('engine.local_json',return_value={'message':{'content':'Resposta'}}) as req:
            p.call_image_model('ollama','gemma3:4b','system','prompt',img)
            self.assertEqual(req.call_args.args[1]['messages'][1]['images'],['YWJj'])
        with patch('engine.request_json',return_value={'output':[{'content':[{'type':'output_text','text':'Resposta'}]}]}) as req:
            p.call_image_model('openai','gpt-test','system','prompt',img)
            self.assertEqual(req.call_args.args[1]['input'][0]['content'][1]['image_url'],'data:image/png;base64,YWJj')
        with patch('engine.request_json',return_value={'candidates':[{'content':{'parts':[{'text':'Resposta'}]}}]}) as req:
            p.call_image_model('gemini','gemini-test','system','prompt',img)
            self.assertEqual(req.call_args.args[1]['contents'][0]['parts'][1]['inline_data']['data'],'YWJj')
    def test_multiple_remote_models_and_claude_catalog(self):
        from unittest.mock import patch
        from engine import Providers
        p=Providers()
        p.configure({'remote_models':{'openai':['gpt-a','gpt-b'],'gemini':['gemini-a','gemini-b'],'claude':['claude-a','claude-b']},'keys':{'openai':'fixture','gemini':'fixture','claude':'fixture'}})
        self.assertEqual(p.candidates('openai','Especialista',1),['gpt-b','gpt-a'])
        self.assertEqual(p.candidates('claude','Especialista',0),['claude-a','claude-b'])
        with patch('engine.request_json',side_effect=[{'data':[{'id':'claude-a'}],'has_more':True,'last_id':'claude-a'},{'data':[{'id':'claude-b'}],'has_more':False}]) as req:
            self.assertEqual(p.discover_remote('claude')['models'],['claude-a','claude-b'])
            self.assertIn('after_id=claude-a',req.call_args.args[0])
            self.assertEqual(req.call_args.kwargs['headers']['x-api-key'],'fixture')
        with patch('engine.request_json',return_value={'content':[{'type':'text','text':'OK'}],'stop_reason':'end_turn'}) as req:
            self.assertEqual(p.call_model('claude','claude-b','system','prompt'),'OK')
            self.assertEqual(req.call_args.args[1]['model'],'claude-b')
            self.assertNotIn('fixture',req.call_args.args[0])
        with self.assertRaises(ValueError): p.configure({'remote_models':{'claude':['bad model']}})
    def test_context_rejection_renews_and_retries_same_role(self):
        p=self.make(target=1); original=self.fake.call; failures=[]
        def call(provider,system,prompt):
            if not failures:
                failures.append(1)
                raise ProviderError('Contexto excedido','context')
            return original(provider,system,prompt)
        self.fake.call=call
        self.assertTrue(self.e.cycle(p))
        d=self.e.detail(p)
        self.assertEqual(d['project']['done'],1)
        self.assertEqual(d['call_counts'],{'Falhou':1,'Respondido':3})
        sessions=[x for x in d['sessions'] if x['role']=='Planejador']
        self.assertEqual(len(sessions),2)
        self.assertEqual(sessions[0]['predecessor'],sessions[1]['id'])
    def test_quota_blocks_other_models_of_same_provider(self):
        p=self.make(True,target=1); original=self.fake.call
        self.fake.candidates=lambda provider,role,cycle: ['one','two'] if provider=='openai' else ['fixture']
        attempted=[]
        def call_model(provider,model,system,prompt):
            attempted.append((provider,model))
            if provider=='openai': raise ProviderError('Cota esgotada','quota',3600)
            return original(provider,system,prompt)
        self.fake.call_model=call_model
        self.assertTrue(self.e.cycle(p))
        self.assertEqual([x for x in attempted if x[0]=='openai'],[('openai','one')])
        self.assertGreater(self.e.provider_status()['openai']['cooldown_seconds'],3500)
        self.assertEqual(self.e.detail(p)['project']['done'],1)
    def test_claude_fallback_and_local_privacy(self):
        self.fake.models=dict(self.fake.models,claude='fixture')
        p=self.make(True,target=1); self.fake.fail={'openai'}
        self.assertTrue(self.e.cycle(p))
        self.assertIn('claude',self.fake.calls)
        q=self.make(target=1); self.fake.calls.clear()
        self.assertTrue(self.e.cycle(q))
        self.assertEqual(self.fake.calls,['ollama']*3)
    def test_claude_partial_response_is_not_complete(self):
        from unittest.mock import patch
        from engine import Providers
        p=Providers()
        p.configure({'models':{'claude':'claude-test'},'keys':{'claude':'fixture'}})
        with patch('engine.request_json',return_value={'content':[{'type':'text','text':'partial'}],'stop_reason':'max_tokens'}):
            with self.assertRaises(ProviderError): p.call_model('claude','claude-test','system','prompt')
    def test_provider_malformed_envelopes_are_recoverable(self):
        from unittest.mock import patch
        from engine import Providers, ProviderError
        p=Providers()
        p.configure({'local_models':['local'],'models':{'openai':'gpt-test','gemini':'gemini-test','claude':'claude-test'},'keys':{'openai':'fixture','gemini':'fixture','claude':'fixture'}})
        for provider,payload in [('ollama',None),('ollama',{'message':[]}),('ollama',{'message':{'content':'partial'},'done':False}),('openai',{'output':[None]}),('gemini',{'candidates':[{'content':[] }]}),('claude',{'content':[{'type':'text','text':123}]})]:
            with self.subTest(provider=provider,payload=payload),patch('engine.local_json',return_value=payload),patch('engine.request_json',return_value=payload):
                with self.assertRaises(ProviderError): p.call_model(provider,p.models[provider],'system','prompt')
    def test_fallback_after_malformed_local_response(self):
        from engine import ollama_text
        p=self.make(target=1); original=self.fake.call
        self.fake.candidates=lambda provider,role,cycle:['bad','good']
        def call_model(provider,model,system,prompt):
            if model=='bad': return ollama_text({'message':[]})
            return original(provider,system,prompt)
        self.fake.call_model=call_model
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(self.e.detail(p)['call_counts'],{'Falhou':3,'Respondido':3})
    def test_uncertain_local_timeout_tries_at_most_two_local_models(self):
        # v0.29.2: um timeout bloqueia o modelo, nao o papel; no maximo 2 timeouts por chamada.
        p=self.make(target=1)
        self.fake.candidates=lambda provider,role,cycle:['first','second','third']
        attempted=[]
        def call_model(provider,model,system,prompt):
            attempted.append(model)
            raise ProviderError('Tempo de espera esgotado','uncertain')
        self.fake.call_model=call_model
        self.assertFalse(self.e.cycle(p))
        self.assertEqual(attempted,['first','second'])
        self.assertEqual(self.e.detail(p)['project']['done'],0)
    def test_uncertain_local_timeout_falls_back_and_cycle_completes(self):
        # Caso real (Doug, 16/12/2026): llama3.1:8b estourou 120 s como Especialista com
        # gemma3:4b disponivel; a tentativa inteira falhava. Agora o segundo modelo responde.
        p=self.make(target=1)
        self.fake.candidates=lambda provider,role,cycle:['lento','rapido']
        original=self.fake.call; attempted=[]
        def call_model(provider,model,system,prompt):
            attempted.append(model)
            if model=='lento': raise ProviderError('Tempo de espera esgotado','uncertain')
            return original(provider,system,prompt)
        self.fake.call_model=call_model
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(attempted[:2],['lento','rapido'])
        self.assertNotIn('lento',attempted[2:])
        self.assertEqual(self.e.detail(p)['project']['done'],1)
    def test_local_generation_requests_short_keep_alive(self):
        from unittest.mock import patch
        from engine import Providers
        p=Providers();p.configure({'local_models':['local']})
        with patch('engine.local_json',return_value={'message':{'content':'OK'},'done':True}) as req:
            self.assertEqual(p.call_model('ollama','local','system','prompt'),'OK')
            self.assertEqual(req.call_args.args[1]['keep_alive'],'2m')
    def test_invalid_reviewer_retries_only_review(self):
        p=self.make(target=1); original=self.fake.call; reviews=[]
        def call(provider,system,prompt):
            if 'Responda somente JSON' in system:
                reviews.append(prompt)
                if len(reviews)==1: return '{"accepted":'
            return original(provider,system,prompt)
        self.fake.call=call
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(len(reviews),2)
        self.assertIn('Correção de formato',reviews[1])
        self.assertEqual(self.e.detail(p)['project']['done'],1)
        self.assertEqual(self.e.detail(p)['call_counts'],{'Falhou':1,'Respondido':3})

    def test_review_parser_never_infers_approval(self):
        from engine import parse_review
        for value in ['true','{"accepted":"true","reason":"ok","next":"x","summary":"x"}','{"accepted":true}', 'texto {"accepted":true}', None]:
            with self.subTest(value=value):
                with self.assertRaises(ProviderError): parse_review(value)
        result=parse_review('```JSON\n{"accepted":false,"reason":"pendente","next":"x","summary":"x"}\n```')
        self.assertFalse(result['accepted'])

    def test_review_fallback_preserves_rejection(self):
        p=self.make(target=1); original=self.fake.call
        self.fake.candidates=lambda provider,role,cycle:['bad','good'] if role=='Revisor' else ['good']
        self.fake.verdict=False
        def call_model(provider,model,system,prompt):
            if model=='bad': return '{"accepted":true'
            return original(provider,system,prompt)
        self.fake.call_model=call_model
        self.assertFalse(self.e.cycle(p))
        d=self.e.detail(p)
        self.assertEqual(d['project']['done'],0)
        self.assertEqual(d['counts'],{'Rejeitado':1})
        self.assertEqual(d['call_counts'],{'Falhou':1,'Respondido':3})

    def test_review_retry_does_not_exceed_call_budget(self):
        p=self.make(target=1); self.e.set_call_limit(p,3); self.fake.invalid=True
        self.assertFalse(self.e.cycle(p))
        d=self.e.detail(p)
        self.assertEqual(d['project']['calls_reserved'],3)
        self.assertEqual(d['project']['done'],0)
    def test_new_gateway_catalog_and_chat_contract(self):
        from unittest.mock import patch
        from engine import Providers,GATEWAYS
        p=Providers()
        for provider,(base,_) in GATEWAYS.items():
            model='example/model:free' if provider=='openrouter' else 'example-model'
            p.configure({'remote_models':{provider:[model]},'keys':{provider:'fixture-secret'}})
            with self.subTest(provider=provider),patch('engine.request_json',return_value={'choices':[{'finish_reason':'stop','message':{'content':'OK'}}]}) as req:
                self.assertEqual(p.call_model(provider,model,'system','prompt'),'OK')
                self.assertEqual(req.call_args.args[0],base+'/chat/completions')
                self.assertEqual(req.call_args.args[2]['Authorization'],'Bearer fixture-secret')
                self.assertEqual(req.call_args.args[1]['model'],model)
                if provider=='openrouter':
                    self.assertEqual(req.call_args.args[1]['provider']['max_price'],{'prompt':0,'completion':0})
            if provider!='zai':
                with patch('engine.request_json',return_value={'data':[{'id':model,'architecture':{'input_modalities':['text'],'output_modalities':['text']}},{'id':'paid-model'}]}) as req:
                    self.assertIn(model,p.discover_remote(provider)['models'])
                    self.assertEqual(req.call_args.args[0],base+'/models')
                    if provider=='openrouter': self.assertNotIn('paid-model',p.discover_remote(provider)['models'])
            else:
                self.assertEqual(p.discover_remote(provider)['models'],[])

    def test_openrouter_rejects_paid_and_truncated_results(self):
        from unittest.mock import patch
        from engine import Providers,gateway_response
        p=Providers()
        with self.assertRaises(ValueError): p.configure({'remote_models':{'openrouter':['paid-model']}})
        with patch('engine.request_json') as req:
            with self.assertRaises(ProviderError): gateway_response('openrouter','paid-model','key','s','p')
            req.assert_not_called()
        with patch('engine.request_json',return_value={'choices':[{'finish_reason':'length','message':{'content':'partial'}}]}):
            with self.assertRaises(ProviderError): gateway_response('openrouter','openrouter/free','key','s','p')

    def test_gateway_rotation_and_local_privacy(self):
        self.fake.models=dict(self.fake.models,groq='fixture',kilo='fixture')
        p=self.make(True,target=2)
        self.assertTrue(self.e.cycle(p))
        self.assertTrue(self.e.cycle(p))
        messages=self.e.detail(p)['messages']
        specialists=[m['provider'] for m in messages if m['role']=='Especialista']
        self.assertEqual(specialists,['groq','kilo'])
        q=self.make(target=1)
        self.fake.calls.clear()
        self.assertTrue(self.e.cycle(q))
        self.assertEqual(self.fake.calls,['ollama']*3)

    def test_free_only_disallows_other_providers_even_preferred(self):
        self.fake.models=dict(self.fake.models,groq='fixture',openrouter='openrouter/free')
        p=self.make(True,target=1)
        self.e.set_free_only(p,True)
        self.e.set_agent(p,'Especialista','Análise','groq|fixture')
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(set(self.fake.calls),{'ollama','openrouter'})
        self.assertEqual(self.e.detail(p)['project']['free_only'],1)
        q=self.make()
        self.assertEqual(self.e.detail(q)['project']['free_only'],0)

    def test_invalid_credential_is_not_retried_in_other_roles_or_cycles(self):
        p=self.make(True,target=2)
        original=self.fake.call
        def call(provider,system,prompt):
            if provider=='openai':
                self.fake.calls.append(provider)
                raise ProviderError('HTTP 401','auth')
            return original(provider,system,prompt)
        self.fake.call=call
        self.assertTrue(self.e.cycle(p))
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(self.fake.calls.count('openai'),1)
        self.assertTrue(self.e.provider_status()['openai']['auth_blocked'])

    def test_old_model_preferences_migrate_with_new_providers(self):
        from engine import Providers
        p=Providers()
        p.restore_preferences({'endpoint':'http://127.0.0.1:11434','local_models':['gemma3:4b'],'remote_models':{'openai':['gpt-test'],'gemini':[],'claude':[]},'auto_local':True})
        self.assertEqual(p.local_models,['gemma3:4b'])
        self.assertEqual(p.remote_models['openai'],['gpt-test'])
        self.assertEqual(p.remote_models['groq'],[])
        self.assertNotIn('keys',p.preferences())
    def test_goal_edit_preserves_history_and_applies_to_next_cycle(self):
        p=self.make(target=3); q=self.make()
        self.assertTrue(self.e.cycle(p))
        old=self.e.detail(p)
        r=self.e.edit_goal(p,'Novo objetivo detalhado',0)
        self.assertEqual(r,{'revision':1,'target':3,'changed':True})
        d=self.e.detail(p)
        self.assertEqual(d['project']['done'],1)
        self.assertEqual(d['messages'],old['messages'])
        self.assertEqual(d['attempts'][0]['goal_revision'],0)
        self.assertEqual(self.e.detail(q)['project']['goal'],'Investigar arquitetura')
        self.assertTrue(self.e.cycle(p))
        self.assertIn('Objetivo: Novo objetivo detalhado',self.fake.prompts[3][1])
        self.assertEqual(self.e.detail(p)['attempts'][0]['goal_revision'],1)
        self.assertIn('Investigar arquitetura',self.e.export(p))
        self.assertIn('Histórico de edições do objetivo',self.e.export(p))
        with self.assertRaises(ValueError): self.e.edit_goal(p,'Texto desatualizado',0)
        with self.assertRaises(ValueError): self.e.edit_goal(p,' ',1)
        self.assertFalse(self.e.edit_goal(p,'Novo objetivo detalhado',1)['changed'])

    def test_goal_edit_during_last_cycle_keeps_attempt_snapshot(self):
        p=self.make(target=1); original=self.fake.call; changes=[]
        def call(provider,system,prompt):
            if not changes:
                changes.append(self.e.edit_goal(p,'Objetivo revisado ao vivo',0))
            return original(provider,system,prompt)
        self.fake.call=call
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(changes[0]['target'],2)
        self.assertEqual(self.e.detail(p)['attempts'][0]['goal_revision'],0)
        self.assertNotIn('Objetivo: Objetivo revisado ao vivo',self.fake.prompts[1][1])
        self.assertTrue(self.e.cycle(p))
        self.assertIn('Objetivo: Objetivo revisado ao vivo',self.fake.prompts[3][1])

    def test_goal_edit_completed_project_reopens_and_persists(self):
        p=self.make(target=1);self.e.start(p);self.wait_worker(p)
        self.assertTrue(self.e.final_report(p)['final'])
        self.e.edit_goal(p,'Novo requisito',0)
        other=Engine(self.e.path,self.fake)
        try:
            d=other.detail(p)
            self.assertEqual(d['project']['status'],'Pausado')
            self.assertEqual(d['project']['goal'],'Novo requisito')
            self.assertEqual(d['project']['done'],1)
            self.assertEqual(d['project']['target'],2)
            self.assertFalse(other.final_report(p)['final'])
            self.assertEqual(len(d['goal_revisions']),2)
        finally: other.pool.shutdown()

    def test_near_duplicate_does_not_advance_cycle(self):
        p=self.make(target=3); original=self.fake.call; n=[0]
        base=' '.join('requisito'+str(i) for i in range(180))
        def call(provider,system,prompt):
            if 'Execute a análise' in system:
                n[0]+=1; return base+' detalhe '+str(n[0])
            return original(provider,system,prompt)
        self.fake.call=call
        self.assertTrue(self.e.cycle(p))
        self.assertFalse(self.e.cycle(p))
        self.assertEqual(self.e.detail(p)['project']['done'],1)
        self.assertIn('quase repetida',self.e.detail(p)['attempts'][0]['reason'])
        self.e.edit_goal(p,'Novo objetivo independente',0)
        self.assertTrue(self.e.cycle(p))

    def test_http400_skips_only_bad_model_in_other_roles(self):
        p=self.make(True,target=2);original=self.fake.call;attempted=[]
        self.fake.candidates=lambda provider,role,cycle:['bad','good'] if provider=='gemini' else ['fixture']
        def call_model(provider,model,system,prompt):
            attempted.append((provider,model))
            if provider=='gemini' and model=='bad': raise ProviderError('HTTP 400','request')
            return original(provider,system,prompt)
        self.fake.call_model=call_model
        self.fake.fail={'openai'}
        self.assertTrue(self.e.cycle(p));self.assertTrue(self.e.cycle(p))
        self.assertEqual(attempted.count(('gemini','bad')),1)
        self.assertIn(('gemini','good'),attempted)
    def test_parallel_experts_overlap_across_providers_and_export(self):
        import threading
        from deliveries import create_delivery
        self.fake.models=dict(self.fake.models,nvidia='fixture',sambanova='fixture')
        p=self.e.create('Projeto','Objetivo',1,True,team='software')
        self.e.set_parallel_experts(p,True)
        original=self.fake.call; barrier=threading.Barrier(2); seen=[]
        def call(provider,system,prompt):
            if 'independentemente; o revisor' in prompt:
                seen.append(provider)
                barrier.wait(timeout=5)
                return 'Contribuição independente '+provider
            return original(provider,system,prompt)
        self.fake.call=call
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(set(seen),{'nvidia','sambanova'})
        self.assertEqual(self.e.detail(p)['project']['done'],1)
        self.assertEqual(self.e.detail(p)['call_counts'],{'Respondido':5})
        result=create_delivery(self.e,p,Path(self.tmp.name)/'out')
        self.assertEqual(result['accepted_cycles'],1)

    def test_parallel_same_provider_is_serialized(self):
        import threading
        self.fake.models={'ollama':'fixture','openai':'fixture'}
        p=self.e.create('Projeto','Objetivo',1,True,team='software')
        self.e.set_parallel_experts(p,True)
        original=self.fake.call; lock=threading.Lock(); active=[0]; peak=[0]; seen=[]
        def call(provider,system,prompt):
            if 'independentemente; o revisor' in prompt:
                with lock:
                    active[0]+=1;peak[0]=max(peak[0],active[0]);seen.append(provider)
                time.sleep(.08)
                with lock: active[0]-=1
                return 'Resposta '+system
            return original(provider,system,prompt)
        self.fake.call=call
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(seen,['openai','openai'])
        self.assertEqual(peak[0],1)

    def test_parallel_preserves_budget_and_local_privacy(self):
        q=self.make()
        with self.assertRaises(ValueError): self.e.set_parallel_experts(q,True)
        p=self.e.create('Projeto','Objetivo',1,True,team='software',call_limit=3)
        self.e.set_parallel_experts(p,True)
        self.assertFalse(self.e.cycle(p))
        d=self.e.detail(p)
        self.assertEqual(d['project']['calls_reserved'],3)
        self.assertEqual(d['project']['done'],0)
        self.assertEqual(d['call_counts'],{'Respondido':3})
        self.assertFalse(d['project']['free_only'])
        with self.assertRaises(ValueError): self.e.set_parallel_experts(p,1)

    def test_parallel_free_only_preserves_provider_restriction(self):
        self.fake.models=dict(self.fake.models,nvidia='fixture',sambanova='fixture',openrouter='openrouter/free')
        p=self.e.create('Projeto','Objetivo',1,True,team='software')
        self.e.set_parallel_experts(p,True); self.e.set_free_only(p,True)
        self.assertTrue(self.e.cycle(p))
        self.assertEqual(set(self.fake.calls),{'ollama','openrouter'})
        self.assertEqual(self.e.detail(p)['project']['parallel_experts'],1)
if __name__=='__main__': unittest.main()
