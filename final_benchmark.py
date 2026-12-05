"""Held-out seeded multi-domain benchmark of the actual kernel, not an LLM comparison."""
import argparse,json,random,statistics,tempfile,time
from pathlib import Path
from nexus import run

def cases(seed=91421,n=4):
    rng=random.Random(seed); out=[]
    for i in range(n):
        rows=[{'id':str(j),'vendor':str(j%4),'cents':rng.randint(1,10000)} for j in range(rng.randint(5,30))]
        if i%2: rows+=rows[:4]
        out.append({'kind':'reconcile_invoices','rows':rows})
        out.append({'kind':'aggregate','numbers':[rng.randint(-500,500) for _ in range(rng.randint(17,48))],'fault':'capacity' if i%2 else 'corrupt'})
        nodes=[str(j) for j in range(8)]; edges=[[u,v,rng.randint(0,30)] for u in nodes for v in nodes if u!=v and rng.random()<.3]
        out.append({'kind':'shortest_path','nodes':nodes,'edges':edges,'source':'0','target':'7'})
        out.append({'kind':'allocate','capacity':rng.randint(10,40),'items':[{'id':str(j),'weight':rng.randint(1,15),'value':rng.randint(1,100)} for j in range(9)]})
    return out

def experiment(output):
    data=cases(); results={}; details={}
    for policy in ('fixed','contextual','discounted'):
        with tempfile.TemporaryDirectory() as d:
            rows=[]
            for i,g in enumerate(data):
                r=run(g,Path(d)/'run.db',60,str(i),policy); s=r['result']; rows.append({'kind':g['kind'],'verified':s['status']=='verified','cost':s['cost'],'elapsed_ms':r['elapsed_ms'],'failures':sum(e['event'] in ('error','rejected') for e in r['audit']),'repairs':sum(e['event']=='graph_repair' for e in r['audit']),'ledger_valid':r['ledger_valid']})
            results[policy]={'cases':len(rows),'verified':sum(r['verified'] for r in rows),'declared_cost':sum(r['cost'] for r in rows),'failures':sum(r['failures'] for r in rows),'repairs':sum(r['repairs'] for r in rows),'median_elapsed_ms':round(statistics.median(r['elapsed_ms'] for r in rows),2),'valid_ledgers':sum(r['ledger_valid'] for r in rows)}; details[policy]=rows
    report={'seed':91421,'cases_per_policy':len(data),'policies':results,'details':details,'limitations':'Synthetic generated inputs across four domains; actual registered subprocess execution for aggregation. No external LLM or distributed benchmark. Declared costs are manually assigned, not CPU/API consumption. Timing is local wall-clock and includes verification, SQLite, and execution, but not input generation.'}
    Path(output).write_text(json.dumps(report,indent=2),encoding='utf8'); return results
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',default='research/benchmark_v1.json');a=p.parse_args();print(json.dumps(experiment(a.output),indent=2))
