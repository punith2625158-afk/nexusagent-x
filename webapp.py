"""Loopback-only single-controller HTTP workbench; no public deployment/authentication."""
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import json, secrets, hmac, os, re
from nexus import EXAMPLES, run
from local_model import strict_json

class TimedHTTPServer(HTTPServer):
    def get_request(self):
        sock,addr=super().get_request(); sock.settimeout(5); return sock,addr

def serve(port=8765,db='nexus.db',worker_urls=(),local_fallback=False):
    from cluster import WorkerPool
    if worker_urls: WorkerPool(worker_urls,os.environ.get('NEXUS_WORKER_TOKEN'),local_fallback)
    def pool(): return WorkerPool(worker_urls,os.environ.get('NEXUS_WORKER_TOKEN'),local_fallback) if worker_urls else None
    token=secrets.token_hex(32); host=f'127.0.0.1:{port}'
    # Opt-in cloud mode; the server still binds only to loopback. Never trust
    # arbitrary forwarded headers or wildcard origins. The Codespaces port
    # must remain private; the workbench is not a public authentication layer.
    cloud = os.environ.get('NEXUS_CODESPACES_ORIGIN', '')
    if cloud and not re.fullmatch(r'https://[a-z0-9][a-z0-9-]*-' + str(port) + r'\.app\.github\.dev', cloud):
        raise ValueError('Expected the exact HTTPS Codespaces forwarding origin')
    cloud_host = cloud.removeprefix('https://') if cloud else None
    allowed_hosts = {host} | ({cloud_host, f'localhost:{port}'} if cloud else set())
    def valid_host(headers):
        vals = headers.get_all('Host', [])
        return len(vals) == 1 and vals[0] in allowed_hosts
    def valid_origin(headers):
        vals = headers.get_all('Origin', [])
        if len(vals) != 1: return False
        h = headers.get('Host')
        if vals[0] == f'http://{host}' and h == host: return True
        return bool(cloud and vals[0] == cloud and h in allowed_hosts)
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,data,kind='application/json'):
            raw=data.encode('utf8'); self.send_response(status); self.send_header('Content-Type',kind+'; charset=utf-8'); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"); self.end_headers(); self.wfile.write(raw)
        def do_GET(self):
            if not valid_host(self.headers): return self.reply(403,'{}')
            if self.path=='/': return self.reply(200,Path(__file__).with_name('workbench.html').read_text(encoding='utf8').replace('__TOKEN__',token),'text/html')
            if self.path=='/studio': return self.reply(200,Path(__file__).with_name('studio.html').read_text(encoding='utf8').replace('__TOKEN__',token),'text/html')
            if self.path=='/studio/examples':
                from composer import EXAMPLE_PLAN, EXAMPLE_DATA, TOOLS
                return self.reply(200,json.dumps({'plan':EXAMPLE_PLAN,'datasets':EXAMPLE_DATA,'tools':TOOLS}))
            if self.path=='/examples': return self.reply(200,json.dumps(EXAMPLES))
            self.reply(404,'{}')
        def do_POST(self):
            if not valid_host(self.headers) or len(self.headers.get_all('X-Nexus-Token',[]))!=1 or not hmac.compare_digest(self.headers.get('X-Nexus-Token','').encode('utf8'),token.encode('ascii')) or not valid_origin(self.headers): return self.reply(403,'{}')
            if self.path not in ('/run','/cash-import','/audit-plan','/studio/review','/studio/propose','/studio/run'): return self.reply(404,'{}')
            try:
                if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))!=1 or self.headers.get_content_type()!='application/json': raise ValueError('Expected a bounded JSON body')
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=300000: raise ValueError('Request too large')
                raw=self.rfile.read(n)
                if len(raw)!=n: raise ValueError('Incomplete request')
                d=strict_json(raw)
                if self.path.startswith('/studio/'):
                    import composer
                    action=self.path.rsplit('/',1)[-1]
                    keys={'review':{'plan','datasets','budget'},'propose':{'objective','datasets','budget','model'},'run':{'plan','datasets','budget','approval'}}[action]
                    if not isinstance(d,dict) or set(d)!=keys: raise ValueError('Invalid studio request')
                    if action=='review': out={'approval':composer.digest(d['plan'],d['datasets'],d['budget'])}
                    elif action=='propose': out=composer.propose(d['objective'],d['datasets'],d['model'],d['budget'])
                    else: out=composer.execute(d['plan'],d['datasets'],d['approval'],d['budget'],db=db)
                    return self.reply(200,json.dumps(out))
                if self.path=='/cash-import':
                    from cash_audit import from_csv
                    if not isinstance(d,dict) or set(d)!={'invoices','payments','view'}: raise ValueError('Invalid import')
                    return self.reply(200,json.dumps(from_csv(d['invoices'],d['payments'],d['view'])))
                if self.path=='/audit-plan':
                    from audit_ai import propose_view
                    if not isinstance(d,dict) or set(d)!={'objective','model'}: raise ValueError('Invalid proposal request')
                    return self.reply(200,json.dumps(propose_view(d['objective'],d['model'])))
                if not isinstance(d,dict) or not set(d)<= {'goal','budget','run_id','policy'}: raise ValueError('Invalid request')
                r=run(d['goal'],db,d.get('budget',60),d.get('run_id') or None,d.get('policy','discounted'),remote_worker=pool()); self.reply(200,json.dumps(r))
            except (ValueError,KeyError,TypeError,RecursionError) as e: self.reply(400,json.dumps({'error':str(e)}))
            except OSError: self.reply(503,json.dumps({'error':'Local service unavailable; check Ollama or the database.'}))
            except Exception: self.reply(500,json.dumps({'error':'Execution service failed; consult local logs.'}))
    server=TimedHTTPServer(('127.0.0.1',port),Handler); print(f'NexusAgent Workbench: http://{host}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
