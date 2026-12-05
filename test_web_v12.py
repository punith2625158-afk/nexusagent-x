import unittest, subprocess, sys, socket, time, re, json, urllib.request, urllib.error
from pathlib import Path
from cash_audit import EXAMPLE
class WebV12(unittest.TestCase):
    def test_local_workbench(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
        base=f'http://127.0.0.1:{port}'; p=subprocess.Popen([sys.executable,'nexus.py','serve','--port',str(port),'--db',':memory:'],cwd=Path(__file__).parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    with urllib.request.urlopen(base,timeout=.3) as r: html=r.read().decode()
                    break
                except OSError: time.sleep(.1)
            else: self.fail('Workbench did not start')
            token=re.search("const token='([a-f0-9]{64})'",html).group(1)
            self.assertIn('Invoice &amp; payment audit',html)
            def post(path,data,auth=token,origin=base,content='application/json'):
                req=urllib.request.Request(base+path,data=json.dumps(data).encode(),headers={'X-Nexus-Token':auth,'Origin':origin,'Content-Type':content})
                with urllib.request.urlopen(req,timeout=5) as r: return json.load(r)
            body={'invoices':'id,vendor,cents\nI1,A,100\n','payments':'id,invoice_id,cents\nP1,I1,50\n','view':'all'}
            for options,code in [({'auth':'bad'},403),({'origin':'http://evil.invalid'},403),({'content':'text/plain'},400)]:
                with self.assertRaises(urllib.error.HTTPError) as cm: post('/cash-import',body,**options)
                self.assertEqual(cm.exception.code,code)
            goal=post('/cash-import',body); result=post('/run',{'goal':goal})
            self.assertEqual(result['result']['status'],'verified'); self.assertEqual(result['result']['outputs']['report']['totals']['outstanding_cents'],50)
        finally:
            p.terminate();p.wait(timeout=5)
