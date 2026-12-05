import unittest, tempfile, json, random, copy
from pathlib import Path
from engine import Engine, Strategy, Task
from nexus import EXAMPLES, run, propose, compile_request
from symbolic import shortest, verify_path, allocation_dp, allocation_enum, verify_allocation

class FinalTests(unittest.TestCase):
    def test_four_workflows(self):
        for k,g in EXAMPLES.items():
            with self.subTest(k=k):
                r=run(g,':memory:'); self.assertEqual(r['result']['status'],'verified'); self.assertTrue(r['ledger_valid'])
    def test_path_certificate(self):
        g=EXAMPLES['shortest_path']; o=shortest(g,'heap'); self.assertEqual(o['distance'],4); self.assertTrue(verify_path(g,o)); o['distance']=5; self.assertFalse(verify_path(g,o))
    def test_unreachable(self):
        g=copy.deepcopy(EXAMPLES['shortest_path']); g['edges']=[]; o=shortest(g,'heap'); self.assertTrue(verify_path(g,o)); self.assertIsNone(o['distance']); o['labels']['A']=1; self.assertFalse(verify_path(g,o))
    def test_zero_cycle(self):
        g={'kind':'shortest_path','nodes':['a','b','c'],'edges':[['a','b',0],['b','a',0],['b','c',1]],'source':'a','target':'c'}
        for m in ['heap','relax']: self.assertTrue(verify_path(g,shortest(g,m)))
    def test_invalid_edge(self):
        g=copy.deepcopy(EXAMPLES['shortest_path']); g['edges'][0][2]=-1
        with self.assertRaises(ValueError): compile_request(g)
    def test_knapsack_optimality(self):
        g=EXAMPLES['allocate']; o=allocation_dp(g); self.assertEqual(o['value'],19); self.assertTrue(verify_allocation(g,o)); self.assertFalse(verify_allocation(g,{'ids':['C'],'value':14})); self.assertFalse(verify_allocation(g,{'ids':['A','A'],'value':16}))
    def test_seeded_oracles(self):
        rng=random.Random(5012)
        for _ in range(30):
            g={'kind':'allocate','capacity':rng.randrange(15),'items':[{'id':str(i),'weight':rng.randint(1,8),'value':rng.randint(0,25)} for i in range(8)]}
            self.assertEqual(allocation_dp(g)['value'],allocation_enum(g)['value'])
            self.assertTrue(verify_allocation(g,allocation_dp(g)))
    def test_resume_and_goal_binding(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'db'; g=EXAMPLES['allocate']; a=run(g,p,60,'r',max_new_tasks=1); self.assertEqual(a['result']['status'],'paused'); b=run(g,p,60,'r'); self.assertEqual(b['result']['status'],'verified'); self.assertEqual(len([e for e in b['audit'] if e['event']=='reserved' and e['task']=='input']),1)
            with self.assertRaises(ValueError): run(EXAMPLES['shortest_path'],p,60,'r')
    def test_discounted_learns(self):
        with Engine() as e:
            t=Task('learn',(),(Strategy('bad',1,lambda _:0),Strategy('good',1,lambda _:1)),lambda x,c:x==1)
            self.assertEqual(e.execute([t],'1',policy='discounted')['cost'],2)
            self.assertEqual(e.execute([t],'2',policy='discounted')['cost'],1)
    def test_proposal_consensus(self):
        def mock(p): return {'message':{'content':json.dumps({'kind':'allocate' if p['model']!='c' else 'shortest_path'})}}
        self.assertEqual(propose('allocate resources',['a','b','c'],mock)['kind'],'allocate'); self.assertIsNone(propose('allocate resources',['a','c'],mock)['kind'])
    def test_proposal_rejects_extra_fields(self):
        r=propose('run arbitrary code',['a'],lambda p:{'message':{'content':'{"kind":"allocate","cmd":"shell"}'}}); self.assertIsNone(r['kind'])
    def test_budget(self):
        r=run(EXAMPLES['allocate'],':memory:',1); self.assertEqual(r['result']['status'],'budget_exhausted'); self.assertEqual(r['result']['cost'],1)
