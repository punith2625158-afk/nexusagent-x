"""Online contextual bandit with explicit drift alarms and safe rollback.
The policy sees only context and length, then the chosen action's verified outcome.
Costs are simulator units, not measured compute. No hidden worker capacity is read.
"""
from dataclasses import asdict
from pathlib import Path
import argparse, json, math, random, statistics, hashlib
from vase import Plan, Case, CONTEXTS, SIZES, SPLITS, cases, execute, discover, choose, canonical

ARMS = tuple(Plan(c,s) for c in SIZES for s in SPLITS)

def loss(row, n):
    return row['cost']/n + (0 if row['status']=='verified' else 100)

def armkey(p): return f'{p.chunk}:{p.split}'

def calibrate(training):
    """Fit priors on a separate calibration stream; count all simulated evaluations."""
    priors={}; total=0; calls=0
    for ctx in CONTEXTS:
        data=[c for c in training if c.context==ctx]; priors[ctx]={}
        for p in ARMS:
            rows=[execute(p,c) for c in data]; total+=sum(r['cost'] for r in rows); calls+=len(rows)
            priors[ctx][armkey(p)]=statistics.mean(loss(r,len(c.values)) for r,c in zip(rows,data))
    return priors, {'evaluations':calls,'cost_units':total}

class Learner:
    def __init__(self, priors, drift=True):
        self.priors=priors; self.drift=drift
        self.arms={ctx:tuple(min((p for p in ARMS if p.chunk==c),key=lambda p:priors[ctx][armkey(p)]) for c in SIZES) for ctx in CONTEXTS}
        self.stats={ctx:{armkey(p):[priors[ctx][armkey(p)],6.0] for p in self.arms[ctx]} for ctx in CONTEXTS}
        self.ph={ctx:0.0 for ctx in CONTEXTS}; self.cool={ctx:0 for ctx in CONTEXTS}; self.alarms=[]; self.step=0
        self.archive={ctx:[] for ctx in CONTEXTS}
    def select(self, ctx):
        if self.cool[ctx]>0: return self.arms[ctx][0]
        return min(self.arms[ctx],key=lambda p: self.stats[ctx][armkey(p)][0]-.55/math.sqrt(self.stats[ctx][armkey(p)][1]))
    def observe(self, ctx, p, n, row):
        self.step+=1; key=armkey(p); val=loss(row,n)
        mean,count=self.stats[ctx][key]
        # Decayed counts support nonstationary online learning. CUSUM is based on pre-update residuals.
        self.ph[ctx]=max(0.0,self.ph[ctx]+val-mean-.18)
        if self.cool[ctx]>0: self.cool[ctx]-=1; self.ph[ctx]=0.0
        elif self.drift and (self.ph[ctx]>3.0 or row['status']!='verified'):
            self.alarms.append({'step':self.step,'context':ctx,'residual':round(self.ph[ctx],4),'reason':'verification' if row['status']!='verified' else 'cost_shift'})
            self.archive[ctx].append({k:v[:] for k,v in self.stats[ctx].items()})
            # Preserve prior knowledge in archive; reset active estimates with low confidence.
            self.stats[ctx]={k:[self.priors[ctx][k],.25] for k in self.stats[ctx]}
            self.ph[ctx]=0.0; self.cool[ctx]=3; mean,count=self.stats[ctx][key]
        for k,(m,c) in self.stats[ctx].items(): self.stats[ctx][k]=[m,max(.15,c*.96)]
        mean,count=self.stats[ctx][key]; self.stats[ctx][key]=[(mean*count+val)/(count+1),count+1]
    def save(self,path):
        payload={'schema':1,'priors':self.priors,'drift':self.drift,'stats':self.stats,'ph':self.ph,'cool':self.cool,'alarms':self.alarms,'archive':self.archive,'step':self.step}
        raw=canonical(payload); envelope={'payload':payload,'sha256':hashlib.sha256(raw.encode()).hexdigest()}
        path=Path(path); tmp=path.with_suffix('.tmp'); tmp.write_text(canonical(envelope),encoding='utf8'); tmp.replace(path)
    @classmethod
    def load(cls,path):
        e=json.loads(Path(path).read_text(encoding='utf8')); p=e['payload']
        if hashlib.sha256(canonical(p).encode()).hexdigest()!=e['sha256'] or p['schema']!=1: raise ValueError('Invalid checkpoint')
        obj=cls(p['priors'],p['drift'])
        for k in ('stats','ph','cool','alarms','archive','step'): setattr(obj,k,p[k])
        return obj

def stream(seed, n=300):
    """Three independent regimes, with unknown capacity changes to the router."""
    rng=random.Random(seed); out=[]
    for label,scale in [('normal',1.0),('degraded',.45),('restored',1.0)]:
        for c in cases(rng.randrange(2**32),n):
            cap=max(1,int(c.capacity*scale)); out.append((label,Case(c.context,c.values,cap,c.corrupt)))
    return out

def run_policy(data, frozen, learner=None, robust=False):
    rows=[]
    for label,c in data:
        p=learner.select(c.context) if learner else Plan(4,2) if robust else choose(frozen,c)
        row=execute(p,c)
        if learner: learner.observe(c.context,p,len(c.values),row)
        rows.append({'regime':label,'context':c.context,'plan':armkey(p),'cost':row['cost'],'verified':row['status']=='verified','failures':row['failures']})
    return rows

def summary(rows):
    return {'cases':len(rows),'verified':sum(r['verified'] for r in rows),'cost_units':sum(r['cost'] for r in rows),'failed_attempts':sum(r['failures'] for r in rows)}

def experiment(output):
    output=Path(output); output.mkdir(exist_ok=True,parents=True)
    training=cases(505,180); priors, overhead=calibrate(training)
    # Frozen contextual/global policies use the identical calibration observations.
    frozen={ctx:min(ARMS,key=lambda p:priors[ctx][armkey(p)]) for ctx in CONTEXTS}
    frozen['default']=min(ARMS,key=lambda p:sum(priors[c][armkey(p)] for c in CONTEXTS))
    methods=('global','frozen','small_chunk','discounted_bandit','drift_bandit'); allrows={m:[] for m in methods}; runs=[]
    for seed in (701,702,703,704,705):
        data=stream(seed); a=Learner(priors,False); b=Learner(priors,True)
        rows={'global':run_policy(data,{'default':frozen['default']}),'frozen':run_policy(data,frozen),'small_chunk':run_policy(data,frozen,robust=True),'discounted_bandit':run_policy(data,frozen,a),'drift_bandit':run_policy(data,frozen,b)}
        for m in methods: allrows[m].extend(rows[m])
        runs.append({'seed':seed,'results':{m:summary(rows[m]) for m in methods},'alarms':b.alarms})
    report={'calibration':overhead,'calibration_seed':505,'stream_seeds':[701,702,703,704,705],'per_policy':{m:{'all':summary(allrows[m]),**{r:summary([x for x in allrows[m] if x['regime']==r]) for r in ('normal','degraded','restored')}} for m in methods},'runs':runs,'limitations':'Synthetic integer aggregation; verification overhead excluded by underlying simulator; calibration counted separately. Drift thresholds are heuristic, not a statistical guarantee.'}
    a.save(output/'continual_state.json'); b.save(output/'drift_experimental_state.json'); (output/'benchmark_v05.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    (output/'stream_v05.json').write_text(json.dumps(allrows),encoding='utf8'); return report

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',default='research'); a=p.parse_args(); print(json.dumps(experiment(a.output),indent=2))
