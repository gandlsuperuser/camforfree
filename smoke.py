"""Exercise a local demo without a Blink account or an external connection."""
import json
import subprocess
import sys
import time
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

cmd = sys.argv[1:] or [sys.executable,'main.py']
proc = subprocess.Popen(cmd+['--headless','--demo'],stdout=subprocess.PIPE,text=True)
try:
    url = proc.stdout.readline().strip()
    assert url.startswith('http://127.0.0.1:')
    def fetch(path, data=None):
        req = Request(url+path,data,{'Origin':'http://'+urlsplit(url).netloc})
        with urlopen(req,timeout=15) as response:
            return response.read()
    def action(op, **kw):
        fetch('action',json.dumps(dict(op=op,**kw)).encode())
    assert fetch('logo.png').startswith(b'\x89PNG')
    assert b'CamForFree' in fetch('')
    assert len(json.loads(fetch('locales')))==16
    for _ in range(40):
        if json.loads(fetch('status'))['phase']=='live':
            break
        time.sleep(.5)
    state=json.loads(fetch('status'))
    assert state['language']=='en' and state['quality']=='2k'
    time.sleep(4)
    print(json.loads(fetch('status'))['phase'])
    assert fetch('preview').startswith(b'\xff\xd8')
    action('snapshot')
    action('pause')
    clip = json.loads(fetch('status'))['clips'][0]['file']
    assert b'ftyp' in fetch(clip)[:30]
    action('protect',file=clip)
    assert json.loads(fetch('status'))['clips'][0]['locked']
    action('quit')
    assert proc.wait(10)==0
    print('Demo preview, snapshot, pause, playback and lock passed')
finally:
    if proc.poll() is None:
        proc.kill()
        proc.wait()
