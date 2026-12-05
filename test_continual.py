import json, tempfile, unittest
from pathlib import Path
from continual import Learner, ARMS, armkey, loss, stream, run_policy, summary, calibrate
from vase import CONTEXTS, Plan, Case, execute, cases

def priors():
    return {ctx:{armkey(p):1+p.chunk/100+p.split/100 for p in ARMS} for ctx in CONTEXTS}

class ContinualTests(unittest.TestCase):
    def test_calibration_counts(self):
        p,info=calibrate(cases(15,9)); self.assertEqual(info['evaluations'],9*27); self.assertGreater(info['cost_units'],0); self.assertEqual(set(p),set(CONTEXTS))
    def test_selected_arm_is_bounded(self):
        l=Learner(priors()); self.assertIn(l.select('edge'),ARMS)
    def test_selected_observation_updates(self):
        l=Learner(priors(),False); p=l.select('edge'); before=l.stats['edge'][armkey(p)][0]; l.observe('edge',p,10,{'cost':100,'status':'verified'}); self.assertGreater(l.stats['edge'][armkey(p)][0],before)
    def test_context_independence(self):
        l=Learner(priors(),False); p=l.select('edge'); before=json.dumps(l.stats['large']); l.observe('edge',p,10,{'cost':100,'status':'verified'}); self.assertEqual(before,json.dumps(l.stats['large']))
    def test_drift_alarm_and_fallback(self):
        l=Learner(priors()); p=l.select('edge'); l.observe('edge',p,10,{'cost':200,'status':'verified'}); self.assertEqual(len(l.alarms),1); self.assertEqual(l.select('edge').chunk,4); self.assertEqual(len(l.archive['edge']),1)
    def test_verification_failure_penalty(self):
        self.assertGreater(loss({'cost':1,'status':'budget_exhausted'},10),100)
    def test_no_reset_baseline(self):
        l=Learner(priors(),False); p=l.select('edge'); l.observe('edge',p,10,{'cost':200,'status':'verified'}); self.assertFalse(l.alarms)
    def test_cooldown_finishes(self):
        l=Learner(priors()); l.observe('edge',l.select('edge'),10,{'cost':200,'status':'verified'});
        for _ in range(3): l.observe('edge',l.select('edge'),10,{'cost':10,'status':'verified'})
        self.assertEqual(l.cool['edge'],0)
    def test_checkpoint_replay(self):
        l=Learner(priors()); l.observe('edge',l.select('edge'),10,{'cost':200,'status':'verified'})
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'state.json'; l.save(p); r=Learner.load(p); self.assertEqual(l.stats,r.stats); self.assertEqual(l.select('edge'),r.select('edge')); self.assertEqual(l.archive,r.archive); self.assertEqual(l.step,r.step)
            row={'cost':24,'status':'verified'}; l.observe('edge',l.select('edge'),10,row); r.observe('edge',r.select('edge'),10,row); self.assertEqual(l.stats,r.stats)
    def test_corrupt_checkpoint_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'state.json'; Learner(priors()).save(p); e=json.loads(p.read_text()); e['payload']['step']=999; p.write_text(json.dumps(e)); self.assertRaises(ValueError,Learner.load,p)
    def test_stream_reproducible(self): self.assertEqual(stream(55,9),stream(55,9))
    def test_stream_verified(self):
        data=stream(55,9); rows=run_policy(data,{'default':Plan(8,2)},Learner(priors(),False)); self.assertEqual(summary(rows)['verified'],27)
    def test_no_hidden_capacity_in_selection(self):
        l=Learner(priors()); a=Case('edge',(1,2,3),1); b=Case('edge',(1,2,3),3); self.assertEqual(l.select(a.context),l.select(b.context))
    def test_budget_verification_failure_visible(self):
        l=Learner(priors()); p=l.select('edge'); row=execute(p,Case('edge',(1,2,3),1),budget=0); l.observe('edge',p,3,row); self.assertEqual(l.alarms[-1]['reason'],'verification'); self.assertIsNone(row['result'])
