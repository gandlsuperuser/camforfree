import asyncio
from collections import deque
import io
import ipaddress
import os
import re
import shutil
import time
import uuid
from datetime import datetime
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageChops

GB = 1000**3
PATTERN = re.compile(r"cam-\d{8}-\d{6}-[a-f0-9]{8}-\d+\.mp4")


DATED = re.compile(r"(\d{4}-\d{2}-\d{2})_(\d{2}-\d{2}-\d{2})(?:-\d+)?\.mp4")
WORK = re.compile(r"[a-f0-9]{32}-\d+\.mp4")


def clip_date(path):
    match = DATED.fullmatch(path.name)
    if match:
        return match[1]+' '+match[2].replace('-',':')
    return datetime.fromtimestamp(path.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')


class Archive:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.active = None

        # FFmpeg writes numbered parts here. Publish only closed clips, so
        # Windows never needs to rename a file held by the encoder.
        self.work = self.folder/'.camforfree-clips'
        if self.work.is_symlink() or getattr(self.work,'is_junction',lambda:False)():
            raise ValueError('Invalid recording metadata folder')
        self.work.mkdir(mode=0o700,exist_ok=True)
        self.started = {}

    def publish(self, part):
        info = part.stat()
        start = self.started.get(part,getattr(info,'st_birthtime',info.st_mtime))
        stamp = datetime.fromtimestamp(start).strftime('%Y-%m-%d_%H-%M-%S')
        for n in range(10000):
            name = stamp if n==0 else f'{stamp}-{n:02d}'
            target = self.folder/(name+'.mp4')
            if any(os.path.lexists(target.with_suffix(ext)) for ext in ('.lock','.motion')):
                continue
            try:
                # Exclusive reservation also protects an unrelated same-name file.
                target.touch(mode=0o600,exist_ok=False)
            except FileExistsError:
                continue
            try:
                # Keep ownership information outside the visible video library.
                tag = self.work/f'{target.name}.{info.st_ino}.owned'
                tag.touch(mode=0o600,exist_ok=False)
                try:
                    part.replace(target)
                except OSError:
                    tag.unlink(missing_ok=True)
                    raise
            except OSError:
                target.unlink(missing_ok=True)
                raise
            self.started.pop(part,None)
            for ext in ('.motion','.lock'):
                marker = part.with_suffix(ext)
                if marker.is_file():
                    marker.replace(target.with_suffix(ext))
            return target
        raise FileExistsError('Too many clips at the same timestamp')

    def finish_parts(self, prefix=None):
        parts = sorted(p for p in self.work.glob((prefix or '')+'*.mp4')
                       if WORK.fullmatch(p.name) and not p.is_symlink() and p.is_file())
        self.active = parts.pop() if prefix and parts else None
        if self.active and self.active not in self.started:
            self.started[self.active] = getattr(self.active.stat(),'st_birthtime',time.time())
        for part in parts:
            self.publish(part)

    def clips(self):
        owned = {p.name for p in self.work.glob('*.owned')}
        files = []
        for p in self.folder.glob('*.mp4'):
            if p.is_symlink() or not p.is_file():
                continue
            if PATTERN.fullmatch(p.name) or (DATED.fullmatch(p.name) and
                    f'{p.name}.{p.stat().st_ino}.owned' in owned):
                files.append(p)
        if self.active and self.active.parent == self.work and self.active.is_file():
            files.append(self.active)
        return sorted(files,key=lambda p:p.stat().st_mtime_ns)

    def prune(self, limit, reserve=2*GB):
        files = self.clips()
        total = sum(p.stat().st_size for p in files)
        for path in files:
            if total <= limit and shutil.disk_usage(self.folder).free >= reserve:
                break
            if path != self.active and not path.with_suffix('.lock').exists():
                info = path.stat()
                total -= info.st_size
                path.unlink()
                if DATED.fullmatch(path.name):
                    (self.work/f'{path.name}.{info.st_ino}.owned').unlink(missing_ok=True)
                path.with_suffix('.motion').unlink(missing_ok=True)
        return total, total <= limit and shutil.disk_usage(self.folder).free >= reserve


# Maximum width, frame rate, H.264 CRF and AAC bitrate.
PROFILES = {'eco': (854, 10, 30, '48k'), 'balanced': (1280, 12, 26, '64k'),
            'high': (1920, 15, 23, '96k'), '2k': (2560, None, 21, '128k')}


def lan_source(url):
    # Only explicit, credential-free camera paths on private IPv4 networks.
    match = re.fullmatch(r'rtsp://([0-9.]+)(?::([0-9]{1,5}))?(/[a-zA-Z0-9_./~-]*)?',url)
    if not match or len(url)>512 or not 1<=int(match[2] or 554)<=65535:
        raise ValueError('RTSP address')
    host = ipaddress.IPv4Address(match[1])
    if not any(host in ipaddress.IPv4Network(net) for net in
               ('192.168.0.0/16','10.0.0.0/8','172.16.0.0/12')):
        raise ValueError('Private IPv4 required')
    return url


def command(source, prefix, seconds=60, quality='2k', compact=False, events=False):
    width, fps, crf, audio = PROFILES[quality]
    if compact:
        crf = min(crf+5,33)
        audio = '64k' if quality in ('2k','high') else '48k'
    args = [imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-loglevel', 'error']
    if source == 'demo':
        args += ['-re','-f','lavfi','-i','testsrc2=size=1280x720:rate=15']
    elif source.startswith('rtsp://'):
        args += ['-protocol_whitelist','tcp,rtp,rtsp','-rtsp_transport','tcp',
                 '-timeout','12000000','-analyzeduration','2000000',
                 '-f','rtsp','-i',lan_source(source)]
    else:
        args += ['-rw_timeout','25000000','-fflags','+genpts+discardcorrupt',
                 '-analyzeduration','6000000','-probesize','12000000','-f','mpegts','-i',source]
    if prefix or events:
        # The 2K profile retains source cadence and never enlarges the input.
        filters = f'scale=min({width}\\,iw):-2'
        if fps:
            filters += f',fps={fps}'
        args += ['-map','0:v:0','-map','0:a:0?','-c:a','aac','-b:a',audio,
                 '-vf',filters,'-fps_mode','vfr','-pix_fmt','yuv420p',
                 '-c:v','libx264','-preset','veryfast','-crf',str(crf),'-g',str(2*(fps or 24)),
                 '-force_key_frames',f'expr:gte(t,n_forced*{2 if events else seconds})']
        if events:
            # Reserve descriptor 2 for binary fragmented MP4. Keep the preview on stdout.
            args[args.index('error')] = 'quiet'
            args += ['-movflags','+frag_keyframe+empty_moov+default_base_moof+skip_trailer',
                     '-flush_packets','1','-f','mp4','pipe:2']
        else:
            args += segment_args(prefix,seconds)
    return args + ['-map','0:v:0','-an','-vf','fps=6,scale=960:-2','-q:v','4',
                   '-c:v','mjpeg','-f','image2pipe','pipe:1']


def motion(previous, frame):
    with Image.open(io.BytesIO(frame)) as image:
        thumb = image.convert('L').resize((80,45))
    if previous is None:
        return thumb, 0
    hist = ImageChops.difference(previous,thumb).histogram()
    return thumb, sum(hist[26:])/3600


def segment_args(prefix, seconds):
    return ['-f','segment','-segment_time',str(seconds),'-reset_timestamps','1',
            '-segment_format_options','movflags=+frag_keyframe+empty_moov+default_base_moof',
            prefix+'-%05d.mp4']


async def record_events(state, stream, seconds, tail=8):
    """Keep keyframe-aligned fragments in RAM. Only remux to disk during an event."""
    archive = state.archive
    init = bytearray()
    fragment = bytearray()
    recent = deque(maxlen=2)
    writer = None
    last_trigger = state.event

    async def finish():
        nonlocal writer
        if writer is None:
            return
        try:
            writer.stdin.close()
            await asyncio.wait_for(writer.wait(),8)
            if writer.returncode:
                raise RuntimeError('Event muxer failed')
        finally:
            if writer.returncode is None:
                writer.kill()
                await writer.wait()
            archive.finish_parts(prefix)
            if archive.active:
                archive.active.with_suffix('.motion').touch()
            archive.finish_parts()
            writer = None

    try:
        while True:
            try:
                head = await stream.readexactly(8)
            except asyncio.IncompleteReadError as exc:
                if exc.partial:
                    raise
                return
            size = int.from_bytes(head[:4],'big')
            if not 8<=size<=32*1024*1024:
                raise ValueError('Invalid MP4 box')
            box = head + await stream.readexactly(size-8)
            if head[4:] in (b'ftyp',b'moov'):
                init.extend(box)
                continue
            fragment.extend(box)
            if head[4:]!=b'mdat':
                continue
            recent.append(bytes(fragment))
            fragment.clear()
            if writer is None:
                if state.event<=last_trigger:
                    continue
                prefix = uuid.uuid4().hex
                writer = await asyncio.create_subprocess_exec(
                    imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-f','mp4',
                    '-analyzeduration','100000','-probesize','32768','-i','pipe:0',
                    '-map','0','-c','copy',*segment_args(prefix,seconds),
                    cwd=archive.work,stdin=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
                writer.stdin.write(init)
            last_trigger = state.event
            while recent:
                writer.stdin.write(recent.popleft())
            await writer.stdin.drain()
            archive.finish_parts(prefix)
            if archive.active:
                archive.active.with_suffix('.motion').touch()
            if time.time()-last_trigger>=tail:
                await finish()
    finally:
        await finish()


async def capture(state, source, seconds=None):
    seconds = seconds or state.seconds
    archive = state.archive
    prefix = None
    events = state.record and state.motion_only
    if state.record and not events:
        prefix = uuid.uuid4().hex
    proc = await asyncio.create_subprocess_exec(*command(source,prefix,seconds,state.quality,state.compact,events),
        cwd=archive.work, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE if events else asyncio.subprocess.DEVNULL,
        limit=4*1024*1024)
    job = asyncio.create_task(record_events(state,proc.stderr,seconds)) if events else None
    previous = None
    check = 0
    try:
        while True:
            frame = await asyncio.wait_for(proc.stdout.readuntil(b'\xff\xd9'), 35)
            if job and job.done():
                job.result()
            state.frame = frame
            state.last = time.time()
            if state.last >= check:
                check = state.last + .5
                if prefix:
                    archive.finish_parts(prefix)
                previous, score = motion(previous,frame)
                if score >= state.sensitivity:
                    state.event = state.last
                    if archive.active:
                        archive.active.with_suffix('.motion').touch()
    finally:
        if job:
            # Let the encoder flush the last short fragment before closing the event.
            if proc.returncode is None and not proc.stdin.is_closing():
                proc.stdin.write(b'q')
            async def drain_preview():
                while await proc.stdout.read(65536):
                    pass
            drain = asyncio.create_task(drain_preview())
            await asyncio.wait([job],timeout=5)
            if not job.done():
                job.cancel()
            drain.cancel()
            await asyncio.gather(job,drain,return_exceptions=True)
        # Give FFmpeg a chance to finalize the last MP4 on Windows too.
        try:
            await asyncio.wait_for(proc.communicate(b'q' if proc.returncode is None and not job else None), 5)
        except asyncio.TimeoutError:
            if proc.returncode is None:
                proc.kill()
            await proc.communicate()
        state.frame = None
        if prefix:
            archive.finish_parts()
