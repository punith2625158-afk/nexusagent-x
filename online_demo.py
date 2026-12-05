"""Run an individual trusted aggregation fixture with persistent online learning."""
import argparse, json
from pathlib import Path
from dataclasses import asdict
from continual import Learner, calibrate
from vase import Case, cases, execute

def main():
    p=argparse.ArgumentParser(); p.add_argument('--state',default='local_online_state.json'); p.add_argument('--case',default='example_online_case.json'); p.add_argument('--budget',type=int,default=10000); p.add_argument('--drift',action='store_true',help='Experimental reset policy for NEW state only'); a=p.parse_args()
    path=Path(a.state); learner=Learner.load(path) if path.exists() else Learner(calibrate(cases(505,180))[0],a.drift)
    fixture=json.loads(Path(a.case).read_text(encoding='utf8')); fixture['values']=tuple(fixture['values']); c=Case(**fixture)
    plan=learner.select(c.context); result=execute(plan,c,budget=a.budget,trace=True); learner.observe(c.context,plan,len(c.values),result); learner.save(path)
    print(json.dumps({'policy':'experimental_reset' if learner.drift else 'discounted_bandit','plan':asdict(plan),'outcome':result,'observations':learner.step,'alarms':learner.alarms[-3:]},indent=2))
if __name__=='__main__': main()
