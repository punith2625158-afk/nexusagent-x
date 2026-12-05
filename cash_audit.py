"""Read-only invoice/payment audit. All money is integer cents; no payment actions."""
import csv, io, json, sqlite3, re
from contextlib import closing
from engine import Task, Strategy, clone

VIEWS=('all','exceptions','unpaid','partial','overpaid','orphan','matched')
LIMIT=500

def read_csv(text, fields):
    if not isinstance(text,str) or len(text.encode())>100000: raise ValueError('CSV too large')
    try:
        reader=csv.reader(io.StringIO(text.lstrip('\ufeff'),newline=''),strict=True)
        if tuple(next(reader,()))!=fields: raise ValueError('Expected CSV header: '+','.join(fields))
        result=[]
        for row in reader:
            if len(row)!=len(fields) or len(result)>=LIMIT: raise ValueError('Invalid CSV row or row limit exceeded')
            d=dict(zip(fields,row))
            if not re.fullmatch(r'[0-9]{1,10}',d['cents']): raise ValueError('cents must be nonnegative integer text')
            d['cents']=int(d['cents']); result.append(d)
        return result
    except csv.Error as e: raise ValueError('Malformed CSV') from e

def from_csv(invoices,payments,view='all'):
    goal={'kind':'cash_audit','invoices':read_csv(invoices,('id','vendor','cents')),'payments':read_csv(payments,('id','invoice_id','cents')),'view':view}
    validate(goal); return goal

def validate(g):
    if not isinstance(g,dict) or set(g)!={'kind','invoices','payments','view'} or g['kind']!='cash_audit' or g['view'] not in VIEWS: raise ValueError('Invalid audit goal')
    for name,keys in [('invoices',{'id','vendor','cents'}),('payments',{'id','invoice_id','cents'})]:
        rows=g[name]
        if not isinstance(rows,list) or len(rows)>LIMIT: raise ValueError('At most 500 rows per table')
        seen=set()
        for r in rows:
            if not isinstance(r,dict) or set(r)!=keys or type(r['cents']) is not int or not 0<=r['cents']<=10**9: raise ValueError('Invalid row')
            for k in keys-{'cents'}:
                if not isinstance(r[k],str) or not 1<=len(r[k])<=100 or any(ord(c)<32 for c in r[k]): raise ValueError('Invalid ID or vendor')
            if r['id'] in seen: raise ValueError('Duplicate ID in '+name)
            seen.add(r['id'])
    return g

def status(expected,paid):
    return 'matched' if expected==paid else 'unpaid' if paid==0 else 'partial' if paid<expected else 'overpaid'

def summarize(rows,orphans,g):
    selected=[r for r in rows if g['view']=='all' or (g['view']=='exceptions' and r['status']!='matched') or r['status']==g['view']]
    visible_orphans=orphans if g['view'] in ('all','exceptions','orphan') else []
    return {'view':g['view'],'invoice_rows':selected,'orphan_payments':visible_orphans,'totals':{'invoiced_cents':sum(r['cents'] for r in g['invoices']),'payment_cents':sum(r['cents'] for r in g['payments']),'applied_cents':sum(r['paid_cents'] for r in rows),'orphan_cents':sum(r['cents'] for r in orphans),'outstanding_cents':sum(max(0,r['expected_cents']-r['paid_cents']) for r in rows),'overpaid_cents':sum(max(0,r['paid_cents']-r['expected_cents']) for r in rows)},'counts':{k:sum(r['status']==k for r in rows) for k in ('matched','unpaid','partial','overpaid')}|{'orphan':len(orphans)}}

def calculate(g,method='indexed'):
    validate(g)
    ids={r['id'] for r in g['invoices']}; payments={}
    if method=='indexed':
        for p in g['payments']: payments[p['invoice_id']]=payments.get(p['invoice_id'],0)+p['cents']
    rows=[]
    for i in sorted(g['invoices'],key=lambda r:r['id']):
        paid=payments.get(i['id'],0) if method=='indexed' else sum(p['cents'] for p in g['payments'] if p['invoice_id']==i['id'])
        rows.append({'id':i['id'],'vendor':i['vendor'],'expected_cents':i['cents'],'paid_cents':paid,'status':status(i['cents'],paid)})
    return summarize(rows,sorted((p for p in g['payments'] if p['invoice_id'] not in ids),key=lambda r:r['id']),g)

def oracle(g):
    """Independent SQL implementation, including totals and view selection."""
    validate(g)
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute('CREATE TABLE i(id TEXT PRIMARY KEY,vendor TEXT,cents INTEGER)'); db.execute('CREATE TABLE p(id TEXT PRIMARY KEY,invoice_id TEXT,cents INTEGER)')
        db.executemany('INSERT INTO i VALUES (?,?,?)',[(r['id'],r['vendor'],r['cents']) for r in g['invoices']]); db.executemany('INSERT INTO p VALUES (?,?,?)',[(r['id'],r['invoice_id'],r['cents']) for r in g['payments']])
        db.execute('CREATE TEMP VIEW audit AS SELECT i.id,i.vendor,i.cents expected_cents,COALESCE(SUM(p.cents),0) paid_cents, CASE WHEN i.cents=COALESCE(SUM(p.cents),0) THEN \'matched\' WHEN COALESCE(SUM(p.cents),0)=0 THEN \'unpaid\' WHEN COALESCE(SUM(p.cents),0)<i.cents THEN \'partial\' ELSE \'overpaid\' END status FROM i LEFT JOIN p ON i.id=p.invoice_id GROUP BY i.id')
        db.row_factory=sqlite3.Row
        rows=[dict(r) for r in db.execute('SELECT * FROM audit WHERE ?=\'all\' OR (?=\'exceptions\' AND status!=\'matched\') OR status=? ORDER BY id',(g['view'],)*3)]
        orphan=[dict(r) for r in db.execute('SELECT p.* FROM p LEFT JOIN i ON i.id=p.invoice_id WHERE i.id IS NULL ORDER BY p.id')]
        a=db.execute('SELECT COALESCE(SUM(expected_cents),0),COALESCE(SUM(paid_cents),0),COALESCE(SUM(MAX(expected_cents-paid_cents,0)),0),COALESCE(SUM(MAX(paid_cents-expected_cents,0)),0) FROM audit').fetchone()
        counts=dict.fromkeys(('matched','unpaid','partial','overpaid'),0); counts.update(dict(db.execute('SELECT status,COUNT(*) FROM audit GROUP BY status'))); counts['orphan']=len(orphan)
        pc=db.execute('SELECT COALESCE(SUM(cents),0) FROM p').fetchone()[0]
        return {'view':g['view'],'invoice_rows':rows,'orphan_payments':orphan if g['view'] in ('all','exceptions','orphan') else [],'totals':dict(zip(('invoiced_cents','payment_cents','applied_cents','orphan_cents','outstanding_cents','overpaid_cents'),(a[0],pc,a[1],pc-a[1],a[2],a[3]))),'counts':counts}

def compile_audit(g):
    g=clone(validate(g)); expected=oracle(g)
    return [Task('cash_input',(),(Strategy('validate',1,lambda _:g),),lambda o,c:o==g),Task('report',('cash_input',),(Strategy('indexed',2,lambda c:calculate(c['cash_input'])),Strategy('scan',4,lambda c:calculate(c['cash_input'],'scan'))),lambda o,c:o==expected,context='large' if len(g['payments'])>100 else 'small',version='cash-1')]

EXAMPLE=from_csv('id,vendor,cents\nI1,North,500\nI2,West,800\nI3,East,400\nI4,South,200\n','id,invoice_id,cents\nP1,I1,500\nP2,I2,300\nP3,I4,250\nP4,MISSING,100\n')

if __name__=='__main__':
    import argparse
    from pathlib import Path
    from nexus import run
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('invoices',type=Path); p.add_argument('payments',type=Path); p.add_argument('--view',choices=VIEWS,default='all'); p.add_argument('--db',default='nexus.db'); a=p.parse_args()
    for path in (a.invoices,a.payments):
        if path.stat().st_size>100000: p.error('CSV too large')
    g=from_csv(a.invoices.read_text(encoding='utf-8-sig'),a.payments.read_text(encoding='utf-8-sig'),a.view); print(json.dumps(run(g,a.db),indent=2))
