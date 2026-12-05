import unittest,json
from composer import EXAMPLE_PLAN,EXAMPLE_DATA
from mcp_review import catalog,review
from eval_planner import evaluate
class Adapters(unittest.TestCase):
    def test_mcp_catalog(self): self.assertFalse(catalog()['execution_exposed'])
    def test_mcp_review(self): self.assertTrue(review(EXAMPLE_PLAN,EXAMPLE_DATA)['requires_user_review'])
    def test_eval_mock(self):
        p={'nodes':[{'id':'result','tool':'count','inputs':['sales'],'params':{}}],'output':'result'}
        r=evaluate('mock',lambda _: {'message':{'content':json.dumps(p)}});self.assertEqual(r['cases'],5);self.assertEqual(r['correct'],1)
