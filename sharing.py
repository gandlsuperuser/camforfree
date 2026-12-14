"""Short-lived encrypted live preview. Never expose the recorder HTTP app."""
import asyncio
import base64
import hashlib
import io
import os
import platform
import re
import secrets
import ssl
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import certifi
from aiohttp import ClientSession, ClientTimeout, web
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

RELEASE = '2026.12.0'
DIGESTS = {
    'darwin-arm64.tgz':'898c3fbb9660b56c1badc03e9cb978e9c503c206dc9ce611126da681de726d60',
    'darwin-amd64.tgz':'09d1bf18ac1659e14d008e4111be2e312b0227173ace39f96219c8e1fa3bf5a7',
    'windows-amd64.exe':'d0e5ea55d46d0d28e5b55029f5a960b08751594634eb75e43652aeeb0082bcba',
}


async def helper(home, folder):
    name = ('windows-amd64.exe' if sys.platform=='win32' else
            'darwin-arm64.tgz' if platform.machine()=='arm64' else 'darwin-amd64.tgz')
    if sys.platform not in ('win32','darwin'):
        raise RuntimeError('Unsupported platform')
    cache = home/'share-helper.bin'
    digest = DIGESTS[name]
    data = cache.read_bytes() if cache.is_file() and not cache.is_symlink() else b''
    if hashlib.sha256(data).hexdigest()!=digest:
        url = f'https://github.com/cloudflare/cloudflared/releases/download/{RELEASE}/cloudflared-{name}'
        async with ClientSession(timeout=ClientTimeout(total=120)) as client:
            async with client.get(url,ssl=ssl.create_default_context(cafile=certifi.where())) as r:
                r.raise_for_status()
                data = await r.read()
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError('Unexpected connector checksum')
        with tempfile.NamedTemporaryFile(dir=home,delete=False) as tmp:
            tmp.write(data)
        os.replace(tmp.name,cache)
    exe = Path(folder)/('cloudflared.exe' if sys.platform=='win32' else 'cloudflared')
    if name.endswith('.tgz'):
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            data = archive.extractfile('cloudflared').read()
    exe.write_bytes(data)
    exe.chmod(0o700)
    return exe


class LiveShare:
    def __init__(self,state):
        self.state = state
        self.task = None
        self.error = False
        self.clear()

    def clear(self):
        self.token = self.key = self.url = None
        self.end = 0

    def info(self):
        left = max(0,int(self.end-time.time()))
        return dict(url=self.url if left else None,seconds=left,
                    busy=bool(self.task and not self.task.done()),error=self.error)

    def start(self,minutes):
        if minutes not in (5,15,30) or self.info()['busy'] or not self.state.frame:
            raise ValueError()
        self.error = False
        self.task = asyncio.create_task(self.run(minutes))

    async def stop(self):
        self.clear()
        self.error = False
        if self.task and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
        self.task = None

    def viewer(self):
        app = web.Application(client_max_size=1024)
        headers = {'Cache-Control':'private, no-store','Referrer-Policy':'no-referrer',
                   'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY',
                   'Content-Security-Policy':"default-src 'none'; connect-src 'self'; img-src blob:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"}

        async def page(req):
            return web.Response(text=VIEW,content_type='text/html',headers=headers)

        async def frame(req):
            auth = req.headers.get('Authorization','').encode()
            if not self.token or time.time()>=self.end or not secrets.compare_digest(
                    auth,('Bearer '+self.token).encode()):
                raise web.HTTPNotFound()
            if not self.state.frame or time.time()-self.state.last>5:
                return web.Response(status=204,headers=headers)
            nonce = os.urandom(12)
            data = nonce+AESGCM(self.key).encrypt(nonce,self.state.frame,None)
            return web.Response(body=data,headers=headers,content_type='application/octet-stream')

        app.router.add_get('/',page)
        app.router.add_get('/frame',frame)
        return app

    async def run(self,minutes):
        runner = web.AppRunner(self.viewer(),access_log=None,shutdown_timeout=1)
        proc = None
        try:
            with tempfile.TemporaryDirectory() as folder:
                exe = await helper(self.state.home,folder)
                await runner.setup()
                await web.TCPSite(runner,'127.0.0.1',0).start()
                origin = 'http://127.0.0.1:'+str(runner.addresses[0][1])
                proc = await asyncio.create_subprocess_exec(str(exe),'tunnel','--no-autoupdate',
                    '--protocol','http2','--url',origin,cwd=folder,stdin=asyncio.subprocess.DEVNULL,
                    stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT,
                    env={**os.environ,'HOME':folder,'USERPROFILE':folder})
                try:
                    async with asyncio.timeout(40):
                        found = None
                        while line := await proc.stdout.readline():
                            if b'status 429' in line:
                                self.error = 'limited'
                                return
                            found = found or re.search(rb'https://[a-z0-9-]+\.trycloudflare\.com\b',line)
                            if found and b'Registered tunnel connection' in line:
                                break
                        else:
                            raise RuntimeError('No tunnel')
                    self.token = secrets.token_urlsafe(32)
                    self.key = os.urandom(32)
                    secret = base64.urlsafe_b64encode(self.key).decode()
                    self.end = time.time()+minutes*60
                    self.url = found[0].decode()+'/#'+self.token+'.'+secret
                    try:
                        async with asyncio.timeout(minutes*60):
                            while await proc.stdout.readline():
                                if time.time()>=self.end:
                                    return
                            raise RuntimeError('Tunnel closed')
                    except TimeoutError:
                        pass
                finally:
                    self.clear()
                    if proc.returncode is None:
                        proc.kill()
                    await proc.communicate()
        except Exception:
            self.error = True
        finally:
            self.clear()
            await runner.cleanup()


VIEW = """<!doctype html><html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CamForFree · Live</title><style>body{background:#0c1015;color:white;font:16px system-ui;text-align:center;margin:5vh auto}img{width:100%;max-height:78vh;object-fit:contain}p{color:#80e4c6}</style>
<h2>CamForFree</h2><p id="msg">…</p><img id="video" hidden alt="Live">
<script>
const zh=navigator.language.startsWith('zh'), msg=document.getElementById('msg'), pic=document.getElementById('video')
const [token,secret]=location.hash.slice(1).split('.')
function hide(text){pic.hidden=true;msg.textContent=text;URL.revokeObjectURL(pic.src);pic.removeAttribute('src')}
async function view(){
 if(!token||!secret)return hide(zh?'链接不完整':'Open the full invitation link')
 const key=await crypto.subtle.importKey('raw',Uint8Array.from(atob(secret.replaceAll('-','+').replaceAll('_','/')),c=>c.charCodeAt(0)),'AES-GCM',false,['decrypt'])
 while(true){
  try{
   const r=await fetch('/frame',{headers:{Authorization:'Bearer '+token},cache:'no-store',signal:AbortSignal.timeout(6000)})
   if(r.status===404||r.status===403)return hide(zh?'分享已结束':'Sharing ended')
   if(r.status!==200)throw Error()
   const b=new Uint8Array(await r.arrayBuffer())
   const data=await crypto.subtle.decrypt({name:'AES-GCM',iv:b.slice(0,12)},key,b.slice(12))
   URL.revokeObjectURL(pic.src);pic.src=URL.createObjectURL(new Blob([data],{type:'image/jpeg'}))
   pic.hidden=false;msg.textContent=zh?'● 实时画面 · 仅观看':'● Live · View only'
  }catch{hide(zh?'画面不可用或分享已结束':'Unavailable or sharing ended');await new Promise(r=>setTimeout(r,2000))}
  await new Promise(r=>setTimeout(r,350))
 }
}
view().catch(()=>hide('Invalid link'))
</script></html>"""
