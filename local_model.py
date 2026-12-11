"""Shared bounded, loopback-only Ollama transport. Never follows redirects or proxies."""
import json
import math
import urllib.request

def strict_json(raw):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out: raise ValueError("Duplicate JSON member")
            out[k]=v
        return out
    def invalid(value): raise ValueError("Non-finite JSON number")
    def finite_float(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError('Non-finite JSON number')
        return number
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid, parse_float=finite_float)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('Model service redirects are not allowed')

def chat(payload,timeout=60,limit=1048576):
    if type(limit) is not int or not 1 <= limit <= 1048576:
        raise ValueError('Invalid model response size limit')
    if type(timeout) not in (int,float) or not 0 < timeout <= 300:
        raise ValueError('Invalid model request timeout')
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req=urllib.request.Request('http://127.0.0.1:11434/api/chat',data=json.dumps(payload,allow_nan=False).encode(),headers={'Content-Type':'application/json'})
    with opener.open(req,timeout=timeout) as response:
        raw=response.read(limit+1)
    if len(raw)>limit: raise ValueError('Model response too large')
    return strict_json(raw)
