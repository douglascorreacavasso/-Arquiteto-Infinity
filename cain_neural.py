"""Separate cold-start CAIN MLP, only validated synthetic software schedules, no dispatch."""
import json,hashlib,subprocess,os,shutil,tempfile,threading,re
from pathlib import Path
HEX=re.compile(r"^[a-f0-9]{64}$")
class CainNeuralStore:
 def __init__(self,path,ui):self.path=Path(path);self.ui=Path(ui);self.lock=threading.Lock()
 def record(self,d):
  if not isinstance(d,dict) or set(d)!={"scope","brief","signatures"} or not isinstance(d["scope"],str) or not HEX.fullmatch(d["scope"]):raise ValueError("Escopo invalido")
  if not isinstance(d["brief"],dict) or d["brief"].get("domain")!="software" or d["brief"].get("method")!="adaptive":raise ValueError("Somente simulacao de software")
  sig=d["signatures"]
  if not isinstance(sig,list) or not 1<=len(sig)<=3 or any(not isinstance(v,str) or not HEX.fullmatch(v) for v in sig) or len(set(sig))!=len(sig):raise ValueError("Recibos invalidos")
  root=self.ui/"cain-neural"/"cain-r24"
  for rel,h in json.loads((root/"MANIFEST.json").read_text(encoding="utf8")).items():
   p=(root/rel).resolve()
   if not p.is_relative_to(root.resolve()) or hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise ValueError("CAIN integrity")
  if hashlib.sha256((root/"receiver-neural-v2.cjs").read_bytes()).hexdigest()!="3b4c6d3e193c0aa6173d304dc0a003088edb12847f9fe3d2d74294a02c3c3075":raise ValueError("CAIN MLP integrity")
  node=shutil.which("node")
  if not node:raise ValueError("Node local indisponivel")
  with self.lock:
   path=self.path/d["scope"]/"model-ledger.json";old={"rounds":[],"snapshot":None}
   if path.exists():
    if path.stat().st_size>500000:raise ValueError("Memoria acima do limite")
    old=json.loads(path.read_text(encoding="utf8"))
   row={"brief":d["brief"],"signatures":sorted(sig)}
   rounds=old["rounds"] if row in old["rounds"] else old["rounds"]+[row]
   if len(rounds)>24:raise ValueError("Memoria cheia; preservar antes de nova epoca")
   cp=subprocess.run([node,str(self.ui/"cain-neural"/"bridge.cjs")],input=json.dumps({"scope":d["scope"],"rounds":rounds,"saved":old["snapshot"]}),encoding="utf8",text=True,capture_output=True,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
   if cp.returncode:raise ValueError("Recibo invalido ou CAIN indisponivel")
   result=json.loads(cp.stdout)
   path.parent.mkdir(parents=True,exist_ok=True)
   fd,tmp=tempfile.mkstemp(dir=path.parent,prefix="tmp-")
   try:
    with os.fdopen(fd,"w",encoding="utf8") as f:json.dump({"rounds":rounds,"snapshot":result["snapshot"]},f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
   finally:
    if os.path.isfile(tmp):os.unlink(tmp)
   return {k:v for k,v in result.items() if k!="snapshot"}
