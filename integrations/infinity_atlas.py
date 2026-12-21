"""Arquiteto Infinity -> ATLAS loopback scheduling bridge (stdlib only)."""
import argparse, hashlib, json, os, math, tempfile
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('Redirecionamento proibido')

def plan(source, token, port=8765):
    if len(token)<24 or type(port)!=int or not 1<=port<=65535:raise ValueError('Token/porta inválidos')
    if source.get('schema')!='infinity-atlas/1':raise ValueError('Contrato desconhecido')
    agents=source['agents']; tasks=source['tasks']; ids=[t['id'] for t in tasks]
    if not 1<=len(agents)<=20 or not 1<=len(tasks)<=60 or any(not isinstance(i,str) or not i.strip() for i in agents+ids) or len(set(agents))!=len(agents) or len(set(ids))!=len(ids):raise ValueError('IDs/capacidades inválidos')
    rows=[]
    for t in tasks:
        allowed=t.get('eligible_agents',agents)
        if not isinstance(allowed,list) or not allowed or not set(allowed)<=set(agents):raise ValueError('Agentes elegíveis inválidos')
        row={k:t[k] for k in ('id','duration','after','release','deadline') if k in t};row['eligible_workers']=[agents.index(a) for a in allowed];rows.append(row)
    p=dict(schema_version='1.0',kind='schedule',backend='auto',workers=len(agents),horizon=source['horizon'],time_limit=10,tasks=rows)
    data=json.dumps(p,ensure_ascii=False,allow_nan=False).encode();hash_expected=hashlib.sha256(json.dumps(p,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
    req=Request(f'http://127.0.0.1:{port}/v1/solve',data=data,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=40) as response:
        raw=response.read(2_000_001)
        if len(raw)>2_000_000:raise ValueError('Resposta excessiva')
        result=json.loads(raw)
    if result.get('problem_hash')!=hash_expected or result.get('verified') is not True or result.get('status') not in ('OPTIMAL','FEASIBLE'):raise ValueError('ATLAS não devolveu plano verificável')
    sol=result['solution'];by={s['id']:s for s in sol}
    if len(sol)!=len(ids) or set(by)!=set(ids):raise ValueError('Tarefas incompletas')
    for t in rows:
        s=by[t['id']];w=s['worker'];a=s['start'];b=s['end']
        if type(w)!=int or w not in t['eligible_workers'] or type(a)!=int or type(b)!=int or a<t.get('release',0) or b-a!=t['duration'] or b>min(t.get('deadline',source['horizon']),source['horizon']) or any(by[d]['end']>a for d in t.get('after',[])):raise ValueError('Plano viola restrição')
    for i,a in enumerate(sol):
        for b in sol[i+1:]:
            if a['worker']==b['worker'] and max(a['start'],b['start'])<min(a['end'],b['end']):raise ValueError('Sobreposição no agente')
    if max(x['end'] for x in sol)!=result['objective']:raise ValueError('Objetivo divergente')
    return {'schema':'infinity-atlas-result/1','atlas_version':result['version'],'problem_hash':hash_expected,'algorithm':result['algorithm'],'status':result['status'],'makespan':result['objective'],'validated_by_bridge':True,'assignments':[{'task':x['id'],'agent':agents[x['worker']],'start':x['start'],'end':x['end']} for x in sol]}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('input');ap.add_argument('output');ap.add_argument('--port',type=int,default=8765);a=ap.parse_args()
    source=Path(a.input);target=Path(a.output)
    if source.resolve()==target.resolve():raise ValueError('Entrada e saída devem ser distintas')
    if source.stat().st_size>1_000_000:raise ValueError('Entrada excessiva')
    result=plan(json.loads(source.read_text(encoding='utf-8-sig')),os.environ.get('ATLAS_TOKEN',''),a.port)
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=target.parent,delete=False) as f:
        tmp=Path(f.name);json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    try:os.replace(tmp,target)
    finally:tmp.unlink(missing_ok=True)

if __name__=='__main__':main()
