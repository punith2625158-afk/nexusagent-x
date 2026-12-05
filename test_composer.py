import json, tempfile, unittest, random
from pathlib import Path
from unittest.mock import patch
import composer as c
from engine import clone

class CompositionTests(unittest.TestCase):
    def setUp(self): self.p=clone(c.EXAMPLE_PLAN); self.d=clone(c.EXAMPLE_DATA)
    def run_plan(self,p=None,d=None,budget=100,**kwargs):
        p=p if p is not None else self.p; d=d if d is not None else self.d
        return c.execute(p,d,c.digest(p,d,budget),budget,**kwargs)
    def single(self,tool,params,inputs=None): return {'nodes':[{'id':'result','tool':tool,'params':params,'inputs':inputs or ['sales']}],'output':'result'}
    def test_example(self):
        r=self.run_plan(); self.assertEqual(r['status'],'verified'); self.assertTrue(r['ledger_valid']); self.assertEqual(r['output']['ranked']['rows'],[{'region':'South','total':1400},{'region':'North','total':400}]); self.assertEqual(r['output']['by_category']['rows'],[{'category':'Hardware','count':2},{'category':'Software','count':1}])
    def test_order_independent(self):
        self.p['nodes'].reverse(); self.assertEqual(self.run_plan()['status'],'verified')
    def test_project(self): self.assertEqual(self.run_plan(self.single('project',{'columns':['region']}))['output']['schema'],{'region':'text'})
    def test_count(self): self.assertEqual(self.run_plan(self.single('count',{}))['output'],{'count':4})
    def test_empty(self):
        self.d['sales']['rows']=[]; self.assertEqual(self.run_plan()['output']['ranked']['rows'],[])
    def test_stable_sort(self):
        r=self.run_plan(self.single('sort',{'column':'region','descending':True})); self.assertEqual([x['product'] for x in r['output']['rows']],['A','B','B','A'])
    def test_invalid_tool(self):
        self.p['nodes'][0]['tool']='shell'; self.assertRaises(ValueError,c.digest,self.p,self.d,100)
    def test_cycle(self):
        self.p['nodes'][0]['inputs']=['report']; self.assertRaises(ValueError,c.validate,self.p,self.d)
    def test_unknown_dependency(self):
        self.p['nodes'][0]['inputs']=['missing']; self.assertRaises(ValueError,c.validate,self.p,self.d)
    def test_unused_node(self):
        self.p['nodes'].append({'id':'unused','tool':'count','inputs':['sales'],'params':{}}); self.assertRaises(ValueError,c.validate,self.p,self.d)
    def test_invalid_type(self):
        self.p['nodes'][0]['params']['value']=True; self.assertRaises(ValueError,c.validate,self.p,self.d)
    def test_invalid_cell(self):
        self.d['sales']['rows'][0]['units']=False; self.assertRaises(ValueError,c.validate,self.p,self.d)
    def test_sql_identifier_injection(self):
        self.p['nodes'][0]['params']['column']='units; DROP TABLE a'; self.assertRaises(ValueError,c.validate,self.p,self.d)
    def test_literal_injection_stays_data(self):
        payload="'; DROP TABLE a; --"; self.d['sales']['rows'][0]['region']=payload
        r=self.run_plan(self.single('filter',{'column':'region','op':'eq','value':payload})); self.assertEqual(len(r['output']['rows']),1)
    def test_case_collision(self):
        self.d['sales']['schema']['Region']='text'; self.assertRaises(ValueError,c.validate,self.p,self.d)
    def test_duplicate_join_key_rejected(self):
        self.d['products']['rows']*=2; r=self.run_plan(); self.assertEqual(r['status'],'verification_failed'); self.assertIsNone(r['output'])
    def test_approval_data_change(self):
        a=c.digest(self.p,self.d,100); self.d['sales']['rows'][0]['units']=99; self.assertRaises(ValueError,c.execute,self.p,self.d,a)
    def test_approval_plan_change(self):
        a=c.digest(self.p,self.d,100); self.p['nodes'][0]['params']['value']=0; self.assertRaises(ValueError,c.execute,self.p,self.d,a)
    def test_approval_budget_change(self): self.assertRaises(ValueError,c.execute,self.p,self.d,c.digest(self.p,self.d,100),99)
    def test_budget_fail_closed(self):
        r=self.run_plan(budget=3); self.assertEqual(r['status'],'budget_exhausted'); self.assertIsNone(r['output']); self.assertLessEqual(r['cost'],3)
    def test_pause_resume(self):
        with tempfile.TemporaryDirectory() as td:
            db=str(Path(td)/'state.db'); r=self.run_plan(db=db,run_id='resume',max_new_tasks=2); self.assertEqual(r['status'],'paused'); r=self.run_plan(db=db,run_id='resume'); self.assertEqual(r['status'],'verified'); self.assertEqual(r['cost'],8)
    def test_model_only_gets_schema(self):
        self.d['sales']['rows'][0]['region']='VERY_PRIVATE_ROW'
        def fake(payload):
            self.assertNotIn('VERY_PRIVATE_ROW',json.dumps(payload)); return {'message':{'content':json.dumps(self.p)}}
        r=c.propose('summarize sales',self.d,'local-test',transport=fake); self.assertTrue(r['requires_user_confirmation']); self.assertEqual(r['approval'],c.digest(self.p,self.d,100))
    def test_malicious_model(self):
        self.p['nodes'][0]['tool']='exec'; self.assertRaises(ValueError,c.propose,'run arbitrary code',self.d,'local-test',transport=lambda _: {'message':{'content':json.dumps(self.p)}})
    def test_bad_json(self): self.assertRaises(ValueError,c.propose,'a',self.d,'local-test',transport=lambda _: {'message':{'content':'not-json'}})
    def test_disagreement_rejects(self):
        real=c.sql_compute
        def broken(n,ctx):
            out=real(n,ctx)
            if n['tool']=='count': return {'count':999}
            return out
        with patch.object(c,'sql_compute',broken):
            r=self.run_plan(self.single('count',{})); self.assertEqual(r['status'],'verification_failed'); self.assertIsNone(r['output'])
    def test_randomized_sums(self):
        rng=random.Random(123); p=self.single('group_sum',{'key':'region','value':'cents'})
        for _ in range(20):
            rows=[{'region':rng.choice(['A','B','C']),'product':'P','units':1,'cents':rng.randint(-1000,1000)} for i in range(rng.randint(0,40))]; self.d['sales']['rows']=rows
            r=self.run_plan(p); expected={k:sum(x['cents'] for x in rows if x['region']==k) for k in {x['region'] for x in rows}}; self.assertEqual(r['output']['rows'],[{'region':k,'total':v} for k,v in sorted(expected.items())])
if __name__=='__main__': unittest.main()
