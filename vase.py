"""VASE: bounded strategy synthesis and promotion for capacity-limited aggregation.
No generated Python, network calls, or arbitrary tools. All costs are simulated.
"""
from dataclasses import dataclass, asdict
from hashlib import sha256
import json, random, math, argparse
from pathlib import Path

CONTEXTS = ('edge', 'standard', 'large')
SIZES = (4, 8, 12, 16, 24, 32, 48, 64, 96)
SPLITS = (2, 3, 4)

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)

@dataclass(frozen=True, order=True)
class Plan:
    chunk: int
    split: int
    def __post_init__(self):
        if type(self.chunk) is not int or self.chunk not in SIZES or type(self.split) is not int or self.split not in SPLITS:
            raise ValueError('Plan outside bounded DSL')

@dataclass(frozen=True)
class Case:
    context: str
    values: tuple
    capacity: int
    corrupt: bool = False
    def __post_init__(self):
        if self.context not in CONTEXTS or type(self.values) is not tuple or not 1 <= len(self.values) <= 256 or any(type(x) is not int or abs(x)>10**9 for x in self.values):
            raise ValueError('Invalid workload')
        if type(self.capacity) is not int or not 1 <= self.capacity <= 256 or type(self.corrupt) is not bool:
            raise ValueError('Invalid worker fixture')

class BudgetExceeded(Exception): pass

def execute(plan, case, budget=10000, trace=False):
    """Run a typed graph recipe; split failed nodes, verify all leaves and final result.
    The simulator capacity is only observed by the worker, never by the router.
    """
    if not isinstance(plan, Plan) or not isinstance(case, Case) or type(budget) is not int or budget<0:
        raise ValueError('Invalid execution request')
    spent=attempts=failures=0; events=[]; repaired=0
    def charge(n):
        nonlocal spent
        if spent+n>budget: raise BudgetExceeded
        spent+=n
    def log(**e):
        if trace: events.append(e)
    def worker(lo,hi,depth=0):
        nonlocal attempts,failures,repaired
        n=hi-lo
        charge(8+n); attempts+=1
        if n>case.capacity:
            failures+=1; reason='capacity'
        else:
            # Inject corruption only on the first attempt, so repair is possible.
            result=sum(case.values[lo:hi]) + int(case.corrupt and attempts==1)
            if result==math.fsum(case.values[lo:hi]):
                log(event='verified',lo=lo,hi=hi,depth=depth); return result
            failures+=1; reason='corruption'
        log(event='rejected',lo=lo,hi=hi,reason=reason,depth=depth)
        repaired+=1
        if n==1:
            # Independent trusted scalar fallback, charged separately.
            charge(9); log(event='scalar_fallback',lo=lo,hi=hi); return case.values[lo]
        width=math.ceil(n/plan.split)
        children=[worker(i,min(hi,i+width),depth+1) for i in range(lo,hi,width)]
        charge(2+len(children)); result=sum(children)
        if result!=math.fsum(case.values[lo:hi]): raise AssertionError('merge verification failed')
        log(event='merged',lo=lo,hi=hi,depth=depth); return result
    try:
        parts=[worker(i,min(len(case.values),i+plan.chunk)) for i in range(0,len(case.values),plan.chunk)]
        charge(2+len(parts)); result=sum(parts)
        verified=result==math.fsum(case.values)
        return dict(status='verified' if verified else 'rejected',result=result if verified else None,cost=spent,attempts=attempts,failures=failures,repairs=repaired,events=events)
    except BudgetExceeded:
        return dict(status='budget_exhausted',result=None,cost=spent,attempts=attempts,failures=failures,repairs=repaired,events=events)

def cases(seed, n, shift=False):
    rng=random.Random(seed); out=[]
    ranges={'edge':(5,13),'standard':(15,31),'large':(34,70)}
    for i in range(n):
        ctx=CONTEXTS[i%3]; lo,hi=ranges[ctx]
        if shift: lo=max(1,lo//2); hi=max(lo,hi*3//4)
        out.append(Case(ctx,tuple(rng.randint(-10000,10000) for _ in range(rng.randint(20,240))),rng.randint(lo,hi),rng.random()<.1))
    rng.shuffle(out); return out

def fingerprint(workloads):
    return sha256(canonical([asdict(c) for c in workloads]).encode()).hexdigest()

def choose(policy, case):
    # Context metadata only: no capacity, answer, or fault label.
    return policy.get(case.context, policy['default'])

def evaluate(policy, workloads, budget=10000):
    return [execute(choose(policy,c),c,budget) for c in workloads]

def summarize(rows):
    return {'cases':len(rows),'verified':sum(r['status']=='verified' for r in rows),'cost_units':sum(r['cost'] for r in rows),'failed_attempts':sum(r['failures'] for r in rows),'repairs':sum(r['repairs'] for r in rows)}

def score(plan, workloads):
    s=summarize(evaluate({'default':plan},workloads)); return (-s['verified'],s['cost_units'],s['failed_attempts'],plan)

def discover(training):
    # Exhaustive bounded program synthesis; no model needed. Mutation grammar is finite.
    candidates=[Plan(c,s) for c in SIZES for s in SPLITS]
    global_plan=min(candidates,key=lambda p:score(p,training))
    contextual={'default':global_plan}
    for ctx in CONTEXTS:
        subset=[c for c in training if c.context==ctx]
        if subset: contextual[ctx]=min(candidates,key=lambda p:score(p,subset))
    return {'default':global_plan},contextual,len(candidates)

def paired_lower(base, challenger, seed=444, samples=2000):
    """One-sided percentile bootstrap lower bound on mean paired cost savings."""
    diffs=[a['cost']-b['cost'] for a,b in zip(base,challenger)]
    if not diffs or len(base)!=len(challenger): raise ValueError('Invalid paired validation')
    rng=random.Random(seed); n=len(diffs)
    means=sorted(sum(diffs[rng.randrange(n)] for _ in range(n))/n for _ in range(samples))
    return means[int(.05*samples)]

def promote(incumbent, challenger, validation):
    base=evaluate(incumbent,validation); new=evaluate(challenger,validation)
    lower=paired_lower(base,new)
    # Fail closed on any validation failure; don't promote on cost alone.
    passed=all(r['status']=='verified' for r in new) and lower>0
    return challenger if passed else incumbent, {'promoted':passed,'lower_95_mean_cost_savings':round(lower,3),'incumbent':summarize(base),'candidate':summarize(new)}

def save_policy(path, policy, metadata):
    payload={'schema':1,'policy':{k:asdict(v) for k,v in policy.items()},'metadata':metadata}
    digest=sha256(canonical(payload).encode()).hexdigest()
    path=Path(path); tmp=path.with_suffix(path.suffix+'.tmp'); tmp.write_text(canonical({'payload':payload,'sha256':digest}),encoding='utf-8'); tmp.replace(path)

def load_policy(path):
    envelope=json.loads(Path(path).read_text(encoding='utf-8')); payload=envelope['payload']
    if sha256(canonical(payload).encode()).hexdigest()!=envelope['sha256']: raise ValueError('Policy checksum mismatch')
    if payload['schema']!=1 or 'default' not in payload['policy'] or not set(payload['policy'])<=set(CONTEXTS)|{'default'}: raise ValueError('Invalid policy schema')
    return {k:Plan(**v) for k,v in payload['policy'].items()}

def experiment(directory):
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=True)
    train=cases(101,180); validation=cases(202,180); holdout=cases(303,300); shifted=cases(404,300,True)
    global_policy,candidate,n=discover(train); promoted,gate=promote(global_policy,candidate,validation)
    partitions={k:fingerprint(v) for k,v in [('train',train),('validation',validation),('holdout',holdout),('shifted',shifted)]}
    save_policy(directory/'strategy_library.json',promoted,{'training':partitions['train'],'validation':partitions['validation'],'gate':gate})
    # Freeze policy before either test set is evaluated.
    promoted=load_policy(directory/'strategy_library.json')
    policies={'fixed_8':{'default':Plan(8,2)},'large_chunk_split':{'default':Plan(96,2)},'global_tuned':global_policy,'contextual_promoted':promoted}
    report={'seeds':{'train':101,'validation':202,'holdout':303,'shifted':404},'partitions':partitions,'candidates':n,'gate':gate,'policies':{k:{x:asdict(y) for x,y in v.items()} for k,v in policies.items()},'results':{}}
    for name,data in [('holdout',holdout),('shifted',shifted)]:
        rows={k:evaluate(v,data) for k,v in policies.items()}
        report['results'][name]={k:summarize(v) for k,v in rows.items()}
        report['results'][name]['paired_lower_vs_global']=round(paired_lower(rows['global_tuned'],rows['contextual_promoted']),3)
    (directory/'benchmark_v04.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',default='research'); a=p.parse_args(); print(json.dumps(experiment(a.output),indent=2))
