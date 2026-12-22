import json,os,sys,tempfile,unittest,threading,urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from engine import Engine

class Fixture:
    local_models=["rapido:4b","iterativo:4b"]
    def __init__(self):self.models={"ollama":self.local_models[0]};self.verdict=True;self.calls=0
    def available(self,p):return p=="ollama"
    def profile(self,model):return {}
    def call(self,p,system,prompt):
        self.calls+=1
        if "Responda somente JSON" in system:
            return json.dumps(dict(accepted=self.verdict,reason="Parecer de fixture",next="Revisar",summary="Resumo"))
        return ("Trabalho de fixture sobre arquitetura e plano de testes. "*8)+str(self.calls)

def fill(e,f,name,feedback,success,model,repeats):
    pid=e.create(name,"Projetar e revisar uma aplicação de agenda",repeats)
    if feedback:e.send_feedback(pid,"Verifique a ordem dos testes de aceitação.")
    for _ in range(repeats):
        f.models["ollama"]=model; f.verdict=success
        assert e.cycle(pid) is success, (name,model,success)
    return pid

def train(e,f):
    for i in range(3):
        # Deliberate context shift: one strategy wins first draft and the other wins correction.
        for m in f.local_models:
            fill(e,f,f"treino inicial {i} {m}",False,m=="rapido:4b",m,4)
            fill(e,f,f"treino revisao {i} {m}",True,m=="iterativo:4b",m,2)

def counts(e):
    with e.db() as c:
        return {x:c.execute("SELECT count(*) FROM "+x).fetchone()[0]
                for x in ("attempts","attempt_feedback","provider_calls","routing_decisions","projects")}

def compare(e,f):
    train(e,f)
    cold=e.create("fora do treino","Agenda colaborativa com revisão",1)
    seen={}
    for ctx in ("sem_feedback","com_feedback"):
        # No test outcome exists in the training database when predictions are made.
        seen[ctx]=e.flow_learning_shadow(cold,"Especialista",ctx)
    rows=[]
    before=counts(e); calls=f.calls
    for i in range(4):
        for ctx in seen:
            feedback=ctx=="com_feedback"; accepted={}
            with tempfile.TemporaryDirectory() as td:
                hf=Fixture(); he=Engine(Path(td)/"holdout.sqlite",providers=hf)
                try:
                    for model in hf.local_models:
                        # Known answer for parity with engineered context shift, not native model accuracy.
                        correct="iterativo:4b" if feedback else "rapido:4b"
                        fill(he,hf,f"holdout {i} {model}",feedback,model==correct,model,1)
                        accepted[model]=(model==correct)
                finally:he.pool.shutdown(wait=True)
            a=seen[ctx];base=a["baseline"][0];candidate=a["candidatos"][0]["modelo"]
            rows.append(dict(caso=i,contexto=ctx,baseline=base,candidato=candidate,
                             baseline_aceito=accepted[base],candidato_aceito=accepted[candidate]))
    assert counts(e)==before and f.calls==calls
    return dict(baseline_validacoes=sum(x["baseline_aceito"] for x in rows),
                candidato_validacoes=sum(x["candidato_aceito"] for x in rows),casos=len(rows),
                treinamento=before,nenhuma_chamada_na_consulta=True,nenhuma_mudanca_de_fila=True,
                provedor="fixture controlada; não é resultado de Ollama",projetos_holdout_separados=True,
                decisoes=seen,linhas=rows)

class TestFlowLearning(unittest.TestCase):
    def test_fixture_holdout_and_real_handler(self):
        with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{"LOCALAPPDATA":td}):
            import app
            # Exercise the actual authenticated route with a controlled database.
            fixture=Fixture(); real=Engine(Path(td)/"fixtures.sqlite",providers=fixture)
            srv=ThreadingHTTPServer(("127.0.0.1",0),app.Handler)
            worker=threading.Thread(target=srv.serve_forever,daemon=True);worker.start()
            try:
                result=compare(real,fixture)
                self.assertEqual(result["baseline_validacoes"],4)
                self.assertEqual(result["candidato_validacoes"],8)
                q=real.create("Teste API", "Documentar uma agenda",1)
                calls=fixture.calls
                with patch.object(app,"engine",real):
                    url=f"http://127.0.0.1:{srv.server_port}/api/flow-learning-shadow?id={q}&role=Especialista&context=com_feedback"
                    with self.assertRaises(urllib.error.HTTPError) as err:urllib.request.urlopen(url)
                    self.assertEqual(err.exception.code,403)
                    req=urllib.request.Request(url,headers={"X-Infinity-Token":app.token})
                    with urllib.request.urlopen(req) as response:r=json.load(response)
                    self.assertTrue(r["nao_aplicado"]);self.assertEqual(r["candidatos"][0]["modelo"],"iterativo:4b")
                    self.assertEqual(fixture.calls,calls)
                    bad=urllib.request.Request(url.replace("com_feedback","abc"),headers={"X-Infinity-Token":app.token})
                    with self.assertRaises(urllib.error.HTTPError) as err:urllib.request.urlopen(bad)
                    self.assertEqual(err.exception.code,400)
            finally:
                srv.shutdown();srv.server_close();worker.join()
                app.engine.pool.shutdown(wait=True);real.pool.shutdown(wait=True)

    def test_cold_start_and_exclusion(self):
        from flow_learning import recomendar
        with tempfile.TemporaryDirectory() as td:
            f=Fixture(); e=Engine(Path(td)/"test.sqlite",providers=f)
            try:
                pid=e.create("Consulta sem histórico","Objetivo",1)
                f.verdict=True
                for _ in range(2):
                    f.models["ollama"]="rapido:4b"
                    if e.detail(pid)["project"]["done"]==0:e.cycle(pid)
                r=e.flow_learning_shadow(pid,"Especialista","sem_feedback")
                self.assertTrue(all(x["casos"]==0 and x["ajuste"]==0 for x in r["candidatos"]))
                with e.db() as c:
                    b=recomendar(c,pid,"Especialista","sem_feedback",f.local_models,blocked={"rapido:4b":"não permitido"})
                self.assertEqual(b["candidatos"][-1]["status"],"excluído")
            finally:e.pool.shutdown(wait=True)

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as td:
        f=Fixture();e=Engine(Path(td)/"result.sqlite",providers=f)
        try:print(json.dumps(compare(e,f),ensure_ascii=False,indent=2))
        finally:e.pool.shutdown(wait=True)
