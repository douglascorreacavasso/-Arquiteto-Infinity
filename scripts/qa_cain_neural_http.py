import os,sys,tempfile,threading,subprocess,json,urllib.request,urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix="infinity-cain-qa-") as t:
 p=Path(t)
 for k in list(os.environ):
  if any(x in k.upper() for x in ('API_KEY','API_TOKEN','INFINITY_','OLLAMA_','OPENAI_','GEMINI_','ANTHROPIC_','GROQ_','OPENROUTER_','NVIDIA_','SAMBANOVA_','KILO_','REQUESTY_','MISTRAL_')):os.environ.pop(k,None)
 for k,v in {"LOCALAPPDATA":p/"Local","APPDATA":p/"Roaming","USERPROFILE":p/"Home","HOME":p/"Home"}.items():os.environ[k]=str(v)
 sys.path.insert(0,str(ROOT));import engine
 calls=[]
 def blocked(*a,**k):calls.append("blocked");raise RuntimeError("provider forbidden")
 engine.Providers.call=blocked
 for k in ("request_json","local_json"):
  if hasattr(engine,k):setattr(engine,k,blocked)
 import app
 assert app.DATA.resolve()==(p/"Local/ArquitetoInfinity").resolve()
 s=ThreadingHTTPServer(("127.0.0.1",0),app.Handler);threading.Thread(target=s.serve_forever,daemon=True).start();url=f"http://127.0.0.1:{s.server_port}/api/cain-neural-observe"
 try:
  b={"domain":"software","depth":"deep","deadline":35,"workLimit":60,"searchBudget":300,"seed":1234,"specialists":2,"parallel":2,"method":"adaptive"}
  sig=json.loads(subprocess.check_output(["node","-e","const C=require('./ui/cain-infinity-engine.js');console.log(JSON.stringify(C.generate("+json.dumps(b)+").results.map(r=>r.signature)))"],cwd=ROOT))
  d={"scope":"a"*64,"brief":b,"signatures":sig}
  def req(payload,auth=True):
   h={"Content-Type":"application/json"}
   if auth:h["X-Infinity-Token"]=app.token
   try:
    with urllib.request.urlopen(urllib.request.Request(url,data=json.dumps(payload).encode(),headers=h),timeout=25) as r:return r.status,json.load(r)
   except urllib.error.HTTPError as e:return e.code,{}
  assert req(d,False)[0]==403
  code,x=req(d);assert code==200 and x["neural_score"]["status"]=="cold_start" and not x["training"] and x["samples"]>=2
  assert req(d)[1]["samples"]==x["samples"];assert req({**d,"signatures":["f"*64]})[0]>=400
  assert not app.engine.queue_status()["running"] and not app.engine.queue_status()["waiting"] and not calls
  print(json.dumps({"status":"PASS","auth":True,"samples":x["samples"],"graph_events":x["graph"]["eventos"],"training":False,"provider_attempts":len(calls),"dispatch":False}))
 finally:s.shutdown();s.server_close();app.engine.close_recovery();app.engine.pool.shutdown(wait=True,cancel_futures=True);app.lockfile.close()
