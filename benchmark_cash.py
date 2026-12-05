"""Fair same-input, same-tool benchmark; LangGraph optional, never substituted silently."""
import argparse, json, random, time, statistics, importlib.metadata
from pathlib import Path
from typing import TypedDict
from cash_audit import calculate, oracle, VIEWS
from nexus import run

def langgraph_runner():
    from langgraph.graph import StateGraph, START, END
    class State(TypedDict,total=False):
        goal:dict
        report:dict
        verified:bool
    b=StateGraph(State)
    b.add_node('calculate',lambda s:{'report':calculate(s['goal'])})
    b.add_node('verify',lambda s:{'verified':s['report']==oracle(s['goal'])})
    b.add_edge(START,'calculate');b.add_edge('calculate','verify');b.add_edge('verify',END)
    graph=b.compile()
    return lambda g:graph.invoke({'goal':g})

def cases(seed,n):
    rng=random.Random(seed)
    for i in range(n):
        k=rng.randint(5,100)
        yield {'kind':'cash_audit','view':rng.choice(VIEWS),'invoices':[{'id':str(j),'vendor':'v'+str(j%8),'cents':rng.randrange(100,10000)} for j in range(k)],'payments':[{'id':str(j),'invoice_id':str(rng.randrange(k+5)),'cents':rng.randrange(100,10000)} for j in range(k*2)]}

def bench(n,seed,with_langgraph=False):
    def direct(g):
        report=calculate(g);return {'report':report,'verified':report==oracle(g)}
    def engine(g):
        o=run(g,':memory:')['result'];return {'report':o['outputs'].get('report'),'verified':o['status']=='verified'}
    runners={'direct_verified':direct,'nexus':engine}; versions={}; skipped={}
    if with_langgraph:
        try: runners['langgraph']=langgraph_runner(); versions['langgraph']=importlib.metadata.version('langgraph')
        except ImportError: skipped['langgraph']='dependency unavailable'
    else: skipped['langgraph']='not requested; use --langgraph'
    stats={name:{'verified':0,'elapsed_ms':[]} for name in runners}
    for i,g in enumerate(cases(seed,n)):
        expected=oracle(g); names=list(runners); names=names[i%len(names):]+names[:i%len(names)]
        for name in names:
            t=time.perf_counter(); result=runners[name](g); elapsed=(time.perf_counter()-t)*1000
            stats[name]['elapsed_ms'].append(round(elapsed,3));stats[name]['verified']+=int(result['verified'] and result['report']==expected)
    return {'cases':n,'seed':seed,'versions':versions,'skipped':skipped,'scope':'synthetic data; same algorithm and SQL oracle, no LLM calls; Nexus includes in-memory engine and ledger setup; no general framework superiority claim','results':{k:{'verified':v['verified'],'median_ms':statistics.median(v['elapsed_ms']),'times_ms':v['elapsed_ms']} for k,v in stats.items()}}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--cases',type=int,default=60);p.add_argument('--seed',type=int,default=90210);p.add_argument('--langgraph',action='store_true');p.add_argument('--output',type=Path,default=Path('research/benchmark_cash.json'));a=p.parse_args();r=bench(a.cases,a.seed,a.langgraph);a.output.write_text(json.dumps(r,indent=2));print(json.dumps({k:{x:y for x,y in v.items() if x!='times_ms'} for k,v in r['results'].items()},indent=2));print(r['skipped'])
