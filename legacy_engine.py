"""Small, deterministic-first execution kernel. Python 3.10+, stdlib only."""
from dataclasses import dataclass
from typing import Callable, Any
import sqlite3, json, hashlib

@dataclass(frozen=True)
class Strategy:
    name: str
    cost: int
    run: Callable[[dict], Any]

@dataclass(frozen=True)
class Task:
    name: str
    deps: tuple[str, ...]
    strategies: tuple[Strategy, ...]
    verify: Callable[[Any, dict], bool]

class Engine:
    def __init__(self, path=':memory:'):
        self.db = sqlite3.connect(path)
        self.db.executescript('''CREATE TABLE IF NOT EXISTS history(task TEXT, strategy TEXT, ok INTEGER);
        CREATE TABLE IF NOT EXISTS events(run TEXT, seq INTEGER PRIMARY KEY AUTOINCREMENT, task TEXT, strategy TEXT, status TEXT, cost INTEGER, detail TEXT);
        CREATE TABLE IF NOT EXISTS checkpoints(run TEXT, task TEXT, value TEXT, PRIMARY KEY(run,task));
        CREATE TABLE IF NOT EXISTS manifests(run TEXT PRIMARY KEY, fingerprint TEXT);''')
    def close(self): self.db.close()
    def probability(self, task, strategy):
        n, ok = self.db.execute('SELECT count(*),coalesce(sum(ok),0) FROM history WHERE task=? AND strategy=?',(task,strategy)).fetchone()
        return (ok+1)/(n+2)
    def execute(self, tasks, run, budget=20, adaptive=True, version='1', max_new_tasks=None):
        tasks=list(tasks); by={t.name:t for t in tasks}
        if len(by)!=len(tasks) or any(not t.strategies or len({s.name for s in t.strategies})!=len(t.strategies) or any(type(s.cost)!=int or s.cost<=0 for s in t.strategies) or any(d not in by for d in t.deps) for t in tasks): raise ValueError('Invalid task graph')
        ordered=[]; pending=dict(by)
        while pending:
            ready=[t for t in pending.values() if all(d in {x.name for x in ordered} for d in t.deps)]
            if not ready: raise ValueError('Cyclic task graph')
            for t in ready: ordered.append(t); del pending[t.name]
        fingerprint=hashlib.sha256(json.dumps([version,[(t.name,t.deps,[(s.name,s.cost) for s in t.strategies]) for t in ordered]]).encode()).hexdigest()
        prior=self.db.execute('SELECT fingerprint FROM manifests WHERE run=?',(run,)).fetchone()
        if prior and prior[0]!=fingerprint: raise ValueError('Run graph/version changed')
        with self.db: self.db.execute('INSERT OR IGNORE INTO manifests VALUES (?,?)',(run,fingerprint))
        values={k:json.loads(v) for k,v in self.db.execute('SELECT task,value FROM checkpoints WHERE run=?',(run,))}
        spent=self.db.execute('SELECT coalesce(sum(cost),0) FROM events WHERE run=?',(run,)).fetchone()[0]
        if budget<spent: raise ValueError('Budget below previous spend')
        new=0
        def result(status): return {'status':status,'cost':spent,'outputs':values}
        for t in ordered:
            if t.name in values: continue
            if max_new_tasks is not None and new>=max_new_tasks: return result('paused')
            ctx={d:values[d] for d in t.deps}
            choices=list(t.strategies)
            while choices:
                affordable=[s for s in choices if spent+s.cost<=budget]
                if not affordable: return result('budget_exhausted')
                s=max(affordable,key=lambda s:self.probability(t.name,s.name)/s.cost) if adaptive else affordable[0]
                choices.remove(s); spent+=s.cost
                # Reserve cost before execution: an interrupted attempt still consumes budget.
                with self.db:
                    seq=self.db.execute('INSERT INTO events(run,task,strategy,status,cost,detail) VALUES (?,?,?,?,?,?)',(run,t.name,s.name,'started',s.cost,'')).lastrowid
                try:
                    # isolate mutable inputs and insist on JSON-compatible output
                    out=s.run(json.loads(json.dumps(ctx)))
                    encoded=json.dumps(out,allow_nan=False); out=json.loads(encoded)
                    ok=bool(t.verify(json.loads(encoded),json.loads(json.dumps(ctx))))
                    detail='' if ok else 'verification rejected output'
                except Exception as e: ok=False; detail=type(e).__name__
                with self.db:
                    self.db.execute('UPDATE events SET status=?,detail=? WHERE seq=?',('verified' if ok else 'failed',detail,seq))
                    self.db.execute('INSERT INTO history VALUES (?,?,?)',(t.name,s.name,int(ok)))
                    if ok: self.db.execute('INSERT INTO checkpoints VALUES (?,?,?)',(run,t.name,encoded))
                if ok: values[t.name]=out; new+=1; break
            else: return result('verification_failed')
        return result('verified')
    def audit(self, run):
        return self.db.execute('SELECT task,strategy,status,cost,detail FROM events WHERE run=? ORDER BY seq',(run,)).fetchall()
