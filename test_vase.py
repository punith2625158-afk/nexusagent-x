import unittest, tempfile, json
from pathlib import Path
from vase import *
from vase_bridge import compile_policy
from engine import Engine

class VASETests(unittest.TestCase):
    def test_invalid_dsl(self):
        for args in [(1,2),(8,5),(True,2),(8,False),(1000000,3)]:
            with self.assertRaises(ValueError): Plan(*args)
    def test_recursive_capacity_repair(self):
        c=Case('edge',tuple(range(-10,40)),1)
        r=execute(Plan(96,4),c,trace=True)
        self.assertEqual(r['result'],sum(c.values)); self.assertGreater(r['repairs'],0)
    def test_corrupt_singleton(self):
        r=execute(Plan(8,2),Case('edge',(-3,),1,True),trace=True)
        self.assertEqual(r['result'],-3); self.assertEqual(r['failures'],1)
        self.assertIn('scalar_fallback',[e['event'] for e in r['events']])
    def test_budget_fail_closed(self):
        for b in [0,1,10,20,50]:
            r=execute(Plan(96,2),Case('edge',tuple(range(50)),1),b)
            self.assertEqual(r['status'],'budget_exhausted'); self.assertIsNone(r['result']); self.assertLessEqual(r['cost'],b)
    def test_router_does_not_observe_capacity(self):
        policy={'default':Plan(8,2),'edge':Plan(4,2)}
        self.assertEqual(choose(policy,Case('edge',(1,),1)),choose(policy,Case('edge',(9,),99,True)))
    def test_discovery(self):
        global_p,ctx,n=discover(cases(10,30)); self.assertEqual(n,27); self.assertEqual(set(ctx),set(CONTEXTS)|{'default'})
        self.assertEqual(global_p,discover(cases(10,30))[0])
    def test_equal_candidate_not_promoted(self):
        p={'default':Plan(8,2)}; chosen,gate=promote(p,p,cases(11,12)); self.assertFalse(gate['promoted']); self.assertEqual(chosen,p)
    def test_policy_roundtrip_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'policy.json'; p={'default':Plan(8,2),'edge':Plan(4,2)}
            save_policy(path,p,{}); self.assertEqual(load_policy(path),p)
            obj=json.loads(path.read_text()); obj['payload']['policy']['default']['chunk']=16; path.write_text(json.dumps(obj))
            with self.assertRaises(ValueError): load_policy(path)
    def test_seeds(self):
        a=cases(101,9); b=cases(202,9); self.assertEqual(fingerprint(a),fingerprint(cases(101,9))); self.assertNotEqual(fingerprint(a),fingerprint(b))
        self.assertTrue(set(a).isdisjoint(b))
    def test_pair_validation(self):
        with self.assertRaises(ValueError): paired_lower([{'cost':1}],[])
    def test_bridge_resume(self):
        c=Case('edge',tuple(range(30)),4,True); p={'default':Plan(8,2)}; tasks,v=compile_policy(c,p)
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'runs.db'
            with Engine(db) as e: a=e.execute(tasks,'a',10000,version=v)
            with Engine(db) as e:
                b=e.execute(tasks,'a',10000,version=v); self.assertTrue(e.verify_ledger('a'))
            self.assertEqual(a,b); self.assertEqual(a['outputs']['vase_aggregate']['result'],sum(c.values))
    def test_bridge_insufficient_budget(self):
        tasks,v=compile_policy(Case('edge',(1,2,3),1),{'default':Plan(8,2)},10)
        with Engine() as e: r=e.execute(tasks,'a',budget=10,version=v)
        self.assertNotEqual(r['status'],'verified'); self.assertEqual(r['outputs'],{})
    def test_all_plans_verify_on_small_cases(self):
        for c in cases(22,9):
            for chunk in SIZES:
                for split in SPLITS:
                    r=execute(Plan(chunk,split),c)
                    self.assertEqual(r['result'],sum(c.values)); self.assertEqual(r['status'],'verified')

if __name__=='__main__': unittest.main()
