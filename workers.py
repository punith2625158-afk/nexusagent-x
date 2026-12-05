"""Process isolation for trusted registered workers; NOT a security sandbox."""
import json, subprocess, sys, os, tempfile
from pathlib import Path

ALLOWED=frozenset({'sum','bounded_sum','slow','crash','corrupt'})

def invoke(op,data,timeout=2):
    if op not in ALLOWED: raise ValueError('Unknown operation')
    payload=json.dumps({'op':op,'data':data},allow_nan=False)
    if len(payload.encode())>262144: raise ValueError('Input too large')
    with tempfile.TemporaryDirectory() as workdir:
        env={k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','PATH','TEMP','TMP','LANG','LC_ALL'}}
        result=subprocess.run([sys.executable,'-I',str(Path(__file__).resolve().with_name('worker.py'))],input=payload,text=True,capture_output=True,timeout=timeout,cwd=workdir,env=env,check=True)
        if len(result.stdout)>65536: raise ValueError('Output too large')
        return json.loads(result.stdout)
