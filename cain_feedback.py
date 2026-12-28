"""Bounded local preference memory for consultative CAIN schedules; no project/model data."""
import json, os, re, tempfile, threading
from pathlib import Path
_HEX=re.compile(r'^[0-9a-f]{64}$');_VERDICTS={'useful','not_useful'}
class CainFeedbackStore:
    MAX_SCOPES=128;MAX_ENTRIES=24;MAX_BYTES=1024*1024
    def __init__(self,path):self.path=Path(path);self.lock=threading.RLock()
    @staticmethod
    def hex(value):
        if not isinstance(value,str) or not _HEX.fullmatch(value):raise ValueError('Identificador de estratégia inválido')
        return value
    def _read(self):
        if not self.path.exists():return {'schema':1,'scopes':{}}
        try:
            if self.path.stat().st_size>self.MAX_BYTES:raise ValueError('Memória de estratégias acima do limite')
            data=json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(data,dict) or set(data)!={'schema','scopes'} or data['schema']!=1 or not isinstance(data['scopes'],dict) or len(data['scopes'])>self.MAX_SCOPES:raise ValueError('Memória de estratégias inválida')
            for scope,rows in data['scopes'].items():
                self.hex(scope)
                if not isinstance(rows,list) or len(rows)>self.MAX_ENTRIES:raise ValueError('Memória de estratégias inválida')
                seen=set()
                for row in rows:
                    if not isinstance(row,dict) or set(row)!={'signature','verdict'} or (not isinstance(row['verdict'],str) or row['verdict'] not in _VERDICTS) or self.hex(row['signature']) in seen:raise ValueError('Memória de estratégias inválida')
                    seen.add(row['signature'])
            return data
        except (OSError,TypeError,KeyError,ValueError) as e:raise ValueError('Memória de estratégias indisponível; não sobrescrita') from e
    def list(self,scope):
        scope=self.hex(scope)
        with self.lock:return self._read()['scopes'].get(scope,[])
    def record(self,scope,signature,verdict):
        scope=self.hex(scope);signature=self.hex(signature)
        if not isinstance(verdict,str) or verdict not in _VERDICTS:raise ValueError('Feedback de estratégia inválido')
        with self.lock:
            data=self._read();scopes=data['scopes'];rows=[r for r in scopes.pop(scope,[]) if r['signature']!=signature];rows.append({'signature':signature,'verdict':verdict});scopes[scope]=rows[-self.MAX_ENTRIES:]
            while len(scopes)>self.MAX_SCOPES:del scopes[next(iter(scopes))]
            raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode('utf-8')
            if len(raw)>self.MAX_BYTES:raise ValueError('Memória de estratégias cheia')
            self.path.parent.mkdir(parents=True,exist_ok=True);tmp=None
            try:
                with tempfile.NamedTemporaryFile(mode='wb',dir=self.path.parent,prefix='cain-feedback-',suffix='.tmp',delete=False) as f:
                    tmp=Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
                os.replace(tmp,self.path);tmp=None
            except OSError as e:raise ValueError('Não foi possível gravar preferência local') from e
            finally:
                if tmp is not None:
                    try:tmp.unlink()
                    except OSError:pass
            return scopes[scope]
