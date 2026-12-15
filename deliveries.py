"""Exportação local de contribuições aceitas, sem novas chamadas de IA."""
import hashlib
import html
import json
import os
import tempfile
import uuid
import zipfile
from pathlib import Path
from datetime import datetime, timezone

def sha_file(path):
    digest=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            digest.update(chunk)
    return digest.hexdigest()

def create_delivery(engine,pid,destination):
    """Snapshot consistente. Nenhum texto do modelo é executado como código."""
    root=Path(destination)
    root.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='infinity-',dir=root) as tmp:
        work=Path(tmp)
        report=work/'entrega.html'
        records=work/'ciclos.jsonl'
        with engine.db() as c:
            c.execute('BEGIN')
            p=c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
            if p is None: raise ValueError('Projeto inexistente')
            if not p['done']: raise ValueError('Nenhum ciclo aceito para exportar')
            count=0
            pending=c.execute("""SELECT count(*) FROM user_feedback f WHERE f.project=? AND ((f.max_cycle>0 AND f.resolved_cycle=0) OR NOT EXISTS(SELECT 1 FROM attempt_feedback af JOIN attempts a ON a.id=af.attempt WHERE af.feedback=f.id AND a.status='Validado'))""",(pid,)).fetchone()[0]
            current_revision=p['goal_revision']
            current_accepted=c.execute("SELECT count(*) FROM attempts WHERE project=? AND goal_revision=? AND status='Validado'",(pid,current_revision)).fetchone()[0]
            esc=html.escape
            with report.open('w',encoding='utf-8') as h, records.open('w',encoding='utf-8') as j:
                h.write('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><title>Arquiteto Infinity — Entrega</title><style>body{font:16px/1.6 system-ui,sans-serif;max-width:900px;margin:40px auto;padding:0 24px;color:#183047}h1,h2{color:#075c78}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;background:#f1f6f9;padding:12px;border-radius:8px}small{color:#526777}@media print{body{margin:0}h2,h3{break-after:avoid}}</style>')
                h.write('<h1>∞ Arquiteto Infinity — '+esc(p['name'])+'</h1><p><strong>Objetivo:</strong> '+esc(p['goal'])+'</p>')
                if p['repo_url']: h.write('<p><strong>Repositório:</strong> '+esc(p['repo_url'])+'</p>')
                h.write(f'<p>Ciclos textuais aceitos: {p["done"]}/{p["target"]}. '+('Meta de contagem atingida.' if p['done']==p['target'] else 'Entrega parcial.')+'</p>')
                h.write(f'<p>Revisão atual do objetivo: {current_revision}. Aceitos nesta revisão: {current_accepted}; em revisões anteriores: {p["done"]-current_accepted}.</p>')
                if not current_accepted: h.write('<p><strong>Atenção:</strong> nenhum resultado aceito para o objetivo atual. As contribuições seguintes pertencem a revisões anteriores.</p>')
                h.write(f'<p>Orientações adicionais ainda pendentes: {pending}.</p>')
                h.write('<p>Contribuições revisadas por IA; não certificam veracidade, execução de código ou testes externos. Os textos são apresentados literalmente, sem execução de instruções.</p>')
                revisions=c.execute('SELECT revision,goal FROM goal_revisions WHERE project=? ORDER BY revision',(pid,)).fetchall()
                if revisions:
                    h.write('<h2>Histórico de objetivos</h2>')
                    for rev in revisions: h.write(f'<h3>Revisão {rev["revision"]}</h3><pre>'+esc(rev['goal'])+'</pre>')
                for a in c.execute("SELECT * FROM attempts WHERE project=? AND status='Validado' ORDER BY cycle",(pid,)):
                    count+=1
                    if a['cycle']!=count: raise ValueError('Lacuna na sequência de ciclos aceitos')
                    messages=[dict(m) for m in c.execute('SELECT role,provider,model,content,reused_from FROM messages WHERE project=? AND attempt=? ORDER BY id',(pid,a['id']))]
                    for m in messages:
                        if m['reused_from']:
                            source=c.execute("""SELECT m.role,m.provider,m.model,m.content FROM messages m JOIN provider_calls pc ON pc.message=m.id
                                WHERE m.id=? AND m.project=? AND m.reused_from IS NULL AND pc.project=m.project AND pc.attempt=m.attempt AND pc.status='Respondido'""",(m['reused_from'],pid)).fetchone()
                            if not source or any(source[k]!=m[k] for k in ('role','provider','model','content')): raise ValueError('Origem do checkpoint divergente no ciclo '+str(count))
                    contributions=[m for m in messages if m['role'] not in ('Planejador','Revisor')]
                    if not contributions or contributions[0]['role']!='Especialista' or not any(m['role']=='Revisor' for m in messages):
                        raise ValueError('Evidência textual incompleta no ciclo '+str(count))
                    combined='\n\n'.join(m['content'] if i==0 else m['role']+':\n'+m['content'] for i,m in enumerate(contributions))
                    if hashlib.sha256(combined.encode()).hexdigest()!=a['digest']:
                        raise ValueError('Hash de contribuição divergente no ciclo '+str(count))
                    record={'cycle':count,'attempt_id':a['id'],'goal_revision':a['goal_revision'],'contribution_sha256':a['digest'],'review_reason':a['reason'],'messages':messages}
                    if a['source_snapshot_id']:
                        meta=engine._snapshot_metadata(c.execute('SELECT * FROM source_snapshots WHERE id=? AND project=?',(a['source_snapshot_id'],pid)).fetchone())
                        if not meta: raise ValueError('Captura Git ausente no ciclo '+str(count))
                        record['source_snapshot']=meta
                    j.write(json.dumps(record,ensure_ascii=False)+'\n')
                    h.write(f'<section><h2>Ciclo {count}</h2><small>Revisão do objetivo: {a["goal_revision"]} | SHA-256: '+esc(a['digest'])+'</small><p>Parecer: '+esc(a['reason'] or '')+'</p>')
                    if record.get('source_snapshot'):
                        meta=record['source_snapshot']; h.write('<p>Captura Git: '+esc(meta['commit'])+' | '+esc(meta['digest'])+'</p><pre>'+esc(', '.join(f['path'] for f in meta['files']))+'</pre>')
                    for m in contributions:
                        h.write('<h3>'+esc(m['role'])+'</h3><small>'+esc(m['provider']+'/'+m['model']+(f' | Reaproveitada da mensagem {m["reused_from"]}' if m['reused_from'] else ''))+'</small><pre>'+esc(m['content'])+'</pre>')
                    if a['user_report']: h.write('<h3>Resposta destinada ao usuário</h3><pre>'+esc(a['user_report'])+'</pre>')
                    h.write('</section>')
                h.write('<h2>Orientações do usuário</h2>')
                for f in c.execute('SELECT id,body,image_name,image_sha,resolved_cycle FROM user_feedback WHERE project=? ORDER BY id',(pid,)):
                    h.write('<pre>'+esc(f"Pedido {f['id']}: {f['body']} | Anexo: {f['image_name']} | SHA-256: {f['image_sha']} | Revisão: {f['resolved_cycle'] or 'não confirmada'}")+'</pre>')
                h.write('<h2>Memória de continuidade</h2><pre>'+esc(p['summary'] or '')+'</pre></html>')
            if count!=p['done']: raise ValueError('Contador divergente do histórico aceito')
            manifest={'format_version':1,'project_id':pid,'project':p['name'],'repo_url':p['repo_url'],'generated_utc':datetime.now(timezone.utc).isoformat(),'accepted_cycles':count,'target_cycles':p['target'],'target_reached':count==p['target'],'pending_feedback':pending,'review_complete':count==p['target'] and not pending and current_accepted>0,'goal_revision':current_revision,'accepted_current_revision':current_accepted,'accepted_previous_revisions':count-current_accepted,'validation':'textual_review_and_contribution_hash','files':{x.name:{'sha256':sha_file(x),'bytes':x.stat().st_size} for x in (report,records)}}
        (work/'manifesto.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
        archive=work/'delivery.zip'
        with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,allowZip64=True) as z:
            for name in ('entrega.html','ciclos.jsonl','manifesto.json'):
                z.write(work/name,name)
        target=root/f'projeto-{pid}-ciclos-{count}-{uuid.uuid4().hex}.zip'
        os.replace(archive,target)
    return {'path':str(target),'accepted_cycles':count,'target_cycles':manifest['target_cycles'],'target_reached':manifest['target_reached'],'pending_feedback':pending,'review_complete':manifest['review_complete'],'goal_revision':current_revision,'accepted_current_revision':current_accepted,'accepted_previous_revisions':count-current_accepted,'sha256':sha_file(target)}
