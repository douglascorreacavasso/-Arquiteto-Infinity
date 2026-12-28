"""CI only, synthetic former-version database fixture. Never use production."""
import sqlite3, sys, time
from pathlib import Path
p=Path(sys.argv[1]).resolve(strict=True);assert 'infinity-cain-upgrade-profile' in p.parts;mode=sys.argv[2]
with sqlite3.connect(p) as c:
    if mode=='seed':
        cur=c.execute("INSERT INTO projects(name,goal,target,created) VALUES(?,?,?,?)",('QA upgrade fixture','Objetivo benigno sintético',4,time.time()));pid=cur.lastrowid
        for role in ['Planejador','Especialista','Revisor']:c.execute('INSERT INTO agents(project,role,instructions) VALUES(?,?,?)',(pid,role,'Fixture QA'))
    elif mode=='verify':
        rows=c.execute("SELECT id,name,goal,target,done FROM projects WHERE name='QA upgrade fixture'").fetchall();assert len(rows)==1 and rows[0][1:]==('QA upgrade fixture','Objetivo benigno sintético',4,0);assert {r[0] for r in c.execute('SELECT role FROM agents WHERE project=?',(rows[0][0],))}=={'Planejador','Especialista','Revisor'}
    else:raise ValueError('invalid mode')
    assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
print('Synthetic project preservation verified')
