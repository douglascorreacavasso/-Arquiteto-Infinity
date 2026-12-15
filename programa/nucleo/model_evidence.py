"""Persistent, bounded evidence of text compatibility; never stores credentials or prompts."""
import sqlite3, threading, time
from contextlib import closing

POSITIVE_TTL=7*86400
MAX_RECORDS=10000

class ModelEvidence:
    def __init__(self,path=None):
        self.path=path
        self.lock=threading.RLock()
        self.records={}
        self.warning=''
        if path is not None:
            with closing(sqlite3.connect(path,timeout=15)) as c, c:
                c.execute("""CREATE TABLE IF NOT EXISTS model_evidence(
                    provider TEXT NOT NULL, scope TEXT NOT NULL, model TEXT NOT NULL,
                    source TEXT NOT NULL, eligible INTEGER NOT NULL CHECK(eligible IN (0,1)),
                    vision INTEGER NOT NULL CHECK(vision IN (0,1)), observed REAL NOT NULL,
                    PRIMARY KEY(provider,scope,model))""")
                c.execute("DELETE FROM model_evidence WHERE eligible=1 AND observed<?",(time.time()-POSITIVE_TTL,))
                for p,scope,m,source,ok,vision,observed in c.execute("SELECT provider,scope,model,source,eligible,vision,observed FROM model_evidence ORDER BY observed DESC LIMIT ?",(MAX_RECORDS,)):
                    if source in ('catalog','probe','rejection'):
                        self.records[(p,scope,m)]=(source,bool(ok),bool(vision),observed)

    def get(self,identity):
        with self.lock:
            record=self.records.get(identity)
            if record and record[1] and not 0<=time.time()-record[3]<=POSITIVE_TTL:
                return None
            return record

    def put(self,identity,source,eligible,vision=False):
        if source not in ('catalog','probe','rejection') or type(eligible) is not bool: raise ValueError('Evidência inválida')
        with self.lock:
            old=self.records.get(identity)
            # Catalog advertising text does not override a verified endpoint rejection.
            if old and old[0]=='rejection' and source=='catalog' and eligible: return
            # Do not overwrite known non-text catalog metadata with a probe.
            if old and old[0]=='catalog' and not old[1] and source=='probe': return
            now=time.time()
            record=(source,eligible,bool(vision),now)
            self.records[identity]=record
            if len(self.records)>MAX_RECORDS:
                oldest=min(self.records,key=lambda k:self.records[k][3])
                self.records.pop(oldest,None)
            if self.path is not None:
                try:
                    with closing(sqlite3.connect(self.path,timeout=15)) as c, c:
                        c.execute("""INSERT INTO model_evidence VALUES(?,?,?,?,?,?,?)
                            ON CONFLICT(provider,scope,model) DO UPDATE SET source=excluded.source,
                            eligible=excluded.eligible,vision=excluded.vision,observed=excluded.observed""",
                            (*identity,source,int(eligible),int(bool(vision)),now))
                        c.execute("""DELETE FROM model_evidence WHERE rowid IN
                            (SELECT rowid FROM model_evidence ORDER BY observed DESC LIMIT -1 OFFSET ?)""",(MAX_RECORDS,))
                    self.warning=''
                except sqlite3.Error:
                    # Keep the safety decision in memory even if disk is unavailable.
                    self.warning='Não foi possível gravar a evidência de modelos; proteção mantida nesta sessão.'
