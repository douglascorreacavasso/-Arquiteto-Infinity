"""Arquiteto Infinity — persistent, evidence-based conversational orchestration."""
import os, sqlite3, json, time, threading, hashlib, urllib.request, urllib.error, urllib.parse, re
from pathlib import Path
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor

ROLES={'Planejador':'Transforme o objetivo em uma próxima tarefa específica e critérios verificáveis.', 'Especialista':'Execute a análise intelectual solicitada. Produza uma contribuição concreta, não alegue testes ou alterações externas não realizadas.', 'Revisor':'Revise criticamente a contribuição, inclusive lacunas e contradições. Responda somente JSON com accepted (boolean), reason (texto), next (texto) e summary (texto curto para continuidade). accepted indica apenas adequação da análise textual, não execução de código.'}
class ProviderError(Exception): pass

def request_json(url, data=None, headers=None):
    req=urllib.request.Request(url, data=None if data is None else json.dumps(data).encode(), headers={'Content-Type':'application/json',**(headers or {})})
    try:
        with urllib.request.urlopen(req,timeout=120) as r: return json.load(r)
    except urllib.error.HTTPError as e: raise ProviderError(f'HTTP {e.code}') from None
    except (OSError, ValueError): raise ProviderError('Conexão indisponível ou resposta inválida') from None

class Providers:
    def __init__(self):
        self.keys={'openai':os.getenv('OPENAI_API_KEY',''),'gemini':os.getenv('GEMINI_API_KEY','') or os.getenv('GOOGLE_API_KEY','')}
        self.models={'openai':os.getenv('INFINITY_GPT_MODEL',''),'gemini':os.getenv('INFINITY_GEMINI_MODEL',''),'ollama':os.getenv('INFINITY_OLLAMA_MODEL','')}
    def list_local(self): return [x['name'] for x in request_json('http://127.0.0.1:11434/api/tags').get('models',[])]
    def configure(self, data):
        for p in self.models:
            if p in data.get('models',{}): self.models[p]=str(data['models'][p]).strip()[:150]
        for p in self.keys:
            if data.get('keys',{}).get(p): self.keys[p]=str(data['keys'][p]).strip()
    def available(self,p): return bool(self.models.get(p) and (p=='ollama' or self.keys.get(p)))
    def call(self,p,system,prompt):
        model=self.models[p]
        if not self.available(p): raise ProviderError('Modelo ou credencial não configurado')
        if p=='ollama':
            d=request_json('http://127.0.0.1:11434/api/chat',{'model':model,'stream':False,'messages':[{'role':'system','content':system},{'role':'user','content':prompt}]}); out=d.get('message',{}).get('content','')
        elif p=='openai':
            d=request_json('https://api.openai.com/v1/responses',{'model':model,'instructions':system,'input':prompt,'store':False},{'Authorization':'Bearer '+self.keys[p]}); out='\n'.join(c.get('text','') for i in d.get('output',[]) for c in i.get('content',[]) if c.get('type')=='output_text')
            if d.get('status') not in (None,'completed'): raise ProviderError('Resposta remota incompleta')
        elif p=='gemini':
            model=urllib.parse.quote(model.removeprefix('models/'),safe='')
            d=request_json('https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent',{'system_instruction':{'parts':[{'text':system}]},'contents':[{'parts':[{'text':prompt}]}]},{'x-goog-api-key':self.keys[p]}); out='\n'.join(x.get('text','') for c in d.get('candidates',[]) if c.get('finishReason') in (None,'STOP') for x in c.get('content',{}).get('parts',[]) if not x.get('thought'))
        else: raise ProviderError('Motor desconhecido')
        if not isinstance(out,str) or not out.strip(): raise ProviderError('Resposta vazia')
        return out.strip()

class Engine:
    def __init__(self, path, providers=None):
        self.path=str(path); self.providers=providers or Providers(); self.lock=threading.RLock(); self.pool=ThreadPoolExecutor(max_workers=2); self.active=set(); self.closed=False
        with self.db() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY,name TEXT NOT NULL,goal TEXT NOT NULL,target INTEGER NOT NULL,remote INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'Pronto',done INTEGER NOT NULL DEFAULT 0,summary TEXT NOT NULL DEFAULT '',created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY,project INTEGER NOT NULL,cycle INTEGER NOT NULL,status TEXT NOT NULL,started REAL NOT NULL,finished REAL,reason TEXT DEFAULT '',digest TEXT DEFAULT '',FOREIGN KEY(project) REFERENCES projects(id));
            CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,project INTEGER NOT NULL,attempt INTEGER NOT NULL,role TEXT NOT NULL,provider TEXT NOT NULL,model TEXT NOT NULL,content TEXT NOT NULL,created REAL NOT NULL,duration REAL NOT NULL,FOREIGN KEY(attempt) REFERENCES attempts(id));
            CREATE TABLE IF NOT EXISTS agents(project INTEGER,role TEXT,instructions TEXT,PRIMARY KEY(project,role));
            CREATE INDEX IF NOT EXISTS msg_project ON messages(project,id); CREATE INDEX IF NOT EXISTS att_project ON attempts(project,id);
            CREATE UNIQUE INDEX IF NOT EXISTS verified_once ON attempts(project,cycle) WHERE status='Validado';''')
            c.execute("UPDATE attempts SET status='Interrompido',finished=?,reason='Encerramento anterior sem confirmação' WHERE status='Executando'",(time.time(),)); c.execute("UPDATE projects SET status='Pausado' WHERE status IN ('Executando','Na fila','Pausando')")
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=15); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA busy_timeout=15000')
        try:
            with c: yield c
        finally: c.close()
    def create(self,name,goal,target,remote=False):
        if not name.strip() or not goal.strip() or len(name)>120 or len(goal)>30000 or not 1<=target<=1000000: raise ValueError('Nome, objetivo ou meta inválidos (1 a 1.000.000).')
        with self.db() as c:
            pid=c.execute('INSERT INTO projects(name,goal,target,remote,created) VALUES(?,?,?,?,?)',(name,goal,target,int(remote),time.time())).lastrowid
            c.executemany('INSERT INTO agents VALUES(?,?,?)',[(pid,r,s) for r,s in ROLES.items()]); return pid
    def projects(self):
        with self.db() as c: return [dict(x) for x in c.execute('SELECT * FROM projects ORDER BY id DESC')]
    def detail(self,pid):
        with self.db() as c:
            p=c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
            if not p: raise ValueError('Projeto inexistente')
            return {'project':dict(p),'agents':[dict(x) for x in c.execute('SELECT * FROM agents WHERE project=?',(pid,))], 'attempts':[dict(x) for x in c.execute('SELECT * FROM attempts WHERE project=? ORDER BY id DESC LIMIT 100',(pid,))], 'messages':[dict(x) for x in c.execute('SELECT * FROM (SELECT * FROM messages WHERE project=? ORDER BY id DESC LIMIT 90) ORDER BY id',(pid,))], 'counts':{x['status']:x['n'] for x in c.execute('SELECT status,count(*) n FROM attempts WHERE project=? GROUP BY status',(pid,))}}
    def set_agent(self,pid,role,instructions):
        if role not in ROLES or not instructions.strip() or len(instructions)>12000: raise ValueError('Instruções inválidas')
        with self.lock,self.db() as c:
            if pid in self.active: raise ValueError('Pause antes de editar')
            c.execute('UPDATE agents SET instructions=? WHERE project=? AND role=?',(instructions,pid,role))
    def start(self,pid):
        with self.lock,self.db() as c:
            p=c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
            if not p or p['done']>=p['target']: raise ValueError('Projeto inexistente ou meta atingida')
            if pid in self.active: raise ValueError('Projeto já ativo')
            self.active.add(pid); c.execute("UPDATE projects SET status='Na fila' WHERE id=?",(pid,)); self.pool.submit(self._run,pid)
    def pause(self,pid):
        with self.lock,self.db() as c:
            c.execute("UPDATE projects SET status='Pausando' WHERE id=? AND status IN ('Na fila','Executando')",(pid,))
    def _run(self,pid):
        try:
            while not self.closed:
                with self.db() as c:
                    p=dict(c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone())
                    if p['status']=='Pausando' or p['done']>=p['target']: break
                    c.execute("UPDATE projects SET status='Executando' WHERE id=?",(pid,))
                if not self.cycle(pid): break
            with self.db() as c: c.execute("UPDATE projects SET status=CASE WHEN done>=target THEN 'Concluído (texto)' WHEN status='Bloqueado' THEN status ELSE 'Pausado' END WHERE id=?",(pid,))
        finally:
            with self.lock: self.active.discard(pid)
    def _answer(self,p,aid,role,context,used=None):
        # Different provider for review where configured; local-only never transmits externally.
        order={'Planejador':['ollama','openai','gemini'],'Especialista':['openai','gemini','ollama'],'Revisor':['gemini','openai','ollama']}[role]
        if used: order=sorted(order,key=lambda x:x==used)
        if not p['remote']: order=['ollama']
        with self.db() as c: instr=c.execute('SELECT instructions FROM agents WHERE project=? AND role=?',(p['id'],role)).fetchone()[0]
        failures=[]
        for provider in order:
            if not self.providers.available(provider): continue
            t=time.monotonic()
            try: out=self.providers.call(provider,ROLES[role]+'\nEspecialização: '+instr,context)
            except ProviderError as e: failures.append(f'{provider}: {e}'); continue
            with self.db() as c: c.execute('INSERT INTO messages(project,attempt,role,provider,model,content,created,duration) VALUES(?,?,?,?,?,?,?,?)',(p['id'],aid,role,provider,self.providers.models[provider],out,time.time(),time.monotonic()-t))
            return out,provider
        raise ProviderError('; '.join(failures) or 'Nenhum motor autorizado e configurado')
    def cycle(self,pid):
        with self.db() as c:
            p=dict(c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()); n=p['done']+1
            if n>p['target']: return False
            aid=c.execute("INSERT INTO attempts(project,cycle,status,started) VALUES(?,?,'Executando',?)",(pid,n,time.time())).lastrowid
            previous=c.execute("SELECT reason FROM attempts WHERE project=? AND id<>? ORDER BY id DESC LIMIT 1",(pid,aid)).fetchone()
        base=f'Objetivo: {p["goal"]}\nCiclo {n} de {p["target"]}.\nMemória anterior: {p["summary"] or "inicial"}\nÚltima auditoria: {previous[0] if previous else "nenhuma"}'
        try:
            plan,_=self._answer(p,aid,'Planejador',base)
            work,provider=self._answer(p,aid,'Especialista',base+'\nPlano:\n'+plan)
            review,_=self._answer(p,aid,'Revisor',base+'\nPlano:\n'+plan+'\nContribuição:\n'+work,provider)
            clean=re.sub(r'^```(?:json)?\s*|\s*```$','',review.strip()); verdict=json.loads(clean)
            if not isinstance(verdict,dict) or type(verdict.get('accepted')) is not bool or any(not isinstance(verdict.get(k),str) or not verdict[k].strip() for k in ('reason','next','summary')): raise ValueError('Parecer incompleto')
            digest=hashlib.sha256(work.encode()).hexdigest()
            with self.db() as c:
                duplicate=c.execute("SELECT 1 FROM attempts WHERE project=? AND status='Validado' AND digest=?",(pid,digest)).fetchone()
                ok=verdict['accepted'] and not duplicate
                reason='Contribuição idêntica a anterior' if duplicate else verdict['reason']
                c.execute('UPDATE attempts SET status=?,finished=?,reason=?,digest=? WHERE id=?',('Validado' if ok else 'Rejeitado',time.time(),reason,digest,aid))
                if ok: c.execute('UPDATE projects SET done=done+1,summary=? WHERE id=?',((verdict['summary']+'\nPróximo foco: '+verdict['next'])[:10000],pid))
                else: c.execute("UPDATE projects SET status='Bloqueado' WHERE id=?",(pid,))
            return ok
        except Exception as e:
            reason=str(e) if isinstance(e,ProviderError) else 'Resposta de revisão inválida ou erro interno: '+type(e).__name__
            with self.db() as c:
                c.execute("UPDATE attempts SET status='Falhou',finished=?,reason=? WHERE id=?",(time.time(),reason,aid)); c.execute("UPDATE projects SET status='Bloqueado' WHERE id=?",(pid,))
            return False
    def export(self,pid):
        with self.db() as c:
            p=c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
            if not p: raise ValueError('Projeto inexistente')
            lines=[f'# {p["name"]} — relatório de execução',f'Objetivo: {p["goal"]}',f'Ciclos textuais aceitos: {p["done"]}/{p["target"]}',f'Estado: {p["status"]}', 'A aceitação por IA não certifica testes, implementação ou veracidade factual.']
            for a in c.execute('SELECT * FROM attempts WHERE project=? ORDER BY id',(pid,)):
                lines += [f'## Ciclo {a["cycle"]} | tentativa {a["id"]} | {a["status"]}',a['reason'] or '',f'SHA-256 da contribuição: {a["digest"] or "—"}']
                for m in c.execute('SELECT * FROM messages WHERE attempt=? ORDER BY id',(a['id'],)): lines += [f'### {m["role"]} — {m["provider"]}/{m["model"]}',m['content']]
            return '\n\n'.join(lines)
