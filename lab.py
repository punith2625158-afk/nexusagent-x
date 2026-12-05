"""Reproducible fault-injection lab and offline audit dashboard."""
import argparse, json, random, time, html
from pathlib import Path
from engine import Engine
from repair_workflow import compile_sum, version

def execute(e, nums, mode, fault, run_id, processes=True, budget=30):
    r=e.execute(compile_sum(nums,mode,fault,processes),run_id,version=version(nums,mode,fault,processes),budget=budget,policy='fixed')
    if r['status']=='verified' and r['outputs']['report']['total']!=sum(nums): raise AssertionError('Incorrect result escaped verification')
    return {'result':r,'audit':e.audit(run_id),'ledger_valid':e.verify_ledger(run_id)}

def benchmark(n=120):
    rng=random.Random(2026); cases=[([rng.randint(-1000,1000) for _ in range(rng.randint(1,64))],rng.choice(['capacity','corrupt'])) for _ in range(n)]
    summary={}
    for mode in ('fixed','fallback','repair'):
        start=time.perf_counter(); verified=cost=failures=repairs=0
        with Engine() as e:
            for i,(nums,fault) in enumerate(cases):
                r=execute(e,nums,mode,fault,str(i),processes=False)
                verified+=r['result']['status']=='verified'; cost+=r['result']['cost']; failures+=sum(x['event'] in ('error','rejected') for x in r['audit']); repairs+=sum(x['event']=='graph_repair' for x in r['audit'])
        summary[mode]={'cases':n,'verified':verified,'cost_units':cost,'failed_attempts':failures,'graph_repairs':repairs,'elapsed_seconds':round(time.perf_counter()-start,3)}
    return {'seed':2026,'execution':'in-process trusted operations; capacity and corruption faults; declared cost units','policies':summary}

def dashboard(data, path):
    r=data['result']; events=data['audit']; esc=lambda s:html.escape(str(s)); rows=[]
    for i,e in enumerate(events,1):
        event=e['event']; klass='ok' if event=='verified' else 'bad' if event in ('error','rejected') else 'repair' if event=='graph_repair' else ''
        rows.append(f'<tr class="{klass}"><td>{i}</td><td>{esc(event)}</td><td>{esc(e.get("task","—"))}</td><td>{esc(e.get("strategy","—"))}</td><td>{esc(e.get("elapsed_ms","—"))}</td><td>{esc(e.get("inserted",""))}</td></tr>')
    stages=['load']+[k for k in sorted(r['outputs']) if k.startswith('chunk_')]+['aggregate','report']; nodes=''.join(f'<span class="node {"done" if k in r["outputs"] else ""}">{esc(k)}</span>' for k in stages)
    path.write_text(f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>NexusAgent X | Run audit</title><style>
    :root{{color-scheme:dark; font-family:system-ui,sans-serif;background:#101722;color:#e5edf5}}body{{max-width:1050px;margin:40px auto;padding:0 20px}}h1{{font-size:32px;letter-spacing:-1px}}.muted{{color:#a7b6c7}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px}}.card,section{{background:#192433;border:1px solid #32445a;padding:18px;border-radius:12px;margin:12px 0}}strong{{display:block;font-size:26px;margin-top:8px}}.graph{{display:flex;flex-wrap:wrap;gap:8px}}.node{{border:1px solid #64748b;padding:10px 14px;border-radius:8px}}.done{{border-color:#38bfa0;color:#9ce8d6}}table{{border-collapse:collapse;width:100%;font-size:14px}}td,th{{padding:12px 8px;text-align:left;border-bottom:1px solid #32445a}}.ok{{color:#9ce8d6}}.bad{{color:#f8a5a5}}.repair{{color:#f5c579}}pre{{white-space:pre-wrap;overflow-wrap:anywhere}}.scroll{{overflow-x:auto}} </style><body>
    <p class="muted">NEXUSAGENT X / EXECUTION LAB / v0.3</p><h1>Workflow audit</h1><p class="muted">Offline snapshot of a real local execution. Not a live monitoring server.</p>
    <div class="grid"><div class="card">Status<strong>{esc(r['status'])}</strong></div><div class="card">Verified tasks<strong>{r['completed']}/{r['total']}</strong></div><div class="card">Declared cost<strong>{r['cost']}</strong></div><div class="card">Ledger valid<strong>{esc(data['ledger_valid'])}</strong></div></div>
    <section><h2>Expanded task sequence</h2><div class="graph">{nodes}</div><p class="muted">Chunk tasks depend on load and feed aggregate; report depends on aggregate.</p></section>
    <section><h2>Event timeline</h2><div class="scroll"><table><thead><tr><th>#</th><th>Event</th><th>Task</th><th>Strategy</th><th>ms</th><th>Inserted</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></section>
    <section><h2>Verified output</h2><pre>{esc(json.dumps(r['outputs'].get('report'),indent=2))}</pre></section></body></html>''',encoding='utf-8')

def main():
    p=argparse.ArgumentParser(); p.add_argument('--benchmark',action='store_true'); p.add_argument('--fault',choices=['capacity','corrupt','crash','timeout'],default='capacity'); p.add_argument('--mode',choices=['repair','fallback','fixed'],default='repair'); p.add_argument('--db',default=':memory:'); p.add_argument('--run-id',default='lab'); p.add_argument('--budget',type=int,default=30); p.add_argument('--dashboard',type=Path); p.add_argument('--size',type=int,default=40); a=p.parse_args()
    if a.benchmark: print(json.dumps(benchmark(),indent=2)); return
    with Engine(a.db) as e: data=execute(e,list(range(a.size)),a.mode,a.fault,a.run_id,budget=a.budget)
    if a.dashboard: dashboard(data,a.dashboard)
    print(json.dumps(data,indent=2))
if __name__=='__main__': main()
