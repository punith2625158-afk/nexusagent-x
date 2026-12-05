"""Data aggregation with capacity failure, corruption and selective graph repair."""
from engine import Task, Strategy, clone
from workers import invoke
import hashlib, json

def compile_sum(numbers, mode='repair', fault='capacity', processes=True, remote_worker=None):
    if not isinstance(numbers,list) or not numbers or len(numbers)>64 or any(type(n) is not int or abs(n)>10**9 for n in numbers): raise ValueError('Expected 1..64 bounded integers')
    if mode not in ('repair','fallback','fixed') or fault not in ('capacity','corrupt','crash','timeout'): raise ValueError('Invalid mode/fault')
    numbers=clone(numbers)
    if processes:
        worker=remote_worker or invoke
    else:
        from worker import operation
        if fault in ('crash','timeout'): raise ValueError('Fault needs process workers')
        def worker(op,data,timeout=2): return operation(op,data)
    op={'capacity':'bounded_sum','corrupt':'corrupt','crash':'crash','timeout':'slow'}[fault]
    check=lambda out,c:type(out) is int and out==sum(c['load'])
    initial=Strategy('primary',2,lambda c:worker(op,c['load'],timeout=.2 if fault=='timeout' else 3))
    repair=[]
    if mode=='repair':
        for i in range(0,len(numbers),16):
            name=f'chunk_{i//16}'
            def calc(c,i=i): return worker('bounded_sum',c['load'][i:i+16],timeout=3)
            def verify(out,c,i=i): return type(out) is int and out==sum(c['load'][i:i+16])
            repair.append(Task(name,('load',),(Strategy('bounded',1,calc),),verify))
        chunks=tuple(t.name for t in repair)
        repair.append(Task('aggregate',('load',)+chunks,(Strategy('merge',1,lambda c:sum(c[n] for n in chunks)),),check))
    strategies=(initial,)
    if mode=='fallback': strategies+=(Strategy('large_worker',9,lambda c:worker('sum',c['load'],timeout=3)),)
    return [Task('load',(),(Strategy('load',1,lambda _:numbers),),lambda out,c:out==numbers),Task('aggregate',('load',),strategies,check,context=fault,repair=tuple(repair)),Task('report',('aggregate',),(Strategy('report',1,lambda c:{'total':c['aggregate']}),),lambda out,c:out=={'total':c['aggregate']})]

def version(numbers,mode,fault,processes=True):
    return hashlib.sha256(json.dumps([numbers,mode,fault,processes],separators=(',',':')).encode()).hexdigest()
