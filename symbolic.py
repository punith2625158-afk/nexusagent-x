"""Bounded symbolic solvers; no model-generated code. Proof checking separate from solving."""
import heapq, itertools
from engine import Task, Strategy, clone

def integer(x, lo, hi): return type(x) is int and lo<=x<=hi

def graph_input(g):
    if set(g)!={'kind','nodes','edges','source','target'}: raise ValueError('Graph fields: kind,nodes,edges,source,target')
    ns=g['nodes']; es=g['edges']
    if not isinstance(ns,list) or not 1<=len(ns)<=80 or any(not isinstance(n,str) or not 1<=len(n)<=40 for n in ns) or len(set(ns))!=len(ns): raise ValueError('Invalid nodes')
    if g['source'] not in ns or g['target'] not in ns or not isinstance(es,list) or len(es)>1000: raise ValueError('Invalid endpoints/edges')
    seen=set()
    for e in es:
        if not isinstance(e,list) or len(e)!=3 or e[0] not in ns or e[1] not in ns or not integer(e[2],0,1000000): raise ValueError('Expected nonnegative directed edges')
        if tuple(e[:2]) in seen: raise ValueError('Duplicate edge')
        seen.add(tuple(e[:2]))
    return clone(g)

def shortest(g, method):
    ns=g['nodes']; es=g['edges']; src=g['source']; dst=g['target']; dist={n:None for n in ns}; dist[src]=0; prev={}
    if method=='heap':
        adj={n:[] for n in ns}
        for u,v,w in es: adj[u].append((v,w))
        q=[(0,src)]
        while q:
            d,u=heapq.heappop(q)
            if dist[u]!=d: continue
            for v,w in adj[u]:
                if dist[v] is None or d+w<dist[v]: dist[v]=d+w; prev[v]=u; heapq.heappush(q,(d+w,v))
    else:
        for _ in range(len(ns)-1):
            changed=False
            for u,v,w in es:
                if dist[u] is not None and (dist[v] is None or dist[u]+w<dist[v]): dist[v]=dist[u]+w; prev[v]=u; changed=True
            if not changed: break
    path=[]
    if dist[dst] is not None:
        node=dst
        while node!=src:
            path.append(node); node=prev[node]
        path.append(src); path.reverse()
    return {'distance':dist[dst],'path':path,'labels':dist}

def verify_path(g,out):
    # Edge inequalities give a lower bound on EVERY possible source-target path.
    # A matching witness proves optimality. Reachable-set closure proves unreachability.
    if not isinstance(out,dict) or set(out)!={'distance','path','labels'}: return False
    d=out['labels']; p=out['path']; src=g['source']; dst=g['target']
    if not isinstance(d,dict) or set(d)!=set(g['nodes']) or any(v is not None and not integer(v,0,10**12) for v in d.values()) or d[src]!=0 or not isinstance(p,list): return False
    if out['distance']!=d[dst] or (out['distance'] is not None and type(out['distance']) is not int): return False
    for u,v,w in g['edges']:
        if d[u] is not None and (d[v] is None or d[v]>d[u]+w): return False
    if d[dst] is None: return p==[]
    if not p or p[0]!=src or p[-1]!=dst or any(n not in g['nodes'] for n in p) or len(set(p))!=len(p): return False
    edges={(u,v):w for u,v,w in g['edges']}
    return all((u,v) in edges for u,v in zip(p,p[1:])) and sum(edges[u,v] for u,v in zip(p,p[1:]))==d[dst]

def allocate_input(g):
    if set(g)!={'kind','capacity','items'} or not integer(g['capacity'],0,1000) or not isinstance(g['items'],list) or not 1<=len(g['items'])<=16: raise ValueError('Expected 1..16 items and capacity 0..1000')
    seen=set()
    for i in g['items']:
        if not isinstance(i,dict) or set(i)!={'id','weight','value'} or not isinstance(i['id'],str) or not 1<=len(i['id'])<=40 or i['id'] in seen or not integer(i['weight'],1,1000) or not integer(i['value'],0,1000000): raise ValueError('Invalid item')
        seen.add(i['id'])
    return clone(g)

def allocation_dp(g):
    cap=g['capacity']; dp=[(0,())]*(cap+1)
    for i in g['items']:
        for c in range(cap,i['weight']-1,-1):
            v,ids=dp[c-i['weight']]; candidate=v+i['value']
            if candidate>dp[c][0]: dp[c]=(candidate,ids+(i['id'],))
    v,ids=dp[cap]; return {'ids':list(ids),'value':v}

def allocation_enum(g):
    best={'ids':[],'value':0}; items=g['items']
    for size in range(1,len(items)+1):
        for chosen in itertools.combinations(items,size):
            if sum(x['weight'] for x in chosen)<=g['capacity']:
                v=sum(x['value'] for x in chosen)
                if v>best['value']: best={'ids':[x['id'] for x in chosen],'value':v}
    return best

def verify_allocation(g,out):
    if not isinstance(out,dict) or set(out)!={'ids','value'} or not isinstance(out['ids'],list) or any(not isinstance(i,str) for i in out['ids']) or len(set(out['ids']))!=len(out['ids']) or type(out['value']) is not int: return False
    by={x['id']:x for x in g['items']}
    return all(i in by for i in out['ids']) and sum(by[i]['weight'] for i in out['ids'])<=g['capacity'] and sum(by[i]['value'] for i in out['ids'])==out['value'] and out['value']==allocation_enum(g)['value']

def compile_symbolic(goal):
    kind=goal['kind']
    if kind=='shortest_path':
        g=graph_input(goal); verify=verify_path; strategies=(Strategy('dijkstra',2,lambda c:shortest(c['input'],'heap')),Strategy('relaxation',4,lambda c:shortest(c['input'],'relax'))); ctx='dense' if len(g['edges'])>2*len(g['nodes']) else 'sparse'
    elif kind=='allocate':
        g=allocate_input(goal); verify=verify_allocation; strategies=(Strategy('dynamic_programming',2,lambda c:allocation_dp(c['input'])),Strategy('enumeration',5,lambda c:allocation_enum(c['input']))); ctx='small' if len(g['items'])<=8 else 'large'
    else: raise ValueError('Unsupported symbolic goal')
    return [Task('input',(),(Strategy('load',1,lambda _:g),),lambda x,_:x==g,context=kind),Task(kind,('input',),strategies,lambda out,c:verify(c['input'],out),context=ctx),Task('report',('input',kind),(Strategy('report',1,lambda c:c[kind]),),lambda out,c:out==c[kind],context=kind)]
