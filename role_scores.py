# -*- coding: utf-8 -*-
"""Gerente de modelos por papel (v0.30.0).

Aprende, a partir do histórico real de chamadas e de um pré-teste curto, qual
modelo serve melhor para cada papel da equipe. Cada nota vem acompanhada do
motivo em português, para a interface explicar a escolha.

Sinais usados (por papel e modelo, em todos os projetos deste computador):
- respondeu x falhou (timeout, erro HTTP, servidor indisponível);
- resposta vazia, JSON de parecer inválido e resposta curta demais contam como
  falha de qualidade, mesmo que a chamada tenha "respondido";
- contribuições que entraram em ciclos aceitos (Validado) contam a favor;
- tempo médio das respostas boas;
- pré-teste (análise em português e parecer em JSON) para modelos sem histórico.
"""
import json
import time

ROLE_KIND = {'Planejador': 'analise', 'Revisor': 'revisao'}
KIND_LABEL = {'analise': 'análise em português', 'revisao': 'parecer em JSON'}
MIN_USEFUL_CHARS = 200
EXCLUDE_AFTER = 3          # chamadas no papel antes de poder excluir
EXCLUDE_BELOW = 0.34       # confiabilidade mínima para continuar na escala
HISTORY_LIMIT = 40         # chamadas mais recentes por papel e modelo

SCHEMA = """CREATE TABLE IF NOT EXISTS model_pretests(
    id INTEGER PRIMARY KEY, provider TEXT NOT NULL, model TEXT NOT NULL,
    kind TEXT NOT NULL, ok INTEGER NOT NULL, seconds REAL, chars INTEGER,
    detail TEXT, created REAL NOT NULL)"""

PRETEST_PROMPTS = {
    'analise': (
        'Você é um analista técnico. Responda em português do Brasil.',
        'Liste 5 passos concretos e numerados para adicionar suporte a vídeos '
        'HLS (.m3u8) em um programa Python que já baixa arquivos MP4 por HTTP. '
        'Cada passo deve citar o que muda no código.'),
    'revisao': (
        'Responda somente JSON com accepted (boolean), reason (texto), next (texto) '
        'e summary (texto curto). Nenhum texto fora do JSON.',
        'Avalie esta contribuição: "Usar ffmpeg -i lista.m3u8 -c copy saida.mp4 para '
        'juntar os segmentos." Ela resolve a tarefa de converter HLS em MP4?'),
}


def role_kind(role):
    return ROLE_KIND.get(role, 'analise')


def ensure_schema(c):
    c.execute(SCHEMA)


def _quality_failure(error):
    text = (error or '').lower()
    return any(k in text for k in ('resposta vazia', 'parecer inválido', 'json'))


def _timeout(error):
    return 'tempo de espera' in (error or '').lower()


def role_stats(c, role, provider='ollama'):
    """Estatística por modelo para um papel, a partir de provider_calls."""
    rows = c.execute(
        """SELECT pc.model, pc.status, pc.started, pc.finished, pc.error,
                  a.status AS attempt_status, length(m.content) AS chars
             FROM provider_calls pc
             JOIN attempts a ON a.id = pc.attempt
             LEFT JOIN messages m ON m.id = pc.message
            WHERE pc.role = ? AND pc.provider = ?
              AND pc.status IN ('Respondido', 'Falhou')
              AND a.status <> 'Executando'
            ORDER BY pc.id DESC""", (role, provider)).fetchall()
    stats = {}
    for r in rows:
        s = stats.setdefault(r['model'], {'calls': 0, 'good': 0, 'quality_fail': 0, 'timeouts': 0,
                                          'errors': 0, 'short': 0, 'accepted': 0, 'seconds': []})
        if s['calls'] >= HISTORY_LIMIT:
            continue
        s['calls'] += 1
        if r['status'] == 'Respondido':
            chars = r['chars'] or 0
            if role_kind(role) == 'analise' and chars < MIN_USEFUL_CHARS:
                s['short'] += 1
            else:
                s['good'] += 1
                if r['finished'] and r['started']:
                    s['seconds'].append(max(0.0, r['finished'] - r['started']))
                if r['attempt_status'] == 'Validado':
                    s['accepted'] += 1
        elif _quality_failure(r['error']):
            s['quality_fail'] += 1
        elif _timeout(r['error']):
            s['timeouts'] += 1
        else:
            s['errors'] += 1
    for s in stats.values():
        secs = s.pop('seconds')
        s['avg_seconds'] = round(sum(secs) / len(secs), 1) if secs else None
    return stats


def pretest_results(c, provider='ollama'):
    ensure_schema(c)
    out = {}
    for r in c.execute("""SELECT model, kind, ok, seconds, chars, detail, created FROM model_pretests
                           WHERE provider = ? ORDER BY id""", (provider,)):
        out.setdefault(r['model'], {})[r['kind']] = dict(r)
    return out


def score_model(role, stats, pretest):
    """Nota 0..100, situação e motivo para um modelo num papel."""
    kind = role_kind(role)
    pre = (pretest or {}).get(kind)
    if not stats or not stats.get('calls'):
        if pre is None:
            return 35.0, 'sem dados', 'Ainda não usado neste papel nem pré-testado.'
        if not pre['ok']:
            return 5.0, 'excluído', f"Pré-teste de {KIND_LABEL[kind]} falhou: {pre['detail'] or 'sem detalhe'}."
        secs = pre['seconds'] or 60
        speed = 1 / (1 + secs / 45)
        return round(40 + 30 * speed, 1), 'pré-testado', (
            f"Sem histórico neste papel; pré-teste de {KIND_LABEL[kind]} ok em {secs:.0f} s.")
    n = stats['calls']
    good = stats['good']
    bad_quality = stats['quality_fail'] + stats['short']
    reliability = (good + 1) / (n + 2)
    acceptance = (stats['accepted'] + 1) / (good + 2)
    avg = stats['avg_seconds'] or 120
    speed = 1 / (1 + avg / 45)
    score = round(100 * (0.55 * reliability + 0.25 * acceptance + 0.20 * speed), 1)
    parts = [f"{good}/{n} respostas úteis como {role}"]
    if stats['avg_seconds'] is not None:
        parts.append(f"{stats['avg_seconds']:.0f} s em média")
    if stats['accepted']:
        parts.append(f"{stats['accepted']} em ciclos aceitos")
    if bad_quality:
        parts.append(f"{bad_quality} vazias, curtas ou JSON inválido")
    if stats['timeouts']:
        parts.append(f"{stats['timeouts']} timeouts")
    if stats['errors']:
        parts.append(f"{stats['errors']} erros")
    status = 'excluído' if n >= EXCLUDE_AFTER and reliability < EXCLUDE_BELOW else 'histórico'
    reason = '; '.join(parts) + '.'
    if status == 'excluído':
        reason += ' Fica no fim da fila: falhou demais neste papel.'
    return score, status, reason


def rank_role(c, role, models, provider='ollama', profiles=None, blocked=None):
    """Lista ordenada (melhor primeiro) de modelos para o papel, com motivo."""
    stats = role_stats(c, role, provider)
    pretests = pretest_results(c, provider)
    profiles = profiles or {}
    ranked = []
    blocked = blocked or {}
    for model in models:
        if model in blocked:
            ranked.append({'model': model, 'score': 0.0, 'status': 'excluído',
                           'reason': blocked[model], 'stats': stats.get(model)})
            continue
        score, status, reason = score_model(role, stats.get(model), pretests.get(model))
        weight = (profiles.get(model) or {}).get('weight')
        if status == 'sem dados' and weight in ('Pesado', 'Muito pesado'):
            score -= 20
            reason += f' Modelo {weight.lower()}: tende a estourar 120 s.'
        ranked.append({'model': model, 'score': round(score, 1), 'status': status,
                       'reason': reason, 'stats': stats.get(model)})
    order = {'histórico': 0, 'pré-testado': 0, 'sem dados': 1, 'excluído': 2}
    ranked.sort(key=lambda x: (order[x['status']], -x['score']))
    return ranked


def record_pretest(c, model, kind, ok, seconds, chars, detail, provider='ollama'):
    ensure_schema(c)
    c.execute("""INSERT INTO model_pretests(provider, model, kind, ok, seconds, chars, detail, created)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
              (provider, model, kind, int(bool(ok)), seconds, chars, (detail or '')[:300], time.time()))


def evaluate_pretest(kind, text, parse_review):
    """Decide se a resposta do pré-teste é útil. Retorna (ok, detalhe)."""
    text = (text or '').strip()
    if not text:
        return False, 'resposta vazia'
    if kind == 'revisao':
        try:
            parse_review(text)
            return True, 'JSON válido'
        except Exception as e:  # parecer inválido
            return False, f'JSON inválido ({type(e).__name__})'
    if len(text) < MIN_USEFUL_CHARS:
        return False, f'resposta curta ({len(text)} caracteres)'
    return True, f'{len(text)} caracteres'


def assignment_summary(ranked):
    best = next((x for x in ranked if x['status'] != 'excluído'), None)
    return best


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False)
