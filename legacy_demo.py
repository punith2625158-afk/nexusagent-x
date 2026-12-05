from legacy_engine import Engine, Task, Strategy
import random, json

def workflow(seed):
    rng=random.Random(seed)
    rows=[rng.randint(1,100) for _ in range(10)]
    corrupt=rng.random()<.85
    return [Task('load',(),(Strategy('local',1,lambda _:rows),),lambda x,_:x==rows),
            Task('sum',('load',),(Strategy('cheap_approx',1,lambda c:sum(c['load'])+int(corrupt)),Strategy('exact',2,lambda c:sum(c['load']))),lambda x,c:x==sum(c['load'])),
            Task('report',('sum',),(Strategy('format',1,lambda c:{'total':c['sum']}),),lambda x,c:x=={'total':c['sum']})]

def benchmark():
    results={}
    for adaptive in (False,True):
        e=Engine()
        for i in range(30): e.execute(workflow(i),f'train-{i}',adaptive=adaptive)
        runs=[e.execute(workflow(i),f'test-{i}',adaptive=adaptive) for i in range(100,200)]
        results['adaptive' if adaptive else 'fixed']={'verified':sum(r['status']=='verified' for r in runs),'cost':sum(r['cost'] for r in runs),'failed_attempts':sum(sum(row[2]=='failed' for row in e.audit(f'test-{i}')) for i in range(100,200))}
        e.close()
    return results
if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
