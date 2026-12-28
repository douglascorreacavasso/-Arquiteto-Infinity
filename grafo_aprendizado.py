# -*- coding: utf-8 -*-
"""Grafo de aprendizado padrão dos programas do Douglas (stdlib, SQLite).

Nós são ESTADOS e AÇÕES. Cada uso registra uma transição estado --ação--> estado
com acerto ou erro. As arestas acumulam pesos de acerto e erro; a consulta sugere
as próximas ações pelo limite inferior de Wilson (prefere o que deu certo muitas
vezes ao que deu certo uma vez só). Exporta eventos no formato do MNEMOS
(project, task, schema_id, x, y, event_id, source).

Uso mínimo:
    g = GrafoAprendizado("dados/grafo.sqlite", projeto="CIS")
    g.registrar("tela_inicial", "abrir_imagem", "editor", sucesso=True)
    g.sugerir("tela_inicial")        # [{'acao': 'abrir_imagem', 'destino': 'editor', ...}]
    g.exportar_mnemos()              # lista de eventos para o MNEMOS
"""
import json
import math
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

VERSAO_ESQUEMA = 1
SCHEMA_MNEMOS = "grafo-transicao-v1"


def _agora():
    return datetime.now(timezone.utc).isoformat()


def wilson(acertos, total, z=1.96):
    """Limite inferior do intervalo de Wilson para a taxa de acerto (0 se não há dados)."""
    if total <= 0:
        return 0.0
    p = acertos / total
    den = 1 + z * z / total
    centro = p + z * z / (2 * total)
    margem = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return max(0.0, (centro - margem) / den)


class GrafoAprendizado:
    def __init__(self, caminho, projeto, tarefa="uso"):
        if not projeto or not isinstance(projeto, str):
            raise ValueError("projeto obrigatório")
        self.caminho = str(caminho)
        self.projeto = projeto
        self.tarefa = tarefa
        if self.caminho != ":memory:":
            Path(self.caminho).parent.mkdir(parents=True, exist_ok=True)
        self._trava = threading.Lock()
        self._con = sqlite3.connect(self.caminho, check_same_thread=False)
        try:
            self._con.execute("PRAGMA foreign_keys=ON")
            if self.caminho != ":memory:":
                self._con.execute("PRAGMA journal_mode=WAL")
            self._criar()
        except BaseException:
            self._con.close()  # release the handle when initialization fails, including corrupt DBs
            raise

    # ---------- esquema ----------
    def _criar(self):
        with self._trava, self._con:
            c = self._con
            c.execute("CREATE TABLE IF NOT EXISTS meta(chave TEXT PRIMARY KEY, valor TEXT)")
            c.execute("CREATE TABLE IF NOT EXISTS nos(nome TEXT NOT NULL, tipo TEXT NOT NULL CHECK(tipo IN ('estado','acao')),"
                      " criado TEXT NOT NULL, PRIMARY KEY(nome, tipo))")
            c.execute("CREATE TABLE IF NOT EXISTS arestas(origem TEXT NOT NULL, acao TEXT NOT NULL, destino TEXT NOT NULL,"
                      " acertos REAL NOT NULL DEFAULT 0, erros REAL NOT NULL DEFAULT 0, ultimo TEXT NOT NULL,"
                      " PRIMARY KEY(origem, acao, destino))")
            c.execute("CREATE TABLE IF NOT EXISTS eventos(id TEXT PRIMARY KEY, origem TEXT, acao TEXT, destino TEXT,"
                      " sucesso INTEGER NOT NULL, peso REAL NOT NULL, contexto TEXT, criado TEXT NOT NULL)")
            atual = c.execute("SELECT valor FROM meta WHERE chave='versao_esquema'").fetchone()
            if atual is None:
                c.execute("INSERT INTO meta VALUES('versao_esquema',?)", (str(VERSAO_ESQUEMA),))
            elif int(atual[0]) > VERSAO_ESQUEMA:
                raise RuntimeError(f"grafo criado por versão mais nova ({atual[0]})")

    # ---------- escrita ----------
    def registrar(self, origem, acao, destino, sucesso, peso=1.0, contexto=None, evento_id=None, quando=None):
        for nome, valor in (("origem", origem), ("acao", acao), ("destino", destino)):
            if not isinstance(valor, str) or not valor.strip():
                raise ValueError(f"{nome} precisa ser texto não vazio")
        peso = float(peso)
        if not math.isfinite(peso) or peso <= 0:
            raise ValueError("peso precisa ser positivo")
        evento_id = evento_id or uuid.uuid4().hex
        agora = quando or _agora()
        ctx = json.dumps(contexto, ensure_ascii=False, sort_keys=True) if contexto is not None else None
        with self._trava, self._con:
            c = self._con
            if c.execute("SELECT 1 FROM eventos WHERE id=?", (evento_id,)).fetchone():
                return evento_id  # idempotente: o mesmo evento não conta duas vezes
            for nome, tipo in ((origem, "estado"), (destino, "estado"), (acao, "acao")):
                c.execute("INSERT OR IGNORE INTO nos VALUES(?,?,?)", (nome, tipo, agora))
            c.execute("INSERT INTO arestas(origem,acao,destino,acertos,erros,ultimo) VALUES(?,?,?,?,?,?)"
                      " ON CONFLICT(origem,acao,destino) DO UPDATE SET acertos=acertos+excluded.acertos,"
                      " erros=erros+excluded.erros, ultimo=MAX(ultimo, excluded.ultimo)",
                      (origem, acao, destino, peso if sucesso else 0.0, 0.0 if sucesso else peso, agora))
            c.execute("INSERT INTO eventos VALUES(?,?,?,?,?,?,?,?)",
                      (evento_id, origem, acao, destino, 1 if sucesso else 0, peso, ctx, agora))
        return evento_id

    # ---------- consulta ----------
    def arestas(self, origem=None):
        sql = "SELECT origem,acao,destino,acertos,erros,ultimo FROM arestas"
        args = ()
        if origem is not None:
            sql += " WHERE origem=?"
            args = (origem,)
        with self._trava:
            linhas = self._con.execute(sql + " ORDER BY origem,acao,destino", args).fetchall()
        return [dict(origem=o, acao=a, destino=d, acertos=s, erros=e, ultimo=u) for o, a, d, s, e, u in linhas]

    def probabilidade(self, origem, acao):
        """Taxa de acerto suavizada (Laplace) de fazer `acao` a partir de `origem`."""
        s = e = 0.0
        for a in self.arestas(origem):
            if a["acao"] == acao:
                s += a["acertos"]
                e += a["erros"]
        return (s + 1) / (s + e + 2)

    def sugerir(self, origem, limite=3, minimo=0.0):
        por_acao = {}
        for a in self.arestas(origem):
            item = por_acao.setdefault(a["acao"], {"acao": a["acao"], "acertos": 0.0, "erros": 0.0, "destinos": {}})
            item["acertos"] += a["acertos"]
            item["erros"] += a["erros"]
            item["destinos"][a["destino"]] = item["destinos"].get(a["destino"], 0.0) + a["acertos"]
        saida = []
        for item in por_acao.values():
            total = item["acertos"] + item["erros"]
            nota = wilson(item["acertos"], total)
            if nota < minimo:
                continue
            destino = max(item["destinos"].items(), key=lambda kv: (kv[1], kv[0]))[0]
            saida.append({"acao": item["acao"], "destino": destino, "nota": round(nota, 6),
                          "acertos": item["acertos"], "erros": item["erros"]})
        saida.sort(key=lambda x: (-x["nota"], -x["acertos"], x["acao"]))
        return saida[:limite]

    def estatisticas(self):
        with self._trava:
            c = self._con
            return {"estados": c.execute("SELECT COUNT(*) FROM nos WHERE tipo='estado'").fetchone()[0],
                    "acoes": c.execute("SELECT COUNT(*) FROM nos WHERE tipo='acao'").fetchone()[0],
                    "arestas": c.execute("SELECT COUNT(*) FROM arestas").fetchone()[0],
                    "eventos": c.execute("SELECT COUNT(*) FROM eventos").fetchone()[0]}

    # ---------- exportação ----------
    def exportar_mnemos(self, desde=None):
        """Eventos para o MNEMOS: `python -m mnemos importar-grafo arquivo.json` (mnemos/grafo.py)."""
        sql = "SELECT id,origem,acao,destino,sucesso,peso,contexto,criado FROM eventos"
        args = ()
        if desde:
            sql += " WHERE criado>?"
            args = (desde,)
        with self._trava:
            linhas = self._con.execute(sql + " ORDER BY criado,id", args).fetchall()
        eventos = []
        for i, o, a, d, s, p, ctx, criado in linhas:
            x = {"origem": o, "acao": a, "destino": d, "peso": p}
            if ctx:
                x["contexto"] = json.loads(ctx)
            eventos.append({"project": self.projeto, "task": self.tarefa, "schema_id": SCHEMA_MNEMOS,
                            "x": x, "y": bool(s), "event_id": i, "source": "grafo-aprendizado", "created": criado})
        return eventos

    def exportar_json(self):
        return {"formato": "grafo-aprendizado", "versao": VERSAO_ESQUEMA, "projeto": self.projeto,
                "tarefa": self.tarefa, "arestas": self.arestas(), "eventos": self.exportar_mnemos()}

    def importar_json(self, dados):
        if dados.get("formato") != "grafo-aprendizado":
            raise ValueError("formato desconhecido")
        n = 0
        for ev in dados.get("eventos", []):
            x = ev["x"]
            antes = self.estatisticas()["eventos"]
            self.registrar(x["origem"], x["acao"], x["destino"], bool(ev["y"]), x.get("peso", 1.0),
                           x.get("contexto"), ev["event_id"], ev.get("created"))
            n += self.estatisticas()["eventos"] - antes
        return n

    def fechar(self):
        with self._trava:
            self._con.close()
