"""Consistent private SQLite backups. No restore or credential export."""
import hashlib, os, sqlite3, tempfile, uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

def create_backup(engine, destination):
    root=Path(destination)
    root.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    final=root/('infinity-'+stamp+'-'+uuid.uuid4().hex[:8]+'.sqlite3')
    with tempfile.TemporaryDirectory(prefix='.backup-',dir=root) as temp:
        staged=Path(temp)/'snapshot.sqlite3'
        # Engine's transaction gate excludes concurrent writes by this instance.
        # SQLite backup obtains a consistent snapshot; never copy a live DB file.
        with engine.db() as source, closing(sqlite3.connect(staged,timeout=15)) as target:
            source.backup(target,pages=128,sleep=.05)
            target.commit()
            if target.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
                raise ValueError('Integridade do backup inválida')
            if target.execute('PRAGMA foreign_key_check').fetchone():
                raise ValueError('Referências inconsistentes no backup')
            projects=target.execute('SELECT count(*) FROM projects').fetchone()[0]
        sha=hashlib.sha256()
        with staged.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''): sha.update(chunk)
        size=staged.stat().st_size
        os.replace(staged,final)
    return {'path':str(final),'bytes':size,'sha256':sha.hexdigest(),'projects':projects}
