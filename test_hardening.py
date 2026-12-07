import json, tempfile, threading, unittest, urllib.request, urllib.error, socket, subprocess, sys, time, re, shutil, ssl
from pathlib import Path
from unittest.mock import patch, MagicMock
from engine import Engine, Task, Strategy
from composer import digest, execute
from local_model import chat, strict_json, NoRedirect
from cluster import make_server, WorkerPool
TOKEN='test-token-not-for-deployment-1234567890'
def task(fn=lambda _:1): return Task('x',(),(Strategy('s',1,fn),),lambda x,c:x==1)
class Integrity(unittest.TestCase):
    def test_invalid_approval_has_no_persistent_effect(self):
        with Engine() as e:
            with self.assertRaisesRegex(ValueError, 'Invalid approval token'):
                e.execute([task()], 'r', approvals=[['x', 's']])
            self.assertEqual(e.db.execute('SELECT COUNT(*) FROM runs').fetchone()[0], 0)
            self.assertEqual(e.db.execute('SELECT COUNT(*) FROM ledger').fetchone()[0], 0)
    def test_approval_generator_preserved(self):
        t = Task('x', (), (Strategy('s', 1, lambda _: 1, requires_approval=True),), lambda x,c: x==1)
        with Engine() as e:
            self.assertEqual(e.execute([t], 'r', approvals=iter([('x','s')]))['status'], 'verified')
    def test_attempt_cost_tampering(self):
        with Engine() as e:
            e.execute([task()],'r'); e.db.execute('UPDATE attempts SET cost=0')
            self.assertFalse(e.verify_ledger('r'))
            with self.assertRaises(ValueError): e.execute([task()],'r')
    def test_attempt_state_tampering(self):
        with Engine() as e:
            e.execute([task()],'r'); e.db.execute("UPDATE attempts SET state='error'")
            self.assertFalse(e.verify_ledger('r'))
    def test_routing_metadata_tampering(self):
        with Engine() as e:
            e.execute([task()],'r'); e.db.execute("UPDATE attempts SET context='poisoned'")
            self.assertFalse(e.verify_ledger('r'))
    def test_truncated_ledger(self):
        with Engine() as e:
            e.execute([task()],'r'); e.db.execute('DELETE FROM ledger WHERE seq=(SELECT MAX(seq) FROM ledger)')
            self.assertFalse(e.verify_ledger('r'))
    def test_output_tampering_visible(self):
        with Engine() as e:
            e.execute([task()],'r'); e.db.execute("UPDATE outputs SET value='2'")
            self.assertFalse(e.verify_ledger('r'))
    def test_concurrent_controller_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'run.db'; started=threading.Event(); release=threading.Event(); results=[]; errors=[]
            def hold(_): started.set(); release.wait(5); return 1
            def controller():
                try:
                    with Engine(db) as e: results.append(e.execute([task(hold)],'r',budget=1))
                except Exception as exc: errors.append(exc)
            thread=threading.Thread(target=controller); thread.start()
            try:
                self.assertTrue(started.wait(3))
                with Engine(db) as e:
                    with self.assertRaisesRegex(ValueError,'Another controller'): e.execute([task()],'r',budget=1)
            finally: release.set(); thread.join(5)
            self.assertEqual(errors,[]); self.assertEqual(results[0]['cost'],1)
            with Engine(db) as e: self.assertEqual(e.execute([task()],'r',budget=1)['cost'],1)
    def test_aggregate_integer_range(self):
        data={'a':{'schema':{'k':'text','n':'integer'},'rows':[{'k':'x','n':10**12}]*2}}
        plan={'nodes':[{'id':'g','tool':'group_sum','inputs':['a'],'params':{'key':'k','value':'n'}}],'output':'g'}
        r=execute(plan,data,digest(plan,data,10),budget=10)
        self.assertEqual(r['status'],'verified'); self.assertEqual(r['output']['rows'][0]['total'],2*10**12)
class Transport(unittest.TestCase):
    def test_duplicate_json_members(self):
        with self.assertRaises(ValueError): strict_json('{"a":1,"a":2}')
    def test_nonfinite_json(self):
        with self.assertRaises(ValueError): strict_json('{"x":NaN}')
    def test_model_proxy_disabled_and_size_bounded(self):
        with patch('local_model.urllib.request.build_opener') as build:
            response=build.return_value.open.return_value.__enter__.return_value
            response.read.return_value=b'12345'
            with self.assertRaisesRegex(ValueError,'too large'): chat({'model':'x'},limit=4)
            handlers=build.call_args.args; self.assertEqual(handlers[0].proxies,{}); self.assertIsInstance(handlers[1],NoRedirect)
            response.read.assert_called_once_with(5)
    def test_duplicate_model_proposal_rejected(self):
        from goal_planner import plan
        with self.assertRaises(ValueError): plan('sum','mock',lambda _: {'message':{'content':'{"kind":"unsupported","kind":"unsupported","payload":"{}"}'}})
    def test_redirect_blocked(self):
        with self.assertRaisesRegex(ValueError,'redirects'): NoRedirect().redirect_request(None,None,307,None,None,'https://example.invalid')
    def test_worker_bad_framing_and_json(self):
        server=make_server('127.0.0.1',0,TOKEN,executor=lambda op,data,timeout:sum(data)); t=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.02},daemon=True); t.start()
        try:
            base=f'http://127.0.0.1:{server.server_port}'
            for content,body in [('text/plain',b'{"op":"sum","data":[1],"timeout":1}'),('application/json',b'{"op":"sum","op":"sum","data":[1],"timeout":1}')]:
                req=urllib.request.Request(base+'/execute',data=body,headers={'Authorization':'Bearer '+TOKEN,'Content-Type':content})
                with self.assertRaises(urllib.error.HTTPError) as cm: urllib.request.urlopen(req,timeout=2)
                self.assertEqual(cm.exception.code,400)
            self.assertEqual(WorkerPool([base],TOKEN)('sum',[1,2]),3)
        finally: server.shutdown(); t.join(2); server.server_close()
    @unittest.skipUnless(shutil.which('openssl'),'OpenSSL CLI not installed')
    def test_tls_stalled_handshake_does_not_block_other_clients(self):
        with tempfile.TemporaryDirectory() as d:
            cert,key=Path(d)/'cert.pem',Path(d)/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(key),'-out',str(cert),'-days','1','-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1'],check=True,capture_output=True,timeout=10)
            server=make_server('127.0.0.1',0,TOKEN,str(cert),str(key),executor=lambda op,data,timeout:sum(data)); t=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.02},daemon=True); t.start()
            try:
                with socket.create_connection(('127.0.0.1',server.server_port),timeout=2):
                    req=urllib.request.Request(f'https://127.0.0.1:{server.server_port}/execute',data=b'{"op":"sum","data":[3,4],"timeout":1}',headers={'Authorization':'Bearer '+TOKEN,'Content-Type':'application/json'})
                    with urllib.request.urlopen(req,context=ssl.create_default_context(cafile=str(cert)),timeout=2) as r: self.assertEqual(json.load(r),{'output':7})
            finally: server.shutdown(); t.join(2); server.server_close()
if __name__=='__main__': unittest.main()
