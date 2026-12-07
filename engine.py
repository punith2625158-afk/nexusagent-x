"""NexusAgent X 0.3: local verified execution kernel (trusted Python tools only)."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Callable
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, sqlite3, time
from contextlib import contextmanager
from pathlib import Path


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)


def clone(x):
    return json.loads(encode(x))


@dataclass(frozen=True)
class Strategy:
    name: str
    cost: int
    run: Callable[[dict], Any]
    version: str = '1'
    requires_approval: bool = False


@dataclass(frozen=True)
class Task:
    name: str
    deps: tuple[str, ...]
    strategies: tuple[Strategy, ...]
    verify: Callable[[Any, dict], bool]
    context: str = 'default'
    version: str = '1'
    repair: tuple[Task, ...] = ()


class Engine:
    def __init__(self, path=':memory:', workers=4):
        if type(workers) is not int or workers < 1: raise ValueError('workers must be positive')
        self.workers = workers
        self.db = sqlite3.connect(path)
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, manifest TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS outputs(run TEXT, task TEXT, value TEXT, PRIMARY KEY(run,task));
        CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, run TEXT, task TEXT, context TEXT, strategy TEXT, version TEXT, cost INTEGER, state TEXT);
        CREATE TABLE IF NOT EXISTS ledger(seq INTEGER PRIMARY KEY, run TEXT, payload TEXT, prev TEXT, digest TEXT);
        CREATE INDEX IF NOT EXISTS idx_attempts ON attempts(task,context,strategy,version,state);
        CREATE INDEX IF NOT EXISTS idx_ledger ON ledger(run,seq);
        ''')

    def close(self): self.db.close()
    def __enter__(self): return self
    def __exit__(self,*args): self.close()

    def _log(self, run, event):
        row=self.db.execute('SELECT digest FROM ledger WHERE run=? ORDER BY seq DESC LIMIT 1',(run,)).fetchone()
        prev=row[0] if row else '0'*64
        payload=encode(event)
        digest=hashlib.sha256((prev+encode([run,payload])).encode()).hexdigest()
        self.db.execute('INSERT INTO ledger(run,payload,prev,digest) VALUES(?,?,?,?)',(run,payload,prev,digest))

    def audit(self,run):
        return [json.loads(x[0]) for x in self.db.execute('SELECT payload FROM ledger WHERE run=? ORDER BY seq',(run,))]

    def verify_ledger(self,run):
        """Check the hash chain AND reconcile it with committed run state.
        Local integrity check, not a signature or protection against full DB rewrite.
        """
        prev='0'*64; reservations={}; terminal={}; hashes={}; manifest=None; metadata={}
        try:
            for payload,link,digest in self.db.execute('SELECT payload,prev,digest FROM ledger WHERE run=? ORDER BY seq',(run,)):
                if link!=prev or hashlib.sha256((prev+encode([run,payload])).encode()).hexdigest()!=digest: return False
                ev=json.loads(payload); kind=ev['event']; prev=digest
                if manifest is None and kind!='run_created': return False
                if kind=='run_created':
                    if manifest is not None: return False
                    manifest=ev['manifest']
                elif kind=='reserved':
                    aid=ev['attempt']
                    if aid in reservations: return False
                    reservations[aid]=(ev['task'],ev['strategy'],ev['cost'])
                    if 'context' in ev and 'version' in ev: metadata[aid]=(ev['context'],ev['version'])
                elif kind in ('verified','rejected','error','abandoned'):
                    aid=ev['attempt']
                    if aid not in reservations or aid in terminal or reservations[aid][:2]!=(ev['task'],ev['strategy']): return False
                    terminal[aid]=kind
                    if kind=='verified':
                        if ev['task'] in hashes: return False
                        hashes[ev['task']]=ev['output_hash']
                elif kind!='graph_repair': return False
            row=self.db.execute('SELECT manifest FROM runs WHERE id=?',(run,)).fetchone()
            if row is None or row[0]!=manifest: return False
            attempts={aid:(task,strategy,cost,state) for aid,task,strategy,cost,state in self.db.execute('SELECT id,task,strategy,cost,state FROM attempts WHERE run=?',(run,))}
            if set(attempts)!=set(reservations): return False
            if any(v!=(*reservations[aid],terminal.get(aid,'started')) for aid,v in attempts.items()): return False
            for aid,context,version in self.db.execute('SELECT id,context,version FROM attempts WHERE run=?',(run,)):
                if aid in metadata and metadata[aid]!=(context,version): return False
            outputs={k:hashlib.sha256(encode(json.loads(v)).encode()).hexdigest() for k,v in self.db.execute('SELECT task,value FROM outputs WHERE run=?',(run,))}
            return outputs==hashes
        except (ValueError,TypeError,KeyError,RecursionError): return False

    @contextmanager
    def _controller(self):
        # Separate SQLite lock database: OS-backed, released on process death.
        # Serializes controllers for the whole persistent database, not just a run.
        filename=self.db.execute('PRAGMA database_list').fetchone()[2]
        if not filename:
            yield; return
        lock=sqlite3.connect(str(Path(filename).resolve())+'.controller-lock',timeout=0)
        try:
            try: lock.execute('BEGIN IMMEDIATE')
            except sqlite3.OperationalError as e:
                # sqlite_errorcode and named result constants are absent on Python 3.10.
                code = getattr(e, 'sqlite_errorcode', None)
                primary = code & 0xff if isinstance(code, int) else None
                if primary in (getattr(sqlite3, 'SQLITE_BUSY', 5), getattr(sqlite3, 'SQLITE_LOCKED', 6)) or (code is None and 'locked' in str(e).lower()):
                    raise ValueError('Another controller is executing this database; retry later') from e
                raise
            yield
        finally:
            lock.close()

    def probability(self, task, strategy, contextual=True):
        query='SELECT COUNT(*), COALESCE(SUM(state=\'verified\'),0) FROM attempts WHERE task=? AND strategy=? AND version=? AND state IN (\'verified\',\'rejected\',\'error\')'
        args=[task.name,strategy.name,encode([task.version,strategy.version])]
        if contextual: query+=' AND context=?'; args.append(task.context)
        n,s=self.db.execute(query,args).fetchone()
        return (s+1)/(n+2)

    def discounted_score(self, task, strategy):
        # Replay committed observations, newest first. No unverified outcomes train the router.
        rows=self.db.execute("SELECT state FROM attempts WHERE task=? AND context=? AND strategy=? AND version=? AND state IN ('verified','rejected','error') ORDER BY id DESC LIMIT 80",(task.name,task.context,strategy.name,encode([task.version,strategy.version]))).fetchall()
        weights=[.93**i for i in range(len(rows))]
        mass=sum(weights)
        mean=(1+sum(w for w,r in zip(weights,rows) if r[0]=='verified'))/(2+mass)
        # Optimistic bonus permits exploration but cannot bypass budgets or permissions.
        return min(1,mean+.25/(1+mass)**.5)/strategy.cost

    @staticmethod
    def _graph(tasks):
        by={t.name:t for t in tasks}
        if len(by)!=len(tasks) or not tasks: raise ValueError('Empty graph or duplicate task')
        for t in tasks:
            if not t.name or not t.strategies or len(set(t.deps))!=len(t.deps) or any(d not in by for d in t.deps): raise ValueError('Invalid task/dependencies')
            if len({s.name for s in t.strategies})!=len(t.strategies) or any(not s.name or type(s.cost) is not int or s.cost<=0 for s in t.strategies): raise ValueError('Invalid strategy')
        seen=set(); ordered=[]
        while len(seen)<len(tasks):
            ready=sorted(t.name for t in tasks if t.name not in seen and set(t.deps)<=seen)
            if not ready: raise ValueError('Cyclic task graph')
            ordered+=ready; seen.update(ready)
        # Longest downstream path: prioritize critical chains.
        depth={n:1 for n in ordered}
        for n in reversed(ordered):
            for d in by[n].deps: depth[d]=max(depth[d],depth[n]+1)
        return by,depth

    @staticmethod
    def _work(t,s,ctx):
        start=time.perf_counter()
        try:
            out=clone(s.run(clone(ctx)))
            state='verified' if t.verify(clone(out),clone(ctx)) is True else 'rejected'
            return state,out,round((time.perf_counter()-start)*1000,3)
        except Exception:
            return 'error',None,round((time.perf_counter()-start)*1000,3)

    def execute(self,tasks,run,budget=20,policy='contextual',version='1',approvals=(),max_new_tasks=None):
        """One controller per database/run; do not use non-idempotent strategies.
        Cost is reserved before execution, including on failure/interruption.
        An approved strategy is authorized by caller, not by the model.
        """
        with self._controller():
            return self._execute(tasks,run,budget,policy,version,approvals,max_new_tasks)

    def _execute(self,tasks,run,budget,policy,version,approvals,max_new_tasks):
        tasks=list(tasks); by,depth=self._graph(tasks)
        if policy not in ('contextual','global','fixed','discounted'): raise ValueError('Unknown policy')
        if type(budget) is not int or budget<0: raise ValueError('Invalid budget')
        if max_new_tasks is not None and (type(max_new_tasks) is not int or max_new_tasks<0): raise ValueError('Invalid task limit')
        # Repair graphs are pre-registered capabilities; runtime selects when to expand.
        original={t.name:t for t in tasks}
        used=set(original)
        for t in tasks:
            if not t.repair: continue
            replacement=[x for x in t.repair if x.name==t.name]
            if len(replacement)!=1 or any(x.repair for x in t.repair): raise ValueError('Invalid repair graph')
            names={x.name for x in t.repair}
            if len(names)!=len(t.repair) or (names-{t.name}) & used: raise ValueError('Repair name collision')
            used.update(names)
            if not set(t.deps)<=set(replacement[0].deps): raise ValueError('Repair must preserve original dependencies')
            if {s.name for s in t.strategies}&{s.name for s in replacement[0].strategies}: raise ValueError('Repair strategy collision')
            if any(not set(x.deps)<=names|set(t.deps) for x in t.repair): raise ValueError('Invalid repair dependency')
            self._graph([x for x in tasks if x.name!=t.name]+list(t.repair))
        def spec(t): return [t.name,t.deps,t.context,t.version,[(s.name,s.cost,s.version,s.requires_approval) for s in t.strategies],[spec(x) for x in t.repair]]
        manifest=hashlib.sha256(encode([version,[spec(t) for t in sorted(tasks,key=lambda t:t.name)]]).encode()).hexdigest()
        def expand(name):
            nonlocal tasks,by,depth
            t=original[name]
            replacement=[]
            for x in t.repair:
                if x.name==name:
                    from dataclasses import replace
                    def combined(out,ctx,old=t,new=x):
                        return new.verify(clone(out),clone(ctx)) is True and old.verify(clone(out),{d:clone(ctx[d]) for d in old.deps}) is True
                    x=replace(x,verify=combined)
                replacement.append(x)
            tasks=[x for x in tasks if x.name!=name]+replacement
            by,depth=self._graph(tasks)
        row=self.db.execute('SELECT manifest FROM runs WHERE id=?',(run,)).fetchone()
        if row and row[0]!=manifest: raise ValueError('Run manifest changed; use a new run ID')
        if row and not self.verify_ledger(run): raise ValueError('Audit ledger invalid')
        spent=self.db.execute('SELECT COALESCE(SUM(cost),0) FROM attempts WHERE run=?',(run,)).fetchone()[0]
        if budget<spent: raise ValueError('Budget below reserved spend')
        # Validate approval tokens before any persistent mutation or tool execution.
        approvals = tuple(approvals)
        if any(type(a) is not tuple or len(a) != 2 or any(type(v) is not str or not v for v in a) for a in approvals):
            raise ValueError('Invalid approval token')
        with self.db:
            if not row:
                self.db.execute('INSERT INTO runs VALUES(?,?)',(run,manifest)); self._log(run,{'event':'run_created','manifest':manifest})
            # A previous controller may have died after reservation. Do not treat unknown outcome as verified or train on it.
            for aid,task,strategy in self.db.execute("SELECT id,task,strategy FROM attempts WHERE run=? AND state='started'",(run,)).fetchall():
                self.db.execute("UPDATE attempts SET state='abandoned' WHERE id=?",(aid,)); self._log(run,{'event':'abandoned','attempt':aid,'task':task,'strategy':strategy})
        values={k:json.loads(v) for k,v in self.db.execute('SELECT task,value FROM outputs WHERE run=?',(run,))}
        # Checkpoint contents must match the last committed output digest.
        history=self.audit(run)
        repaired=set()
        for ev in history:
            if ev['event']=='graph_repair':
                name=ev['task']
                if name in repaired or name not in original or not original[name].repair: raise ValueError('Invalid repair history')
                expand(name); repaired.add(name)
        hashes={e['task']:e['output_hash'] for e in history if e['event']=='verified'}
        if set(values)!=set(hashes) or any(hashlib.sha256(encode(v).encode()).hexdigest()!=hashes[k] for k,v in values.items()): raise ValueError('Checkpoint integrity failure')
        tried={(task,s) for task,s in self.db.execute("SELECT task,strategy FROM attempts WHERE run=? AND state IN ('rejected','error')",(run,))}
        approvals=set(approvals); new=0
        def result(status): return {'status':status,'cost':spent,'outputs':clone(values),'completed':len(values),'total':len(tasks)}
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            while len(values)<len(tasks):
                if max_new_tasks is not None and new>=max_new_tasks: return result('paused')
                ready=sorted((t for t in tasks if t.name not in values and set(t.deps)<=values.keys()),key=lambda t:(-depth[t.name],t.name))
                # Expand only when every original strategy failed, not on denied approval/budget.
                candidates=[t for t in ready if t.repair and t.name not in repaired and all((t.name,s.name) in tried for s in t.strategies)]
                if candidates:
                    for t in candidates:
                        expand(t.name); repaired.add(t.name)
                        with self.db: self._log(run,{'event':'graph_repair','task':t.name,'inserted':[x.name for x in t.repair if x.name!=t.name]})
                    continue
                batch=[]; reasons=set()
                cap=self.workers if max_new_tasks is None else min(self.workers,max_new_tasks-new)
                for t in ready:
                    if len(batch)>=cap: break
                    options=[s for s in t.strategies if (t.name,s.name) not in tried]
                    if not options: reasons.add('verification_failed'); continue
                    allowed=[s for s in options if not s.requires_approval or (t.name,s.name) in approvals]
                    if not allowed: reasons.add('approval_required'); continue
                    affordable=[s for s in allowed if s.cost<=budget-spent]
                    if not affordable: reasons.add('budget_exhausted'); continue
                    probs={s.name:self.probability(t,s,policy=='contextual') for s in affordable}
                    s=affordable[0] if policy=='fixed' else max(affordable,key=lambda s:self.discounted_score(t,s) if policy=='discounted' else probs[s.name]/s.cost)
                    with self.db:
                        aid=self.db.execute('INSERT INTO attempts(run,task,context,strategy,version,cost,state) VALUES(?,?,?,?,?,?,?)',(run,t.name,t.context,s.name,encode([t.version,s.version]),s.cost,'started')).lastrowid
                        self._log(run,{'event':'reserved','attempt':aid,'task':t.name,'strategy':s.name,'cost':s.cost,'context':t.context,'version':encode([t.version,s.version]),'policy':policy,'probability':probs[s.name],'routing_score':self.discounted_score(t,s) if policy=='discounted' else probs[s.name]/s.cost})
                    spent+=s.cost
                    batch.append((t,s,aid,{d:values[d] for d in t.deps}))
                if not batch:
                    return result(next((r for r in ('verification_failed','approval_required','budget_exhausted') if r in reasons),'blocked'))
                futures=[pool.submit(self._work,t,s,ctx) for t,s,aid,ctx in batch]
                for (t,s,aid,_),f in zip(batch,futures):
                    state,out,ms=f.result(); tried.add((t.name,s.name))
                    event={'event':state,'attempt':aid,'task':t.name,'strategy':s.name,'elapsed_ms':ms}
                    with self.db:
                        self.db.execute('UPDATE attempts SET state=? WHERE id=?',(state,aid))
                        if state=='verified':
                            payload=encode(out); event['output_hash']=hashlib.sha256(payload.encode()).hexdigest()
                            self.db.execute('INSERT INTO outputs VALUES(?,?,?)',(run,t.name,payload))
                        self._log(run,event)
                    if state=='verified': values[t.name]=out; new+=1
        return result('verified')
