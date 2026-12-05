"""Bridge a frozen VASE policy into the existing persistent execution kernel."""
import argparse, json
from hashlib import sha256
from pathlib import Path
from dataclasses import asdict
from engine import Engine, Task, Strategy
from vase import Case, choose, execute, load_policy, canonical
import math

def compile_policy(case,policy,limit=10000):
    if type(limit) is not int or limit<=0: raise ValueError('Positive reservation required')
    plan=choose(policy,case)
    def run(_): return execute(plan,case,budget=limit,trace=True)
    def verify(out,_):
        return (out.get('status')=='verified' and type(out.get('result')) is int
                and out['result']==math.fsum(case.values) and type(out.get('cost')) is int
                and 0<=out['cost']<=limit)
    version=sha256(canonical([asdict(case),asdict(plan),limit,'vase-v1']).encode()).hexdigest()
    # Outer kernel conservatively reserves the full inner budget; it is not actual inner spend.
    return [Task('vase_aggregate',(),(Strategy('frozen_dsl',limit,run,version=version),),verify,context=case.context,version=version)],version

def main():
    p=argparse.ArgumentParser(); p.add_argument('--policy',default='research/strategy_library.json'); p.add_argument('--db',default=':memory:'); p.add_argument('--run-id',default='vase-demo'); p.add_argument('--budget',type=int,default=10000); p.add_argument('--context',choices=['edge','standard','large'],default='standard'); p.add_argument('--capacity',type=int,default=11); a=p.parse_args()
    case=Case(a.context,tuple(range(-40,60)),a.capacity,True)
    tasks,version=compile_policy(case,load_policy(a.policy),a.budget)
    with Engine(a.db) as e:
        result=e.execute(tasks,a.run_id,budget=a.budget,version=version)
        print(json.dumps({'outer_reserved_cost':result['cost'],'result':result,'ledger_valid':e.verify_ledger(a.run_id)},indent=2))
if __name__=='__main__': main()
