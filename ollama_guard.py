"""Shared cooperative Ollama generation gate (BIM / Infinity).
Only callers using this module are serialized. Does not cancel server work.
"""
import os
import time
import errno
from pathlib import Path
from contextlib import contextmanager

class OllamaBusy(RuntimeError):
    pass

def gate_path():
    root=Path(os.environ['LOCALAPPDATA']) if os.environ.get('LOCALAPPDATA') else Path.home()/'.local'/'share'
    return root/'InfinityBIM'/'ollama-generation.lock'

def _try_lock(f):
    f.seek(0)
    try:
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        return True
    except OSError as e:
        if e.errno in (errno.EACCES,errno.EAGAIN,errno.EDEADLK) or getattr(e,'winerror',None) in (33,36):
            return False
        raise

def _unlock(f):
    f.seek(0)
    if os.name=='nt':
        import msvcrt
        msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
    else:
        import fcntl
        fcntl.flock(f.fileno(),fcntl.LOCK_UN)

@contextmanager
def generation_slot(timeout=30,path=None):
    """Yield seconds spent waiting; release OS lock even on exception."""
    path=Path(path) if path is not None else gate_path()
    path.parent.mkdir(parents=True,exist_ok=True)
    started=time.monotonic()
    with path.open('a+b') as f:
        if f.tell()==0:
            f.write(b'0'); f.flush()
        while not _try_lock(f):
            remaining=timeout-(time.monotonic()-started)
            if remaining<=0: raise OllamaBusy('Ollama ocupado por outra geração BIM/Infinity')
            time.sleep(min(.05,remaining))
        try:
            yield time.monotonic()-started
        finally:
            _unlock(f)
