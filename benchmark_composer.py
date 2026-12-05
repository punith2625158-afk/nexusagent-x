"""Paired end-to-end timing of the same bounded DAGs and two computation methods.
No live LLM calls. LangGraph is optional and never emulated.
"""
import argparse, json, random, statistics, time, importlib.metadata
from pathlib import Path
from typing import TypedDict
from engine import encode, clone
from composer import EXAMPLE_DATA, EXAMPLE_PLAN, validate, compute, digest, execute

def reference(plan,data):
    ordered,_,_=validate(plan,data); state=clone(data)
    for n in ordered:
        p=compute(n,state,'python'); s=compute(n,state,'sql')
        if encode(p)!=encode(s): return None
        state[n['id']]=p
    return state[plan['output']]

def lg_runner():
    from langgraph.graph import StateGraph, START, END
    class State(TypedDict,total=False):
        data:dict
        ok:bool
    def run(plan,data):
        ordered,_,_=validate(plan,data)
        b=StateGraph(State)
        prev=START
        for n in ordered:
            def op(s,n=n):
                if not s.get('ok',True): return {}
                v=compute(n,s['data'],'python'); w=compute(n,s['data'],'sql')
                if encode(v)!=encode(w): return {'ok':False}
                return {'data':s['data']|{n['id']:v}}
            b.add_node(n['id'],op);b.add_edge(prev,n['id']);prev=n['id']
        b.add_edge(prev,END);result=b.compile().invoke({'data':data,'ok':True})
        return result['data'].get(plan['output']) if result['ok'] else None
    return run

def cases(seed,n):
    rng=random.Random(seed)
    for i in range(n):
        d=clone(EXAMPLE_DATA);p=clone(EXAMPLE_PLAN)
        d['sales']['rows']=[{'region':rng.choice(['North','South','West','East']),'product':rng.choice(['A','B']),'units':rng.randrange(0,30),'cents':rng.randrange(-100,5000)} for _ in range(rng.randint(0,150))]
        p['nodes'][0]['params']['value']=rng.randrange(0,20)
        if i%3==1: p={'nodes':[{'id':'count','tool':'count','inputs':['sales'],'params':{}}],'output':'count'}
        elif i%3==2: p={'nodes':[{'id':'by_region','tool':'group_count','inputs':['sales'],'params':{'key':'region'}},{'id':'sorted','tool':'sort','inputs':['by_region'],'params':{'column':'count','descending':True}}],'output':'sorted'}
        yield p,d

def bench(n=90,seed=72391,langgraph=False):
    def nexus(p,d):
        r=execute(p,d,digest(p,d,100)); return r['output'] if r['status']=='verified' and r['ledger_valid'] else None
    runners={'direct_verified':reference,'nexus':nexus}; skipped={}; versions={}
    if langgraph:
        try: runners['langgraph']=lg_runner();versions['langgraph']=importlib.metadata.version('langgraph')
        except ImportError: skipped['langgraph']='dependency not installed'
    else: skipped['langgraph']='not requested'
    stats={k:{'verified':0,'times_ms':[]} for k in runners}
    for i,(p,d) in enumerate(cases(seed,n)):
        expected=reference(p,d); assert expected is not None
        keys=list(runners); keys=keys[i%len(keys):]+keys[:i%len(keys)]
        for k in keys:
            start=time.perf_counter();v=runners[k](p,d); ms=(time.perf_counter()-start)*1000
            stats[k]['verified']+=int(v is not None and encode(v)==encode(expected));stats[k]['times_ms'].append(round(ms,4))
    for s in stats.values():s['median_ms']=statistics.median(s['times_ms'])
    return {'cases':n,'seed':seed,'results':stats,'skipped':skipped,'versions':versions,'scope':'Synthetic tables, three plan shapes, same tools and SQL/Python agreement; includes validation and per-run graph setup; direct baseline has no persistence; LangGraph adapter is a sequential baseline, not the optimized framework maximum; no live LLM calls.'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--cases',type=int,default=90);p.add_argument('--seed',type=int,default=72391);p.add_argument('--langgraph',action='store_true');p.add_argument('--output',type=Path,default=Path('research/benchmark_composer.json'));a=p.parse_args();r=bench(a.cases,a.seed,a.langgraph);a.output.write_text(json.dumps(r,indent=2));print(json.dumps({k:{x:y for x,y in v.items() if x!='times_ms'} for k,v in r['results'].items()},indent=2));print(r['skipped'])
