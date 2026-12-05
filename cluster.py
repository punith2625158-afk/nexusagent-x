"""Authenticated registered-operation worker transport, not an untrusted-code sandbox."""
import argparse, hmac, json, os, ssl, threading, time, urllib.request, urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from workers import invoke, ALLOWED
from local_model import strict_json

LIMIT=262144
LOOPBACK={'127.0.0.1','localhost','::1'}

def check_token(token):
    if not isinstance(token,str) or len(token)<32 or len(token)>256 or not token.isascii() or not token.isprintable() or any(c.isspace() for c in token):
        raise ValueError('NEXUS_WORKER_TOKEN must be 32..256 printable non-space ASCII characters')
    return token

class BoundedServer(ThreadingMixIn, HTTPServer):
    daemon_threads=True
    def __init__(self,*a,**kw):
        self.slots=threading.BoundedSemaphore(4); super().__init__(*a,**kw)
    def process_request(self,request,addr):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request); return
        try: super().process_request(request,addr)
        except BaseException:
            self.slots.release(); raise
    def process_request_thread(self,*a):
        try: super().process_request_thread(*a)
        finally: self.slots.release()
    def get_request(self):
        sock,addr=super().get_request(); sock.settimeout(5)
        if getattr(self,"tls_context",None):
            try: sock=self.tls_context.wrap_socket(sock,server_side=True,do_handshake_on_connect=False)
            except BaseException: sock.close(); raise
        return sock,addr

def make_server(host,port,token,cert=None,key=None,executor=invoke):
    token=check_token(token)
    if bool(cert)!=bool(key) or (host not in LOOPBACK and not cert): raise ValueError('Non-loopback workers require TLS certificate and key')
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def reply(self,code,obj):
            data=json.dumps(obj,allow_nan=False).encode(); self.send_response(code); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(data)
        def do_POST(self):
            auth=self.headers.get('Authorization','')
            if not hmac.compare_digest(auth.encode(),('Bearer '+token).encode()): return self.reply(401,{'error':'unauthorized'})
            if self.path!='/execute': return self.reply(404,{'error':'not found'})
            try:
                if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))!=1 or self.headers.get_content_type()!='application/json': raise ValueError('framing')
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=LIMIT: raise ValueError('size')
                raw=self.rfile.read(n)
                if len(raw)!=n: raise ValueError("incomplete body")
                d=strict_json(raw)
                if not isinstance(d,dict) or set(d)!={'op','data','timeout'} or d['op'] not in ALLOWED: raise ValueError('operation')
                if not isinstance(d['data'],list) or len(d['data'])>4096 or any(type(x) is not int or abs(x)>10**9 for x in d['data']): raise ValueError('data')
                if type(d['timeout']) not in (float,int) or not .1<=d['timeout']<=3: raise ValueError('timeout')
            except (ValueError,TypeError,KeyError,RecursionError): return self.reply(400,{'error':'invalid request'})
            try: out=executor(d['op'],d['data'],timeout=d['timeout'])
            except Exception: return self.reply(422,{'error':'worker failed'})
            self.reply(200,{'output':out})
    server=BoundedServer((host,port),Handler)
    if cert:
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.minimum_version=ssl.TLSVersion.TLSv1_2; ctx.load_cert_chain(cert,key); server.tls_context=ctx
    return server

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

class WorkerPool:
    def __init__(self,urls,token,local_fallback=False):
        self.token=check_token(token); self.urls=tuple(urls); self.lock=threading.Lock(); self.next=0; self.events=[]; self.local_fallback=local_fallback
        if not 1<=len(self.urls)<=8: raise ValueError('Expected 1..8 worker URLs')
        for url in self.urls:
            u=urllib.parse.urlsplit(url)
            if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.path not in ('','/') or u.query or u.fragment or (u.scheme=='http' and u.hostname not in LOOPBACK): raise ValueError('Use loopback HTTP or trusted HTTPS worker URLs')
            if u.port is None: raise ValueError('Explicit worker port required')
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def _record(self,endpoint,op,state,start):
        with self.lock: self.events.append({'endpoint':endpoint,'operation':op,'state':state,'elapsed_ms':round((time.monotonic()-start)*1000,2)})
    def __call__(self,op,data,timeout=2):
        if op not in ALLOWED: raise ValueError('Unknown operation')
        raw=json.dumps({'op':op,'data':data,'timeout':timeout},allow_nan=False).encode()
        if len(raw)>LIMIT: raise ValueError('Input too large')
        with self.lock: index=self.next; self.next=(index+1)%len(self.urls)
        for i in range(len(self.urls)):
            endpoint=self.urls[(index+i)%len(self.urls)]; start=time.monotonic()
            req=urllib.request.Request(endpoint.rstrip('/')+'/execute',data=raw,headers={'Authorization':'Bearer '+self.token,'Content-Type':'application/json'})
            try:
                with self.opener.open(req,timeout=timeout+1) as response: body=response.read(65537)
                if len(body)>65536: raise ValueError("response too large")
                result=json.loads(body)
                if not isinstance(result,dict) or set(result)!={'output'}: raise ValueError('bad response')
            except urllib.error.HTTPError as e:
                self._record(endpoint,op,'worker_error' if e.code==422 else 'unavailable',start)
                if e.code==422: raise RuntimeError('Remote operation failed') from e
                continue
            except (OSError,ValueError): self._record(endpoint,op,'unavailable',start); continue
            self._record(endpoint,op,'returned',start); return result['output']
        if self.local_fallback:
            start=time.monotonic()
            try: result=invoke(op,data,timeout=timeout)
            except Exception:
                self._record('local',op,'worker_error',start); raise
            self._record('local',op,'returned',start); return result
        raise RuntimeError('No reachable workers')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--host',default='127.0.0.1'); p.add_argument('--port',type=int,default=8766); p.add_argument('--cert'); p.add_argument('--key'); a=p.parse_args()
    with make_server(a.host,a.port,os.environ.get('NEXUS_WORKER_TOKEN'),a.cert,a.key) as server:
        print(f'Worker listening on {a.host}:{a.port}',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
if __name__=='__main__': main()
