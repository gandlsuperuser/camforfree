import asyncio
import contextlib
import json
import logging
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
import webbrowser
from datetime import datetime

from aiohttp import web, ClientSession, ClientTimeout
from sharing import LiveShare
from recorder import Archive, GB, capture

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'relay'))
import app as relay
from recorder import PROFILES, clip_date, lan_source

LANGUAGES = {}
for line in (ROOT/'locales.txt').read_text(encoding='utf8').splitlines():
    if not line.strip():
        continue
    code, name, *strings = line.split('|')
    if code=='keys':
        keys = strings
    else:
        LANGUAGES[code] = dict(zip(keys, strings, strict=True), native=name)



LEGACY = Path.home()/'.mobot/blink/session.json'


class Monitor:
    def __init__(self, home, folder, demo=False):
        self.home = home
        self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.archive = Archive(folder)
        self.settings = home/'settings.json'
        cfg = json.loads(self.settings.read_text(encoding='utf-8')) if self.settings.exists() else {}
        self.name = cfg.get('camera','')
        self.limit = cfg.get('limit',5)
        self.motion_only = cfg.get('motionOnly',False)
        self.compact = cfg.get('compact',True)
        self.record = cfg.get('record',True)
        self.sensitivity = cfg.get('sensitivity',.035)
        self.quality = cfg.get('quality','2k')
        self.seconds = cfg.get('seconds',60)
        self.reserve = cfg.get('reserve',2)
        self.language = cfg.get('language','en')
        self.share = LiveShare(self)
        self.lan = None
        self.demo = demo
        self.frame = self.client = self.blink = self.task = None
        self.last = self.event = 0
        self.phase = 'demo' if demo else 'login'
        self.message = ''
        self.done = asyncio.Event()
        self.lock = asyncio.Lock()
        relay.STATE = home/'session.json'
        relay.save_auth = self.save

    def save(self, blink):
        data = dict(blink.auth.login_attributes)
        data.pop('password',None)
        relay.atomic_json(relay.STATE,data)

    def configure(self):
        relay.atomic_json(self.settings,dict(camera=self.name,limit=self.limit,motionOnly=self.motion_only,compact=self.compact,
            record=self.record,sensitivity=self.sensitivity,quality=self.quality,
            seconds=self.seconds,reserve=self.reserve,language=self.language))

    async def connect(self, data=None, code=None):
        if code:
            ok = await self.blink.send_2fa_code(code)
        else:
            if self.client:
                await self.client.close()
            self.client = ClientSession(timeout=ClientTimeout(total=45))
            self.blink = relay.Blink(session=self.client)
            self.blink.auth = relay.Auth(data,no_prompt=True,session=self.client,
                                        callback=lambda:self.save(self.blink))
            try:
                ok = await self.blink.start()
            except relay.BlinkTwoFARequiredError:
                self.phase = 'code'
                return
        if not ok or not self.blink.available:
            raise ValueError('login')
        self.save(self.blink)
        names = list(self.blink.cameras)
        if not names:
            raise ValueError('camera')
        if len(names)==1:
            self.name = names[0]
        if self.name in names:
            self.configure()
            self.start()
        else:
            self.phase = 'choose'

    def start(self):
        self.phase = 'connecting'
        self.task = asyncio.create_task(self.run())

    async def stop(self):
        await self.share.stop()
        if self.task:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
            self.task = None
        self.phase = 'paused'
        self.frame = None

    async def run(self):
        failures = 0
        while True:
            self.message = ""
            self.phase = 'connecting'
            start = time.time()
            try:
                if self.record and not self.archive.prune(self.limit*GB,self.reserve*GB)[1]:
                    self.phase = 'full'
                    await asyncio.sleep(15)
                    continue
                if self.demo:
                    await capture(self,'demo')
                elif self.lan:
                    await capture(self,self.lan)
                else:
                    camera = self.blink.cameras[self.name]
                    original = await asyncio.wait_for(relay.open_live_session(camera),45)
                    stream = relay.ReliableStream(original)
                    await stream.start(host='127.0.0.1',port=0)
                    jobs = [asyncio.create_task(stream.feed()),
                            asyncio.create_task(capture(self,stream.url))]
                    try:
                        done,_ = await asyncio.wait(jobs,return_when=asyncio.FIRST_COMPLETED)
                        for job in done:
                            job.result()
                    finally:
                        for job in jobs:
                            job.cancel()
                        await asyncio.gather(*jobs,return_exceptions=True)
                        stream.stop()
            except (relay.BlinkTwoFARequiredError, NotImplementedError):
                await self.share.stop()
                self.phase = 'login'
                self.message = '请重新登录或检查机型是否支持 IMMIS'
                return
            except Exception as exc:
                import traceback
                where = traceback.extract_tb(exc.__traceback__)[-1]
                self.message = '直播中断，自动重试 · '+type(exc).__name__+' '+Path(where.filename).name+str(where.lineno)
            self.phase = 'retry'
            failures = 0 if time.time()-start>45 else min(failures+1,6)
            await asyncio.sleep(min(120,2**failures*2))

    async def maintenance(self):
        while True:
            await asyncio.sleep(10)
            if self.record and self.task and self.frame:
                try:
                    ok = self.archive.prune(self.limit*GB,self.reserve*GB)[1]
                except OSError:
                    ok = False
                if not ok:
                    async with self.lock:
                        await self.stop()
                        self.start()

    def status(self):
        clips = self.archive.clips()
        size = 0
        if self.archive.active:
            with contextlib.suppress(OSError):
                size = self.archive.active.stat().st_size
        return dict(share=self.share.info(),lan=bool(self.lan),partBytes=size,version='1.2',legacy=not self.demo and LEGACY.is_file(),phase='live' if self.frame and time.time()-self.last<5 else self.phase,
            message=self.message if self.phase!='connecting' else '', name=self.name, demo=self.demo, record=self.record,
            cameras=list(self.blink.cameras) if self.blink and self.phase=='choose' else [],
            limit=self.limit,motionOnly=self.motion_only,compact=self.compact, sensitivity=self.sensitivity, event=self.event,
            quality=self.quality, seconds=self.seconds,reserve=self.reserve,language=self.language,
            used=round(sum(p.stat().st_size for p in clips)/GB,3),
            folder=str(self.archive.folder),active=self.archive.active is not None,
            clips=[dict(file=p.name, locked=p.with_suffix('.lock').exists(),
                        motion=p.with_suffix('.motion').exists(),
                        date=clip_date(p))
                   for p in reversed(clips) if p!=self.archive.active and p.stat().st_size>1024])

    async def action(self,d):
        op = d['op']
        self.message = ''
        if op=='quit':
            self.done.set()
        elif op=='share':
            self.share.start(d['minutes'])
        elif op=='unshare':
            await self.share.stop()
        elif op=='lan' and not self.demo and self.phase=='login':
            self.lan = lan_source(d['url'].strip())
            self.start()
        elif op=='disconnect' and self.lan:
            await self.stop()
            self.lan = None
            self.phase = 'login'
        elif op=='import' and self.phase=='login' and not self.demo:
            data = json.loads(LEGACY.read_text(encoding='utf-8'))
            data.pop('password',None)
            await self.connect(data)
        elif op=='login' and self.phase=='login':
            await self.connect(dict(username=d['email'].strip(),password=d['password']))
        elif op=='code' and self.phase=='code':
            await self.connect(code=d['code'].strip())
        elif op=='choose' and self.phase=='choose' and d['name'] in self.blink.cameras:
            self.name = d['name']
            self.configure()
            self.start()
        elif op=='logout' and not self.lan:
            await self.stop()
            if self.client:
                await self.client.close()
            self.blink = None
            relay.STATE.unlink(missing_ok=True)
            self.name = ''
            self.configure()
            self.phase = 'login'
        elif op=='switch' and self.blink and not self.lan:
            await self.stop()
            self.phase = 'choose'
        elif op=='pause':
            await self.stop()
        elif op=='resume' and self.phase=='paused':
            self.start()
        elif op=='settings':
            motion_only = d.get('motionOnly',self.motion_only)
            compact = d.get('compact',self.compact)
            if type(motion_only) is not bool or type(compact) is not bool:
                raise ValueError()
            limit = d['limit']
            threshold = float(d['sensitivity'])
            seconds = d.get('seconds',self.seconds)
            reserve = d.get('reserve',self.reserve)
            quality = d.get('quality',self.quality)
            language = d.get('language',self.language)
            if (type(limit) is not int or not 1<=limit<=5000 or
                threshold not in (.1,.035,.01) or quality not in PROFILES or
                seconds not in (60,180,300) or reserve not in (2,5,10) or
                language not in LANGUAGES):
                raise ValueError()
            restart = self.task and self.record and (seconds,quality,motion_only,compact)!=(self.seconds,self.quality,self.motion_only,self.compact)
            old = self.limit,self.sensitivity,self.seconds,self.reserve,self.quality,self.language,self.motion_only,self.compact
            self.limit,self.sensitivity,self.seconds,self.reserve,self.quality,self.language,self.motion_only,self.compact = (
                limit,threshold,seconds,reserve,quality,language,motion_only,compact)
            try:
                self.configure()
            except OSError:
                self.limit,self.sensitivity,self.seconds,self.reserve,self.quality,self.language,self.motion_only,self.compact = old
                raise
            if restart:
                await self.stop()
                self.start()
        elif op=='record':
            running = self.task is not None
            await self.stop()
            self.record = not self.record
            self.configure()
            if running:
                self.start()
        elif op=='snapshot' and self.frame:
            path = self.archive.folder/datetime.now().strftime('photo-%Y%m%d-%H%M%S-%f.jpg')
            path.write_bytes(self.frame)
        elif op=='folder':
            if sys.platform=='win32':
                os.startfile(self.archive.folder)
            else:
                subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(self.archive.folder)])
        elif op=='protect':
            p = self.archive.folder/d['file']
            if p not in self.archive.clips():
                raise ValueError()
            marker = p.with_suffix('.lock')
            if marker.exists():
                marker.unlink()
            else:
                marker.touch()
        else:
            raise ValueError()


async def serve(state):
    # Recover unfinished files only after obtaining the single-instance lock.
    state.archive.finish_parts()
    key = secrets.token_urlsafe(32)
    async def handle(req):
        if req.host!=host or req.match_info['key']!=key:
            raise web.HTTPNotFound()
        path = req.match_info['path']
        if req.method=='POST':
            if req.headers.get('Origin')!='http://'+host or path!='action':
                raise web.HTTPForbidden()
            async with state.lock:
                try:
                    await state.action(await req.json())
                except Exception as exc:
                    logging.warning('Request failed (%s)',type(exc).__name__)
                    return web.json_response({'error':'操作失败，请检查网络、登录信息或存储空间'},status=400)
            return web.json_response({})
        if path=='':
            return web.Response(text=(ROOT/'index.html').read_text(encoding='utf8'),content_type='text/html')
        if path=='locales':
            return web.json_response(LANGUAGES)
        if path=='logo.png':
            return web.FileResponse(ROOT/'assets'/'CamForFree.png')
        if path=='status':
            return web.json_response(state.status())
        if path=='preview' and state.frame:
            return web.Response(body=state.frame,content_type='image/jpeg')
        p = state.archive.folder/path
        if p in state.archive.clips() and p!=state.archive.active:
            return web.FileResponse(p)
        raise web.HTTPNotFound()

    async def headers(req,res):
        res.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
            'X-Frame-Options':'DENY','Cross-Origin-Resource-Policy':'same-origin',
            'Content-Security-Policy':"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"})
    api = web.Application(client_max_size=8192)
    api.on_response_prepare.append(headers)
    api.router.add_route('*','/{key}/{path:[^/]*}',handle)
    runner = web.AppRunner(api,access_log=None)
    await runner.setup()
    site = web.TCPSite(runner,'127.0.0.1',0)
    await site.start()
    host = '127.0.0.1:'+str(runner.addresses[0][1])
    url = f'http://{host}/{key}/'
    link = state.home/'dashboard.url'
    link.write_text(url)
    if sys.stdout:
        print(url,flush=True)
    if '--headless' not in sys.argv:
        webbrowser.open(url)
    maint = asyncio.create_task(state.maintenance())
    try:
        async with state.lock:
            if state.demo:
                state.start()
            elif relay.STATE.exists():
                state.phase = 'connecting'
                try:
                    await state.connect(json.loads(relay.STATE.read_text(encoding='utf-8')))
                except Exception:
                    state.phase = 'login'
                    state.message = '请重新登录 Blink'
        await state.done.wait()
    finally:
        link.unlink(missing_ok=True)
        maint.cancel()
        await runner.cleanup()
        await state.stop()
        if state.client:
            await state.client.close()


if __name__=='__main__':
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    demo = '--demo' in sys.argv
    base = Path(tempfile.mkdtemp()) if demo else Path.home()
    monitor = Monitor(base/'.camforfree',base/'blink',demo)
    if os.name in ('posix','nt'):
        lock = (monitor.home/'running').open('a+b')
        try:
            if os.name=='nt':
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except (BlockingIOError, PermissionError):
            import re
            url = (monitor.home/'dashboard.url').read_text(encoding='utf-8')
            if re.fullmatch(r'http://127[.]0[.]0[.]1:[0-9]+/[A-Za-z0-9_-]+/',url):
                webbrowser.open(url)
            sys.exit()
    asyncio.run(serve(monitor))
