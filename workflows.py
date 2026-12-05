"""A declarative, allowlisted workflow compiler and reproducible invoice reconciliation demo."""
from engine import Task, Strategy, clone
from collections import defaultdict


def compile_goal(goal):
    """Compile a structured goal, not arbitrary prose/code. Money is integer cents."""
    if set(goal)!={'kind','rows'} or goal['kind']!='reconcile_invoices': raise ValueError('Unsupported goal')
    rows=clone(goal['rows'])
    if not isinstance(rows,list) or not rows: raise ValueError('Rows required')
    for r in rows:
        if not isinstance(r,dict) or set(r)!={'id','vendor','cents'} or not isinstance(r['id'],str) or not r['id'] or not isinstance(r['vendor'],str) or not r['vendor'] or type(r['cents']) is not int or r['cents']<0: raise ValueError('Invalid invoice')
    # Identical duplicate IDs are deduplicated; conflicting duplicates must be rejected.
    canonical={}
    for r in rows:
        if r['id'] in canonical and canonical[r['id']]!=r: raise ValueError('Conflicting duplicate invoice')
        canonical[r['id']]=r
    expected=list(canonical.values())
    context='duplicates' if len(expected)!=len(rows) else 'clean'
    def fast(c): return c['load']
    def dedup(c): return list({r['id']:r for r in c['load']}.values())
    def vendor_totals(c):
        out=defaultdict(int)
        for r in c['dedup']: out[r['vendor']]+=r['cents']
        return dict(out)
    def verify_vendors(out,c):
        vendors={r['vendor'] for r in c['dedup']}
        return isinstance(out,dict) and set(out)==vendors and all(out[v]==sum(r['cents'] for r in c['dedup'] if r['vendor']==v) for v in vendors)
    return [
        Task('load',(),(Strategy('load',1,lambda _:rows),),lambda out,_:out==rows),
        Task('dedup',('load',),(Strategy('pass_through',1,fast),Strategy('deduplicate',3,dedup)),lambda out,c:out==expected,context=context),
        Task('vendors',('dedup',),(Strategy('aggregate',1,vendor_totals),),verify_vendors),
        Task('total',('dedup',),(Strategy('sum',1,lambda c:sum(r['cents'] for r in c['dedup'])),),lambda out,c:type(out) is int and out==sum(r['cents'] for r in c['dedup'])),
        Task('report',('vendors','total'),(Strategy('report',1,lambda c:{'vendor_totals':c['vendors'],'total_cents':c['total']}),),lambda out,c:out=={'vendor_totals':c['vendors'],'total_cents':c['total']} and sum(c['vendors'].values())==c['total'])]
