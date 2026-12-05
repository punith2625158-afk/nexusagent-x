"""NexusAgent X 1.0 local research workbench. Trusted bounded tools only."""
import argparse, hashlib, json, time, uuid, urllib.request, os
from local_model import strict_json
from pathlib import Path
from engine import Engine, encode
from workflows import compile_goal
from repair_workflow import compile_sum
from symbolic import compile_symbolic

from cash_audit import compile_audit, EXAMPLE as CASH_EXAMPLE
KINDS=('reconcile_invoices','aggregate','shortest_path','allocate','cash_audit')
EXAMPLES={
 'reconcile_invoices':{'kind':'reconcile_invoices','rows':[{'id':'1','vendor':'A','cents':250},{'id':'2','vendor':'B','cents':400},{'id':'1','vendor':'A','cents':250}]},
 'aggregate':{'kind':'aggregate','numbers':list(range(1,41)),'fault':'capacity'},
 'shortest_path':{'kind':'shortest_path','nodes':['A','B','C','D'],'edges':[['A','B',4],['A','C',1],['C','B',2],['B','D',1],['C','D',8]],'source':'A','target':'D'},
 'allocate':{'kind':'allocate','capacity':9,'items':[{'id':'A','weight':4,'value':8},{'id':'B','weight':5,'value':11},{'id':'C','weight':7,'value':14}]}}

EXAMPLES['cash_audit']=CASH_EXAMPLE

def compile_request(goal, remote_worker=None):
    if not isinstance(goal,dict) or goal.get('kind') not in KINDS: raise ValueError('Unsupported goal')
    k=goal['kind']
    if k=='reconcile_invoices':
        if not isinstance(goal.get('rows'),list) or len(goal['rows'])>500: raise ValueError('At most 500 invoices')
        return compile_goal(goal)
    if k=='cash_audit': return compile_audit(goal)
    if k=='aggregate':
        if set(goal)!={'kind','numbers','fault'}: raise ValueError('Expected kind,numbers,fault')
        return compile_sum(goal['numbers'],fault=goal['fault'],remote_worker=remote_worker)
    return compile_symbolic(goal)

def run(goal,db='nexus.db',budget=60,run_id=None,policy='discounted',max_new_tasks=None, remote_worker=None):
    if type(budget) is not int or not 0<=budget<=100000: raise ValueError('Invalid budget')
    if run_id is None: run_id=uuid.uuid4().hex
    if not isinstance(run_id,str) or not 1<=len(run_id)<=100: raise ValueError('Invalid run ID')
    if len(encode(goal).encode())>250000: raise ValueError('Goal too large')
    tasks=compile_request(goal,remote_worker); version=hashlib.sha256(encode(['nexus-v1',goal]).encode()).hexdigest()
    start=time.perf_counter()
    with Engine(db,workers=4) as e:
        r=e.execute(tasks,run_id,budget=budget,version=version,policy=policy,max_new_tasks=max_new_tasks)
        return {'run_id':run_id,'kind':goal['kind'],'result':r,'audit':e.audit(run_id),'ledger_valid':e.verify_ledger(run_id),'elapsed_ms':round((time.perf_counter()-start)*1000,2), 'worker_events':list(remote_worker.events) if remote_worker else []}

def propose(objective,models,transport=None):
    """Optional model voting. Only labels are accepted; no data, tool permissions or commands."""
    if not isinstance(objective,str) or not 1<=len(objective.strip())<=2000 or not isinstance(models,list) or not 1<=len(models)<=3 or any(not isinstance(m,str) or not 1<=len(m)<=100 for m in models) or len(set(models))!=len(models): raise ValueError('Invalid objective/models')
    if transport is None:
        from local_model import chat
        transport=chat
    votes=[]
    for m in models:
        try:
            r=transport({'model':m,'stream':False,'format':'json','messages':[{'role':'system','content':'Classify objective only. Return JSON {"kind": label}. Allowed labels: '+','.join(KINDS)+',unsupported. Do not generate code or instructions.'},{'role':'user','content':objective}]})
            d=strict_json(r['message']['content']); k=d['kind'] if set(d)=={'kind'} and d['kind'] in KINDS else 'unsupported'
        except (ValueError,KeyError,TypeError,OSError): k='unsupported'
        votes.append({'model':m,'kind':k})
    counts={k:sum(v['kind']==k for v in votes) for k in KINDS}; chosen=max(counts,key=counts.get)
    return {'kind':chosen if counts[chosen]>len(models)/2 else None,'votes':votes,'requires_user_confirmation':True}

def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='cmd',required=True)
    x=s.add_parser('run'); g=x.add_mutually_exclusive_group(required=True); g.add_argument('--example',choices=KINDS); g.add_argument('--goal',type=Path); x.add_argument('--db',default='nexus.db'); x.add_argument('--budget',type=int,default=60); x.add_argument('--run-id'); x.add_argument('--worker',action='append',default=[]); x.add_argument('--local-fallback',action='store_true'); x.add_argument('--policy',choices=['discounted','fixed','contextual','global'],default='discounted')
    x=s.add_parser('serve'); x.add_argument('--port',type=int,default=8765); x.add_argument('--db',default='nexus.db'); x.add_argument('--worker',action='append',default=[]); x.add_argument('--local-fallback',action='store_true')
    x=s.add_parser('propose'); x.add_argument('objective'); x.add_argument('--models',nargs='+',required=True)
    a=p.parse_args()
    if a.cmd=='serve':
        from webapp import serve
        serve(a.port,a.db,a.worker,a.local_fallback)
    elif a.cmd=='propose': print(json.dumps(propose(a.objective,a.models),indent=2))
    else:
        from cluster import WorkerPool
        pool=WorkerPool(a.worker,os.environ.get('NEXUS_WORKER_TOKEN'),a.local_fallback) if a.worker else None
        print(json.dumps(run(EXAMPLES[a.example] if a.example else json.loads(a.goal.read_text(encoding='utf8')),a.db,a.budget,a.run_id,a.policy,remote_worker=pool),indent=2))
if __name__=='__main__': main()
