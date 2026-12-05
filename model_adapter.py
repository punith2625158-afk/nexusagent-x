"""Optional local Ollama goal proposal. The model never receives invoice data or executes tools."""
import json, urllib.request
from local_model import strict_json
from workflows import compile_goal


def propose_goal(objective, rows, model='qwen2.5:3b', transport=None):
    if not isinstance(objective,str) or not objective.strip() or len(objective)>2000: raise ValueError('Invalid objective')
    if transport is None:
        from local_model import chat
        transport=chat
    response=transport({'model':model,'stream':False,'format':'json','messages':[{'role':'system','content':'Classify the user objective. Return exactly a JSON object with kind equal to reconcile_invoices if the user wants invoice reconciliation or unsupported otherwise. Do not add fields or execute anything.'},{'role':'user','content':objective}]})
    proposed=strict_json(response['message']['content'])
    if proposed!={'kind':'reconcile_invoices'}: raise ValueError('Unsupported or malformed model proposal')
    goal={'kind':'reconcile_invoices','rows':rows}; compile_goal(goal)
    return goal
