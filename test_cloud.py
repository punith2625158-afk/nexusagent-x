import json, os, re, socket, subprocess, sys, time, unittest, urllib.request, urllib.error
from pathlib import Path
from composer import EXAMPLE_PLAN, EXAMPLE_DATA

class CloudHTTP(unittest.TestCase):
    def test_exact_forwarded_origin(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
        base=f'http://127.0.0.1:{port}'; host=f'test-lab-{port}.app.github.dev'; origin=f'https://{host}'
        p=subprocess.Popen([sys.executable,'nexus.py','serve','--port',str(port),'--db',':memory:'],cwd=Path(__file__).parent,env={**os.environ,'NEXUS_CODESPACES_ORIGIN':origin},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    with urllib.request.urlopen(urllib.request.Request(base+'/studio',headers={'Host':host}),timeout=.3) as r: html=r.read().decode()
                    break
                except OSError: time.sleep(.1)
            else: self.fail('Cloud studio did not start')
            token=re.search("const token='([a-f0-9]{64})'",html).group(1)
            body={'plan':EXAMPLE_PLAN,'datasets':EXAMPLE_DATA,'budget':100}
            def post(path, data, h=host, o=origin, t=token):
                req=urllib.request.Request(base+'/studio/'+path,data=json.dumps(data).encode(),headers={'Host':h,'Origin':o,'X-Nexus-Token':t,'Content-Type':'application/json'})
                with urllib.request.urlopen(req,timeout=5) as r: return json.load(r)
            for opts in ({'h':'evil.invalid'},{'o':'https://evil.invalid'},{'t':'wrong'},{'o':'http://'+host}):
                with self.assertRaises(urllib.error.HTTPError) as cm: post('review',body,**opts)
                self.assertEqual(cm.exception.code,403)
            approval=post('review',body)['approval']
            result=post('run',{**body,'approval':approval},h=f'127.0.0.1:{port}')
            self.assertEqual(result['status'],'verified'); self.assertTrue(result['ledger_valid'])
        finally: p.terminate();p.wait(timeout=5)
    def test_invalid_forwarding_origin_fails_closed(self):
        p=subprocess.run([sys.executable,'nexus.py','serve'],cwd=Path(__file__).parent,env={**os.environ,'NEXUS_CODESPACES_ORIGIN':'https://evil.invalid'},capture_output=True,timeout=5)
        self.assertNotEqual(p.returncode,0);self.assertIn(b'exact HTTPS Codespaces',p.stderr)
