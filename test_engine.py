import unittest, tempfile, threading, subprocess, sys, os, json
from pathlib import Path
from engine import Engine, Task, Strategy
from demo import goal, run, benchmark
from workflows import compile_goal

def task(name='x',deps=(),fn=lambda _:1,verify=lambda x,c:x==1,approval=False,cost=1):
    return Task(name,deps,(Strategy('s',cost,fn,requires_approval=approval),),verify)

class Tests(unittest.TestCase):
    def test_recovery(self):
        with Engine() as e:
            t=Task('x',(),(Strategy('bad',1,lambda _:0),Strategy('good',2,lambda _:5)),lambda x,c:x==5)
            r=e.execute([t],'r'); self.assertEqual((r['status'],r['cost'],r['outputs']),('verified',3,{'x':5}))
    def test_budget_parallel(self):
        with Engine() as e:
            r=e.execute([task('a'),task('b')],'r',budget=1); self.assertEqual((r['status'],r['cost'],r['completed']),('budget_exhausted',1,1)); self.assertEqual(e.execute([task('a'),task('b')],'r',budget=2)['status'],'verified')
    def test_parallel(self):
        barrier=threading.Barrier(2)
        def f(c): barrier.wait(timeout=3); return 1
        with Engine(workers=2) as e: self.assertEqual(e.execute([task('a',fn=f),task('b',fn=f)],'r')['status'],'verified')
    def test_dependency(self):
        with Engine() as e:
            r=e.execute([task('b',('a',),lambda c:c['a']+1,lambda x,c:x==2),task('a')],'r'); self.assertEqual(r['outputs'],{'a':1,'b':2})
    def test_cycle(self):
        with Engine() as e:
            with self.assertRaises(ValueError): e.execute([task('a',('a',))],'r')
    def test_approval(self):
        with Engine() as e:
            t=task(approval=True); self.assertEqual(e.execute([t],'r')['status'],'approval_required'); self.assertEqual(e.execute([t],'r',approvals=[('x','s')])['status'],'verified')
    def test_resume(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.db'; ts=[task('a'),task('b',('a',))]
            with Engine(p) as e: self.assertEqual(e.execute(ts,'r',max_new_tasks=1)['status'],'paused')
            with Engine(p) as e:
                self.assertEqual(e.execute(ts,'r')['cost'],2); self.assertEqual(len([x for x in e.audit('r') if x['event']=='reserved' and x['task']=='a']),1)
    def test_manifest(self):
        with Engine() as e:
            e.execute([task()],'r');
            with self.assertRaises(ValueError): e.execute([task(cost=2)],'r')
    def test_ledger_tamper(self):
        with Engine() as e:
            e.execute([task()],'r'); self.assertTrue(e.verify_ledger('r')); e.db.execute("UPDATE ledger SET payload='{}' WHERE seq=1"); self.assertFalse(e.verify_ledger('r'))
            with self.assertRaises(ValueError): e.execute([task()],'r')
    def test_checkpoint_tamper(self):
        with Engine() as e:
            e.execute([task()],'r'); e.db.execute("UPDATE outputs SET value='99'")
            with self.assertRaises(ValueError): e.execute([task()],'r')
    def test_crash_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            p=str(Path(d)/'a.db')
            code="from engine import *; import os,sys; e=Engine(sys.argv[1]); e.execute([Task('x',(),(Strategy('s',1,lambda _:os._exit(17)),),lambda x,c:True)],'r')"
            proc=subprocess.run([sys.executable,'-c',code,p],cwd=Path(__file__).parent,timeout=10); self.assertEqual(proc.returncode,17)
            with Engine(p) as e:
                self.assertEqual(e.execute([task()],'r',budget=2)['cost'],2); self.assertIn('abandoned',[x['event'] for x in e.audit('r')]); self.assertTrue(e.verify_ledger('r'))
    def test_error(self):
        with Engine() as e: self.assertEqual(e.execute([task(fn=lambda _:1/0)],'r')['status'],'verification_failed')
    def test_invalid_json(self):
        with Engine() as e: self.assertEqual(e.execute([task(fn=lambda _:float('nan'))],'r')['status'],'verification_failed')
    def test_conflicting_invoice(self):
        with self.assertRaises(ValueError): compile_goal({'kind':'reconcile_invoices','rows':[{'id':'1','vendor':'a','cents':1},{'id':'1','vendor':'a','cents':2}]})
    def test_invoice(self):
        with Engine() as e:
            g=goal(3); r=run(e,g,'r'); self.assertEqual(r['status'],'verified'); self.assertEqual(r['outputs']['report']['total_cents'],sum({x['id']:x['cents'] for x in g['rows']}.values()))
    def test_context_learning(self):
        with Engine() as e:
            for i in range(60): run(e,goal(i),str(i),'fixed')
            a=next(t for t in compile_goal({'kind':'reconcile_invoices','rows':[{'id':'x','vendor':'a','cents':1}]}) if t.name=='dedup'); b=next(t for t in compile_goal({'kind':'reconcile_invoices','rows':[{'id':'x','vendor':'a','cents':1}]*2}) if t.name=='dedup')
            self.assertGreater(e.probability(a,a.strategies[0]),e.probability(b,b.strategies[0]))
    def test_model_adapter(self):
        from model_adapter import propose_goal
        g=goal(1)
        def fake(payload):
            self.assertNotIn('cents',str(payload)); return {'message':{'content':'{"kind":"reconcile_invoices"}'}}
        self.assertEqual(propose_goal('reconcile invoices',g['rows'],transport=fake),g)
        with self.assertRaises(ValueError): propose_goal('run code',g['rows'],transport=lambda p:{'message':{'content':'{"kind":"shell"}'}})
    def test_benchmark(self):
        b=benchmark(); self.assertTrue(all(x['verified']==200 for x in b.values())); self.assertLess(b['contextual']['cost_units'],b['global']['cost_units']); self.assertLess(b['contextual']['failed_attempts'],b['fixed']['failed_attempts'])
if __name__=='__main__': unittest.main()
