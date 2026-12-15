import tempfile, time, threading, unittest, json, os
from pathlib import Path
from engine import Engine

class Fixture:
    models={'ollama':'fixture'}
    def __init__(self): self.n=0
    def available(self,p): return p=='ollama'
    def call(self,p,system,prompt):
        self.n+=1
        if 'Responda somente JSON' in system:
            return json.dumps({'accepted':True,'reason':'Fixture','next':'Próximo','summary':'Resumo'})
        return 'Contribuição '+str(self.n)

class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.e=Engine(Path(self.tmp.name)/'queue.sqlite',Fixture())
        self.release=threading.Event()
    def tearDown(self):
        self.e.closed=True; self.release.set()
        self.e.pool.shutdown(wait=True); self.tmp.cleanup()
    def create(self,n,target=1):
        return self.e.create('Projeto '+str(n),'Objetivo '+str(n),target)
    def wait(self,predicate,timeout=20):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if predicate(): return
            time.sleep(.02)
        self.fail('Tempo esgotado aguardando fila: '+repr(self.e.queue_status()))
    def hold_first(self,ids):
        original=self.e.cycle; seen=[]; lock=threading.Lock(); counts={}; peak=[0,0]
        def cycle(pid):
            with lock:
                seen.append(pid); counts[pid]=counts.get(pid,0)+1
                first=counts[pid]==1; peak[0]+=1; peak[1]=max(peak)
            try:
                if pid in ids and first:
                    if not self.release.wait(15): raise RuntimeError('fixture timeout')
                return original(pid)
            finally:
                with lock: peak[0]-=1
        self.e.cycle=cycle
        return seen,peak
    def test_fifty_projects_share_two_workers(self):
        ids=[self.create(i,3 if i<2 else 1) for i in range(50)]
        seen,peak=self.hold_first(ids[:2])
        self.assertEqual(self.e.start_many(ids)['started'],ids)
        self.wait(lambda:len(seen)>=2)
        q=self.e.queue_status()
        self.assertEqual(len(q['running']),2); self.assertEqual(len(q['waiting']),48)
        self.assertEqual([p['id'] for p in q['waiting']],ids[2:])
        self.release.set()
        # Windows runner incurs substantially higher SQLite fsync cost.
        # Keep all 54-cycle, fairness and peak-concurrency assertions intact.
        self.wait(lambda:not self.e.active,timeout=180 if os.name=='nt' else 30)
        self.assertEqual(peak[1],2)
        self.assertEqual(set(seen[:50]),set(ids))
        self.assertEqual(len(seen),54)
        incomplete=[{'project':p['name'],'done':p['done'],'target':p['target'],'status':p['status'],'last':[(a['status'],a['reason']) for a in self.e.detail(p['id'])['attempts'][:2]]} for p in self.e.projects() if p['done']!=p['target']]
        self.assertEqual(incomplete,[],repr(incomplete))
    def test_priority_and_aging(self):
        ids=[self.create(i) for i in range(5)]
        seen,_=self.hold_first(ids[:2])
        self.e.start_many(ids[:2]); self.wait(lambda:len(seen)==2)
        low,normal,high=ids[2:]
        self.e.set_queue_priority(low,0); self.e.set_queue_priority(high,2)
        self.e.start_many([low,normal,high])
        self.assertEqual([p['id'] for p in self.e.queue_status()['waiting']],[high,normal,low])
        # Deterministic scheduler clock: low project waiting four dispatches
        # overtakes equally ranked newer high-priority work.
        with self.e.lock:
            self.e.dispatch_count+=4
            self.e._enqueue_locked(high)
        self.assertEqual(self.e.queue_status()['waiting'][0]['id'],normal)
        with self.e.lock: self.e.dispatch_count+=2; self.e._enqueue_locked(normal); self.e._enqueue_locked(high)
        self.assertEqual(self.e.queue_status()['waiting'][0]['id'],low)
        self.release.set(); self.wait(lambda:not self.e.active)
    def test_batch_pause_and_resume_no_duplicate_work(self):
        ids=[self.create(i,2) for i in range(4)]
        seen,_=self.hold_first(ids[:2])
        self.e.start_many(ids); self.wait(lambda:len(seen)==2)
        result=self.e.pause_many([ids[0],ids[2],ids[3]])
        self.assertEqual(set(result['paused']),set(ids[2:]))
        self.assertEqual(result['pausing'],[ids[0]])
        self.assertEqual(self.e.queue_status()['waiting'],[])
        self.release.set(); self.wait(lambda:not self.e.active)
        # Paused before the first generation: never count an interrupted attempt.
        paused=self.e.detail(ids[0])
        self.assertEqual(paused['project']['done'],0)
        self.assertEqual(paused['project']['calls_reserved'],0)
        self.assertEqual(paused['project']['status'],'Pausado')
        for pid in ids[2:]: self.assertEqual(self.e.detail(pid)['project']['done'],0)
        self.e.start_many([ids[0],ids[2],ids[3],ids[0]])
        self.wait(lambda:not self.e.active)
        self.assertTrue(all(p['done']==2 for p in self.e.projects()))
    def test_batch_rejects_ineligible_without_losing_valid_projects(self):
        done,budget,valid=[self.create(i) for i in range(3)]
        self.assertTrue(self.e.cycle(done))
        self.e.set_call_limit(budget,1)
        self.assertFalse(self.e.cycle(budget))
        result=self.e.start_many([done,budget,valid,valid,999999])
        self.assertEqual(result['started'],[valid])
        self.assertEqual({x['id'] for x in result['skipped']},{done,budget,999999})
        self.wait(lambda:not self.e.active)
        self.assertEqual(self.e.detail(valid)['project']['done'],1)
        with self.assertRaises(ValueError): self.e.start_many([True])
        with self.assertRaises(ValueError): self.e.set_queue_priority(valid,True)
    def test_priority_persists_without_automatic_restart(self):
        pid=self.create(1)
        self.e.set_queue_priority(pid,2)
        with self.e.db() as c: c.execute("UPDATE projects SET status='Na fila' WHERE id=?",(pid,))
        other=Engine(self.e.path,Fixture())
        try:
            self.assertEqual(other.detail(pid)['project']['queue_priority'],2)
            self.assertEqual(other.detail(pid)['project']['status'],'Pausado')
            self.assertEqual(other.queue_status()['waiting'],[])
            self.assertEqual(other.providers.n,0)
        finally: other.pool.shutdown()

if __name__=='__main__': unittest.main()
