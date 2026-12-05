import unittest,json
from composer import EXAMPLE_PLAN,EXAMPLE_DATA,propose,digest
from mcp_review import catalog,review
from eval_planner import evaluate
class Adapters(unittest.TestCase):
    def test_mcp_catalog(self): self.assertFalse(catalog()['execution_exposed'])
    def test_mcp_review(self): self.assertTrue(review(EXAMPLE_PLAN,EXAMPLE_DATA)['requires_user_review'])
    def test_eval_mock(self):
        p={'nodes':[{'id':'result','tool':'count','inputs':['sales'],'params':{}}],'output':'result'}
        r=evaluate('mock',lambda _: {'message':{'content':json.dumps(p)}});self.assertEqual(r['cases'],5);self.assertEqual(r['correct'],1)

    def test_bounded_planner_repair(self):
        calls=[]
        valid={'nodes':[{'id':'n1','tool':'count','inputs':['sales'],'params':{}}],'output':'n1'}
        def transport(payload):
            calls.append(payload)
            plan={'nodes':[],'output':''} if len(calls)==1 else valid
            return {'message':{'content':json.dumps(plan)}}
        result=propose('Count sales',EXAMPLE_DATA,'mock',transport=transport)
        self.assertEqual(len(calls),2)
        self.assertIn('Invalid node count',calls[1]['messages'][-1]['content'])
        self.assertEqual(result['approval'],digest(valid,EXAMPLE_DATA,100))
        self.assertEqual(result['attempts'],2)
        self.assertTrue(result['requires_user_confirmation'])
    def test_repair_limit(self):
        calls=[]
        def transport(payload):
            calls.append(payload)
            return {'message':{'content':'{"nodes":[],"output":""}'}}
        with self.assertRaisesRegex(ValueError,'Model proposal rejected'):
            propose('Count sales',EXAMPLE_DATA,'mock',transport=transport)
        self.assertEqual(len(calls),2)
    def test_no_retry_on_transport_failure(self):
        calls=[]
        def transport(payload):
            calls.append(payload)
            raise OSError('offline')
        with self.assertRaises(OSError):
            propose('Count sales',EXAMPLE_DATA,'mock',transport=transport)
        self.assertEqual(len(calls),1)
