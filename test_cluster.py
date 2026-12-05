import unittest, threading, socket, json, urllib.request, urllib.error, tempfile
from cluster import make_server, WorkerPool
from nexus import run, EXAMPLES
from goal_planner import plan

TOKEN='test-token-not-for-deployment-1234567890'
class ClusterTests(unittest.TestCase):
    def server(self,executor=None):
        kw={} if executor is None else {'executor':executor}
        s=make_server('127.0.0.1',0,TOKEN,**kw); t=threading.Thread(target=s.serve_forever,kwargs={'poll_interval':.02},daemon=True); t.start()
        self.addCleanup(s.server_close); self.addCleanup(t.join,2); self.addCleanup(s.shutdown)
        return 'http://127.0.0.1:'+str(s.server_port)
    def test_two_endpoints_graph_repair(self):
        urls=[self.server(),self.server()]; pool=WorkerPool(urls,TOKEN)
        r=run(EXAMPLES['aggregate'],':memory:',remote_worker=pool)
        self.assertEqual(r['result']['status'],'verified'); self.assertEqual(r['result']['outputs']['report'],{'total':820}); self.assertTrue(r['ledger_valid']); self.assertEqual({e['endpoint'] for e in r['worker_events']},set(urls)); self.assertTrue(any(e['event']=='graph_repair' for e in r['audit']))
    def test_failover(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',0)); dead='http://127.0.0.1:'+str(s.getsockname()[1]); good=self.server(); pool=WorkerPool([dead,good],TOKEN)
            self.assertEqual(pool('sum',[1,2]),3); self.assertEqual([e['state'] for e in pool.events],['unavailable','returned'])
    def test_auth_and_allowlist(self):
        url=self.server(); data=json.dumps({'op':'shell','data':[],'timeout':1}).encode()
        for tok,code in [('wrong',401),(TOKEN,400)]:
            with self.assertRaises(urllib.error.HTTPError) as ctx: urllib.request.urlopen(urllib.request.Request(url+'/execute',data=data,headers={'Authorization':'Bearer '+tok}),timeout=2)
            self.assertEqual(ctx.exception.code,code)
    def test_remote_corruption_rejected(self):
        url=self.server(lambda op,data,timeout:sum(data)+1); r=run(EXAMPLES['aggregate'],':memory:',remote_worker=WorkerPool([url],TOKEN)); self.assertNotEqual(r['result']['status'],'verified'); self.assertTrue(any(e['event']=='rejected' for e in r['audit']))
    def test_no_plaintext_remote(self):
        with self.assertRaises(ValueError): WorkerPool(['http://example.org:8766'],TOKEN)
        with self.assertRaises(ValueError): make_server('0.0.0.0',0,TOKEN)
    def test_local_fallback_explicit(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',0)); url='http://127.0.0.1:'+str(s.getsockname()[1]); pool=WorkerPool([url],TOKEN,True); self.assertEqual(pool('sum',[4,5]),9); self.assertEqual(pool.events[-1]['endpoint'],'local')
    def test_plan_typed(self):
        def mock(payload):
            self.assertEqual(payload['format']['type'],'object'); return {'message':{'content':json.dumps({'kind':'aggregate','payload':json.dumps({'numbers':[1,2,3],'fault':'capacity'})})}}
        r=plan('sum 1 2 3','mock',mock); self.assertTrue(r['requires_user_confirmation']); self.assertEqual(run(r['goal'],':memory:')['result']['outputs']['report'],{'total':6})
    def test_plan_rejects_bad_payload(self):
        for d in [{'kind':'aggregate','payload':'{"numbers":[1],"fault":"crash"}'},{'kind':'shell','payload':'{}'},{'kind':'aggregate','payload':'{"numbers":[1],"fault":"capacity","command":"shell"}'}]:
            with self.assertRaises(ValueError): plan('objective','mock',lambda p:{'message':{'content':json.dumps(d)}})
    def test_plan_unsupported(self):
        self.assertIsNone(plan('objective','mock',lambda p:{'message':{'content':'{"kind":"unsupported","payload":"{}"}'}})['goal'])
