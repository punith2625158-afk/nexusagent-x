"""Live Ollama planning evaluation with known expected results. Runs ONLY fixed fictional inputs.
Reports rejected/incorrect proposals separately; no automatic approval of user data.
"""
import argparse,json,time
from pathlib import Path
from composer import EXAMPLE_DATA, propose, execute
from engine import encode
CASES=[
 ('Count all sales rows; return a count object.',{'count':4}),
 ('Group sales by region and sum cents. Return a table with region and total, sorted by region ascending.',{'schema':{'region':'text','total':'integer'},'rows':[{'region':'North','total':600},{'region':'South','total':1400}]}),
 ('Filter sales to units greater than or equal to 2, then count the resulting rows. Return a count object.',{'count':3}),
 ('Join sales to products on product, then group by category and count. Return a table with category and count in ascending category order.',{'schema':{'category':'text','count':'integer'},'rows':[{'category':'Hardware','count':2},{'category':'Software','count':2}]}),
 ('Project only product and units from sales, keeping the original row order.',{'schema':{'product':'text','units':'integer'},'rows':[{'product':'A','units':3},{'product':'B','units':1},{'product':'B','units':4},{'product':'A','units':2}]}),
]
def evaluate(model,transport=None):
    records=[]
    for objective,expected in CASES:
        start=time.perf_counter();record={'objective':objective}
        try:
            p=propose(objective,EXAMPLE_DATA,model,transport=transport)
            r=execute(p['plan'],EXAMPLE_DATA,p['approval']);record.update(attempts=p.get('attempts',1),plan=p['plan'],execution=r['status'],correct=r['status']=='verified' and encode(r['output'])==encode(expected),output=r['output'])
        except (ValueError,OSError,KeyError,TypeError) as e:record.update(correct=False,error=str(e))
        record['elapsed_ms']=round((time.perf_counter()-start)*1000,3);records.append(record)
    return {'model':model,'cases':len(records),'correct':sum(r['correct'] for r in records),'scope':'Five known-answer tasks on fixed fictional data. Not a general intelligence benchmark. Automated execution limited to this read-only fixture.','records':records}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--output',type=Path,default=Path('research/live_planner.json'));a=p.parse_args();r=evaluate(a.model);a.output.write_text(json.dumps(r,indent=2),encoding='utf8');print(json.dumps(r,indent=2))
