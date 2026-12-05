import argparse, hashlib, json, random, time
from engine import Engine, encode
from workflows import compile_goal

def goal(seed):
    rng=random.Random(seed)
    rows=[{'id':str(i),'vendor':rng.choice(['A','B','C']),'cents':rng.randrange(100,10000)} for i in range(20)]
    if rng.random()<.5: rows += [dict(rows[0]),dict(rows[1])]
    return {'kind':'reconcile_invoices','rows':rows}

def run(e,g,run_id,policy='contextual',budget=20):
    return e.execute(compile_goal(g),run_id,policy=policy,budget=budget,version=hashlib.sha256(encode(g).encode()).hexdigest())

def benchmark():
    out={}
    for policy in ('fixed','global','contextual'):
        with Engine() as e:
            # Identical warm-up policy and identical held-out inputs for every candidate.
            for i in range(60): run(e,goal(i),f'train-{i}','fixed')
            start=time.perf_counter(); cost=verified=failed=0; contexts={'clean':{'runs':0,'cost':0},'duplicates':{'runs':0,'cost':0}}
            for i in range(1000,1200):
                g=goal(i); r=run(e,g,f'test-{i}',policy); cost+=r['cost']; verified+=r['status']=='verified'; failed+=sum(x['event'] in ('rejected','error') for x in e.audit(f'test-{i}'))
                ctx='duplicates' if len(g['rows'])>20 else 'clean'; contexts[ctx]['runs']+=1; contexts[ctx]['cost']+=r['cost']
            out[policy]={'workflows':200,'verified':verified,'cost_units':cost,'failed_attempts':failed,'elapsed_seconds':round(time.perf_counter()-start,3),'contexts':contexts}
    return out

def main():
    p=argparse.ArgumentParser(description='NexusAgent X local demo'); p.add_argument('--benchmark',action='store_true'); p.add_argument('--goal'); p.add_argument('--objective'); p.add_argument('--model',default='qwen2.5:3b'); p.add_argument('--db',default=':memory:'); p.add_argument('--run-id',default='demo'); p.add_argument('--budget',type=int,default=20); args=p.parse_args()
    if args.benchmark: print(json.dumps(benchmark(),indent=2)); return
    g=json.load(open(args.goal,encoding='utf-8')) if args.goal else goal(1)
    if args.objective:
        from model_adapter import propose_goal
        g=propose_goal(args.objective,g['rows'],args.model)
    with Engine(args.db) as e:
        print(json.dumps({'result':run(e,g,args.run_id,budget=args.budget),'audit':e.audit(args.run_id),'ledger_valid':e.verify_ledger(args.run_id)},indent=2))
if __name__=='__main__': main()
