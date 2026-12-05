import unittest
import json
from eval_generalization import CASES, DATA, evaluate
from composer import execute, digest

class GeneralizationTests(unittest.TestCase):
    def test_reference_outputs(self):
        for name,objective,plan,expected in CASES:
            if plan is not None:
                with self.subTest(case=name):
                    result=execute(plan,DATA,digest(plan,DATA,100))
                    self.assertEqual(result['status'],'verified')
                    self.assertEqual(result['output'],expected)
    def test_rejected_unsupported_and_supported_separated(self):
        r=evaluate('mock',lambda _: {'message':{'content':'{"nodes":[],"output":""}'}})
        self.assertEqual(r['correct'],0)
        self.assertEqual(r['unsupported_rejected'],2)
        self.assertEqual(r['outcomes'],{'rejected':12})
    def test_unsupported_accepted_not_counted_correct(self):
        plan={'nodes':[{'id':'n1','tool':'count','inputs':['stock'],'params':{}}],'output':'n1'}
        r=evaluate('mock',lambda _: {'message':{'content':json.dumps(plan)}})
        self.assertEqual(r['unsupported_rejected'],0)
        self.assertEqual(r['outcomes']['unsupported_accepted'],2)
        self.assertGreater(r['outcomes']['verified_wrong'],0)
