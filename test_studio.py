import json, re, socket, subprocess, sys, time, unittest, urllib.request, urllib.error
from pathlib import Path
from composer import EXAMPLE_PLAN, EXAMPLE_DATA
class StudioHTTP(unittest.TestCase):
    def test_review_and_execution(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
        base=f'http://127.0.0.1:{port}'
        p=subprocess.Popen([sys.executable,'nexus.py','serve','--port',str(port),'--db',':memory:'],cwd=Path(__file__).parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    with urllib.request.urlopen(base+'/studio',timeout=.3) as r: html=r.read().decode()
                    break
                except OSError: time.sleep(.1)
            else: self.fail('Studio did not start')
            token=re.search("const token='([a-f0-9]{64})'",html).group(1)
            def post(path,d,auth=token):
                req=urllib.request.Request(base+'/studio/'+path,data=json.dumps(d).encode(),headers={'Content-Type':'application/json','Origin':base,'X-Nexus-Token':auth})
                with urllib.request.urlopen(req,timeout=5) as r: return json.load(r)
            body={'plan':EXAMPLE_PLAN,'datasets':EXAMPLE_DATA,'budget':100}
            with self.assertRaises(urllib.error.HTTPError) as cm: post('review',body,'bad')
            self.assertEqual(cm.exception.code,403)
            approval=post('review',body)['approval']
            with self.assertRaises(urllib.error.HTTPError) as cm: post('run',{**body,'approval':approval,'budget':99})
            self.assertEqual(cm.exception.code,400)
            r=post('run',{**body,'approval':approval}); self.assertEqual(r['status'],'verified'); self.assertTrue(r['ledger_valid']); self.assertEqual(r['output']['ranked']['rows'][0]['total'],1400)
        finally: p.terminate(); p.wait(timeout=5)
