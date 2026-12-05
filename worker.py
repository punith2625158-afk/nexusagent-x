"""Registered deterministic worker operations. No arbitrary code or command input."""
import json, sys, time, os

def operation(name,data):
    if name=='sum': return sum(data)
    if name=='bounded_sum':
        if len(data)>16: raise ValueError('worker capacity exceeded')
        return sum(data)
    if name=='slow': time.sleep(10); return sum(data)
    if name=='crash': os._exit(23)
    if name=='corrupt': return sum(data)+1
    raise ValueError('Unregistered operation')

if __name__=='__main__':
    try:
        request=json.loads(sys.stdin.read(262145))
        if set(request)!={'op','data'} or not isinstance(request['data'],list) or len(request['data'])>4096 or any(type(x) is not int or abs(x)>10**9 for x in request['data']): raise ValueError('Invalid data')
        print(json.dumps(operation(request['op'],request['data']),allow_nan=False))
    except Exception as e:
        print(type(e).__name__,file=sys.stderr); sys.exit(1)
