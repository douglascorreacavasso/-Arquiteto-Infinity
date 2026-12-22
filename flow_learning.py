"""Read-only shadow ranking from native Infinity routing/feedback evidence."""
from collections import defaultdict
import role_scores as rs

CONTEXTS={"com_feedback","sem_feedback"}
ROLES={"Planejador","Especialista","Revisor"}
MIN_PROJECTS=2
MIN_CASES=4
HISTORY_LIMIT=6000
PRIOR=6
MAX_SHIFT=18.0
SCHEMA="infinity-flow-shadow/1"

def recomendar(c,pid,role,context,models,profiles=None,blocked=None):
    """No provider calls. The observed context is presence of linked feedback,
    not evidence that a user accepted the answer or that feedback caused an outcome.
    """
    if role not in ROLES or context not in CONTEXTS:raise ValueError("Papel ou contexto inválido")
    if not c.execute("SELECT 1 FROM projects WHERE id=?",(pid,)).fetchone():raise ValueError("Projeto inexistente")
    models=list(dict.fromkeys(models))
    if len(models)>30:raise ValueError("Catálogo acima do limite do laboratório")
    base=rs.rank_role(c,role,models,"ollama",profiles,blocked)
    # A separate same-project exclusion is mandatory for the contextual learner.
    # One latest call per attempt/role/model prevents repeated retries changing evidence weight.
    rows=c.execute("""WITH hist AS (
        SELECT pc.model, pc.project, pc.status, pc.attempt, a.status AS outcome,
            length(m.content) AS chars, EXISTS (
              SELECT 1 FROM attempt_feedback af JOIN user_feedback f ON f.id=af.feedback
              WHERE af.attempt=a.id AND f.project=a.project
            ) AS has_feedback, pc.id
        FROM provider_calls pc JOIN attempts a ON a.id=pc.attempt AND a.project=pc.project
        LEFT JOIN messages m ON m.id=pc.message
        WHERE pc.project<>? AND pc.provider='ollama' AND pc.role=?
        AND pc.status IN ('Falhou','Respondido') AND a.status IN ('Validado','Reprovado','Rejeitado','Falhou')
        ORDER BY pc.id DESC LIMIT ?)
        SELECT * FROM hist""",(pid,role,HISTORY_LIMIT)).fetchall()
    stats=defaultdict(lambda:{"projects":set(),"cases":0,"accepted":0})
    seen=set()
    for r in rows:
        key=(r["project"],r["attempt"],r["model"])
        if key in seen or bool(r["has_feedback"])!=(context=="com_feedback") or r["model"] not in models:continue
        seen.add(key)
        st=stats[r["model"]]
        st["projects"].add(r["project"]);st["cases"]+=1
        useful=r["status"]=="Respondido" and ((r["chars"] or 0)>=rs.MIN_USEFUL_CHARS if rs.role_kind(role)=="analise" else (r["chars"] or 0)>0)
        if useful and r["outcome"]=="Validado":st["accepted"]+=1
    out=[]
    for x in base:
        st=stats[x["model"]];n=st["cases"];proj=len(st["projects"])
        supported=proj>=MIN_PROJECTS and n>=MIN_CASES and x["status"]=="histórico"
        prior=min(1,max(0,x["score"]/100))
        posterior=(st["accepted"]+PRIOR*prior)/(n+PRIOR)
        shift=max(-MAX_SHIFT,min(MAX_SHIFT,(posterior-prior)*100)) if supported else 0
        out.append(dict(modelo=x["model"],status=x["status"],base=x["score"],
           contextual=round(x["score"]+shift,2),ajuste=round(shift,2),casos=n,projetos=proj,
           ciclos_validados_uteis=st["accepted"],evidencia_suficiente=supported))
    # The prior/native exclusion and pretest categories cannot be bypassed.
    order={'histórico':0,'pré-testado':0,'sem dados':1,'excluído':2}
    out.sort(key=lambda x:(order[x["status"]],-x["contextual"]))
    return {"schema":SCHEMA,"papel":role,"contexto":context,"baseline":[x["model"] for x in base],
            "candidatos":out,"nao_aplicado":True,
            "escopo":"sugestão local; sem causalidade, checagem de recursos ou alteração da fila"}
