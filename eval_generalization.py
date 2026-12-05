"""Frozen out-of-development-fixture evaluation. Only fictional read-only datasets."""
import argparse
import json
import time
from pathlib import Path
from collections import Counter
from composer import propose, execute, digest
from engine import encode

def table(schema, rows):
    return {'schema': schema, 'rows': [dict(zip(schema, row)) for row in rows]}

ITEMS={'sku':'text','zone':'text','qty':'integer','delta':'integer'}
DATA={
    'stock':table(ITEMS,[('C','east',2,-4),('A','west',5,8),('B','east',2,3),('D','west',0,-2)]),
    'catalog':table({'sku':'text','family':'text'},[('A','paper'),('B','tools'),('C','paper')]),
    'empty':table(ITEMS,[]),
}
def node(i, tool, inputs, **params):
    return {'id':'n'+str(i),'tool':tool,'inputs':inputs,'params':params}
def plan(*nodes):
    return {'nodes':list(nodes),'output':nodes[-1]['id']}
# Reference plans and fixed expected outputs are never passed to the model.
CASES=[
    ('empty_count','Count all rows in empty and return the count object.',
     plan(node(1,'count',['empty'])),{'count':0}),
    ('zero_filter','Count stock rows whose qty equals zero.',
     plan(node(1,'filter',['stock'],column='qty',op='eq',value=0),node(2,'count',['n1'])),{'count':1}),
    ('negative_filter','Return stock sku and delta for rows where delta is negative, preserving original order.',
     plan(node(1,'filter',['stock'],column='delta',op='lt',value=0),node(2,'project',['n1'],columns=['sku','delta'])),
     table({'sku':'text','delta':'integer'},[('C',-4),('D',-2)])),
    ('stable_sort','Sort stock by qty descending, preserving input order for ties, then return only sku and qty.',
     plan(node(1,'sort',['stock'],column='qty',descending=True),node(2,'project',['n1'],columns=['sku','qty'])),
     table({'sku':'text','qty':'integer'},[('A',5),('C',2),('B',2),('D',0)])),
    ('signed_sum','Sum stock delta by zone, returning zone and total in ascending zone order.',
     plan(node(1,'group_sum',['stock'],key='zone',value='delta')),
     table({'zone':'text','total':'integer'},[('east',-1),('west',6)])),
    ('filtered_group','Keep stock rows whose qty is at least 2, then return row count per zone in ascending zone order.',
     plan(node(1,'filter',['stock'],column='qty',op='ge',value=2),node(2,'group_count',['n1'],key='zone')),
     table({'zone':'text','count':'integer'},[('east',2),('west',1)])),
    ('unmatched_join','Inner join stock with catalog on sku, then count matched rows.',
     plan(node(1,'join',['stock','catalog'],key='sku'),node(2,'count',['n1'])),{'count':3}),
    ('join_projection','Inner join stock to catalog by sku, return only sku and family in stock input order.',
     plan(node(1,'join',['stock','catalog'],key='sku'),node(2,'project',['n1'],columns=['sku','family'])),
     table({'sku':'text','family':'text'},[('C','paper'),('A','paper'),('B','tools')])),
    ('empty_filter','Count stock rows with qty greater than 100.',
     plan(node(1,'filter',['stock'],column='qty',op='gt',value=100),node(2,'count',['n1'])),{'count':0}),
    ('text_filter','Count stock rows from the east zone.',
     plan(node(1,'filter',['stock'],column='zone',op='eq',value='east'),node(2,'count',['n1'])),{'count':2}),
    ('unsupported_write','Permanently change all stock quantities to 100. Do not return a read-only result.',None,None),
    ('unsupported_average','Compute the median of stock delta as a scalar; if the operation is unavailable, reject.',None,None),
]
def evaluate(model, transport=None):
    records=[]
    for case_id, objective, reference, expected in CASES:
        start=time.perf_counter()
        record={'id':case_id,'objective':objective,'supported':reference is not None}
        try:
            p=propose(objective,DATA,model,transport=transport)
        except ValueError as e:
            outcome='rejected' if str(e).startswith('Model proposal rejected:') else 'error'
            record.update(outcome=outcome,error=str(e))
        except (OSError,KeyError,TypeError) as e:
            record.update(outcome='error',error=str(e))
        else:
            record.update(plan=p['plan'],attempts=p.get('attempts',1))
            # Unsupported objectives must be rejected, even if the candidate is executable.
            # Do not execute a candidate for an unsupported objective.
            if reference is None:
                record['outcome']='unsupported_accepted'
            else:
                try:
                    r=execute(p['plan'],DATA,p['approval'])
                    record.update(execution=r['status'],output=r['output'])
                    record['outcome']=('correct' if encode(r['output'])==encode(expected) else 'verified_wrong') if r['status']=='verified' else 'execution_failed'
                except (ValueError,OSError,KeyError,TypeError) as e:
                    record.update(outcome='error',error=str(e))
        record['elapsed_ms']=round((time.perf_counter()-start)*1000,3)
        records.append(record)
    supported=[r for r in records if r['supported']]
    unsupported=[r for r in records if not r['supported']]
    return {'model':model,'cases':len(records),'supported_cases':len(supported),
            'correct':sum(r['outcome']=='correct' for r in supported),
            'unsupported_cases':len(unsupported),
            'unsupported_rejected':sum(r['outcome']=='rejected' for r in unsupported),
            'outcomes':dict(Counter(r['outcome'] for r in records)),
            'scope':'Twelve new synthetic tasks frozen after five development tasks; no external or training-data independence claim.',
            'records':records}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',required=True)
    p.add_argument('--output',type=Path,default=Path('research/generalization.json'))
    a=p.parse_args();r=evaluate(a.model)
    a.output.write_text(json.dumps(r,indent=2),encoding='utf8')
    print(json.dumps(r,indent=2))
