import unittest, tempfile, subprocess
from pathlib import Path
from engine import Engine, Task, Strategy
from repair_workflow import compile_sum, version
from workers import invoke

class RepairTests(unittest.TestCase):
    def execute(self,e,nums,mode='repair',fault='capacity',**kw):
        return e.execute(compile_sum(nums,mode,fault), 'r',version=version(nums,mode,fault),**kw)
    def test_dynamic_repair(self):
        with Engine() as e:
            nums=list(range(40)); r=self.execute(e,nums)
            self.assertEqual(r['status'],'verified'); self.assertEqual(r['outputs']['report'],{'total':sum(nums)})
            self.assertEqual(r['total'],6); self.assertEqual(sum(x['event']=='graph_repair' for x in e.audit('r')),1)
    def test_repair_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'db'; nums=list(range(40))
            with Engine(p) as e: self.assertEqual(self.execute(e,nums,budget=4)['status'],'budget_exhausted')
            with Engine(p) as e:
                r=self.execute(e,nums,budget=20); self.assertEqual(r['status'],'verified'); self.assertEqual(r['cost'],8)
                self.assertEqual(sum(x['event']=='graph_repair' for x in e.audit('r')),1); self.assertTrue(e.verify_ledger('r'))
                self.assertEqual(sum(x['event']=='reserved' and x['task']=='load' for x in e.audit('r')),1)
    def test_worker_crash(self):
        with self.assertRaises(subprocess.CalledProcessError): invoke('crash',[1])
        with Engine() as e: self.assertEqual(self.execute(e,[1,2],fault='crash')['status'],'verified')
    def test_timeout(self):
        with self.assertRaises(subprocess.TimeoutExpired): invoke('slow',[1],timeout=.1)
        with Engine() as e: self.assertEqual(self.execute(e,[1,2],fault='timeout')['status'],'verified')
    def test_corruption(self):
        with Engine() as e:
            self.assertEqual(self.execute(e,[2,4],fault='corrupt')['outputs']['report']['total'],6)
            self.assertIn('rejected',[x['event'] for x in e.audit('r')])
    def test_no_repair_on_budget(self):
        with Engine() as e:
            r=self.execute(e,[1,2],budget=1); self.assertEqual(r['status'],'budget_exhausted'); self.assertNotIn('graph_repair',[x['event'] for x in e.audit('r')])
    def test_original_acceptance_preserved(self):
        fix=Task('x',(),(Strategy('fix',1,lambda _:2),),lambda o,c:True)
        t=Task('x',(),(Strategy('bad',1,lambda _:0),),lambda o,c:o==1,repair=(fix,))
        with Engine() as e: self.assertEqual(e.execute([t],'r')['status'],'verification_failed')
    def test_unknown_tool(self):
        with self.assertRaises(ValueError): invoke('shell',[])
    def test_bad_repair(self):
        t=Task('x',(),(Strategy('s',1,lambda _:0),),lambda o,c:False,repair=(Task('y',(),(Strategy('s',1,lambda _:0),),lambda o,c:True),))
        with Engine() as e:
            with self.assertRaises(ValueError): e.execute([t],'r')
    def test_no_need_for_repair(self):
        with Engine() as e:
            self.assertEqual(self.execute(e,[1,2])['cost'],4); self.assertNotIn('graph_repair',[x['event'] for x in e.audit('r')])
