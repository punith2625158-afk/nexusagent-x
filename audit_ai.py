"""Ollama report-view proposals; no financial records are sent to the model."""
import json, urllib.request
from local_model import strict_json
from cash_audit import VIEWS

def propose_view(objective,model,transport=None):
    if not isinstance(objective,str) or not 1<=len(objective.strip())<=2000 or not isinstance(model,str) or not 1<=len(model)<=100: raise ValueError('Invalid objective or model')
    if transport is None:
        from local_model import chat
        transport=lambda payload: chat(payload,timeout=45,limit=65536)
    data=transport({'model':model,'stream':False,'format':{'type':'object','properties':{'view':{'enum':list(VIEWS)+['unsupported']}},'required':['view'],'additionalProperties':False},'options':{'temperature':0},'messages':[{'role':'system','content':'Choose only the invoice audit report view requested: '+','.join(VIEWS)+'. Return unsupported for other requests. No actions or code.'},{'role':'user','content':objective}]})
    try: d=strict_json(data['message']['content'])
    except (ValueError,KeyError,TypeError) as e: raise ValueError('Invalid model response') from e
    if not isinstance(d,dict) or set(d)!={'view'} or d['view'] not in (*VIEWS,'unsupported'): raise ValueError('Invalid model proposal')
    return {'view':None if d['view']=='unsupported' else d['view'],'requires_user_confirmation':True}

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('objective');p.add_argument('--model',required=True);a=p.parse_args();print(json.dumps(propose_view(a.objective,a.model),indent=2))
