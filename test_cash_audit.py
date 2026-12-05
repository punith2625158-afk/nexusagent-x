import unittest, random, copy
from cash_audit import EXAMPLE, VIEWS, calculate, oracle, from_csv, validate
from nexus import run
from audit_ai import propose_view
class CashTests(unittest.TestCase):
    def test_expected(self):
        r=run(EXAMPLE,':memory:'); self.assertEqual(r['result']['status'],'verified'); o=r['result']['outputs']['report']; self.assertEqual(o['counts'],{'matched':1,'unpaid':1,'partial':1,'overpaid':1,'orphan':1}); self.assertEqual(o['totals'],{'invoiced_cents':1900,'payment_cents':1150,'applied_cents':1050,'orphan_cents':100,'outstanding_cents':900,'overpaid_cents':50})
    def test_all_views(self):
        for v in VIEWS:
            g={**EXAMPLE,'view':v}; self.assertEqual(calculate(g),oracle(g)); self.assertEqual(calculate(g,'scan'),oracle(g))
    def test_random(self):
        r=random.Random(765)
        for _ in range(40):
            g={'kind':'cash_audit','view':r.choice(VIEWS),'invoices':[{'id':str(i),'vendor':'v','cents':r.randrange(100)} for i in range(r.randrange(15))],'payments':[{'id':str(i),'invoice_id':str(r.randrange(20)),'cents':r.randrange(100)} for i in range(r.randrange(30))]}; self.assertEqual(calculate(g),oracle(g)); self.assertEqual(calculate(g,'scan'),oracle(g))
    def test_duplicate(self):
        g=copy.deepcopy(EXAMPLE); g['payments'].append(g['payments'][0]); self.assertRaises(ValueError,validate,g)
    def test_csv_invalid(self):
        for row in ['I,v,-1','I,v,1.5','I,v,NaN','I,v,4,extra']:
            self.assertRaises(ValueError,from_csv,'id,vendor,cents\n'+row+'\n','id,invoice_id,cents\n')
    def test_model_confirmation(self):
        self.assertEqual(propose_view('show partial','mock',lambda d:{'message':{'content':'{"view":"partial"}'}}),{'view':'partial','requires_user_confirmation':True})
    def test_model_rejects_extra(self):
        self.assertRaises(ValueError,propose_view,'run code','mock',lambda d:{'message':{'content':'{"view":"all","cmd":"run"}'}})
    def test_model_unsupported(self):
        self.assertIsNone(propose_view('send money','mock',lambda d:{'message':{'content':'{"view":"unsupported"}'}})['view'])
    def test_budget(self):
        self.assertEqual(run(EXAMPLE,':memory:',budget=1)['result']['status'],'budget_exhausted')
