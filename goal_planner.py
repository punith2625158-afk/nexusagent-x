"""Bounded natural-language-to-typed-goal proposals; never executes them automatically."""
import json, urllib.request
from local_model import strict_json
from nexus import compile_request, EXAMPLES

SCHEMA={'type':'object','properties':{'kind':{'enum':list(EXAMPLES)+['unsupported']},'payload':{'type':'string','description':'JSON object with the fields required by this goal, excluding kind'}},'required':['kind','payload'],'additionalProperties':False}

def plan(objective,model,transport=None):
    if not isinstance(objective,str) or not 1<=len(objective.strip())<=12000 or not isinstance(model,str) or not 1<=len(model)<=100: raise ValueError('Invalid objective/model')
    if transport is None:
        from local_model import chat
        transport=chat
    templates={k:{f:v for f,v in g.items() if f!='kind'} for k,g in EXAMPLES.items()}
    system='Translate explicitly provided data into one supported goal. Do not fabricate missing data. If data are missing or the request is unsupported, return kind unsupported and payload "{}". Never execute or generate code. Payload is a JSON object encoded as a string. Examples of field shapes: '+json.dumps(templates)+' For aggregation use fault capacity; other faults are test-only.'
    response=transport({'model':model,'stream':False,'format':SCHEMA,'options':{'temperature':0},'messages':[{'role':'system','content':system},{'role':'user','content':objective}]})
    try:
        d=strict_json(response['message']['content'])
        if not isinstance(d,dict) or set(d)!={'kind','payload'} or not isinstance(d['payload'],str): raise ValueError('Invalid proposal')
        if d['kind']=='unsupported': return {'goal':None,'requires_user_confirmation':True}
        payload=strict_json(d['payload'])
        if not isinstance(payload,dict) or 'kind' in payload: raise ValueError('Invalid payload')
        g={'kind':d['kind'],**payload}; compile_request(g)
        if g['kind']=='aggregate' and g['fault']!='capacity': raise ValueError('Test-only fault')
    except (KeyError,TypeError,ValueError,AssertionError) as e: raise ValueError('Invalid model goal proposal') from e
    return {'goal':g,'requires_user_confirmation':True,'warning':'Review all values against your original objective; structural validation does not guarantee semantic accuracy.'}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('objective'); p.add_argument('--model',required=True); a=p.parse_args(); print(json.dumps(plan(a.objective,a.model),indent=2))
