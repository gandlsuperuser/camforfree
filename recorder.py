import asyncio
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


def command(source, prefix, seconds=60, quality='2k'):
    width, fps, crf, audio = PROFILES[quality]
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
    if prefix:
        # The 2K profile retains source cadence and never enlarges the input.
        filters = f'scale=min({width}\\,iw):-2'
        if fps:
            filters += f',fps={fps}'
        args += ['-map','0:v:0','-map','0:a:0?','-c:a','aac','-b:a',audio,
                 '-vf',filters,'-fps_mode','vfr','-pix_fmt','yuv420p',
                 '-c:v','libx264','-preset','veryfast','-crf',str(crf),'-g',str(2*(fps or 24)),
                 '-force_key_frames',f'expr:gte(t,n_forced*{seconds})',
                 '-f','segment','-segment_time',str(seconds),'-reset_timestamps','1',
                 '-segment_format_options','movflags=+frag_keyframe+empty_moov+default_base_moof',
                 prefix+'-%05d.mp4']
    return args + ['-map','0:v:0','-an','-vf','fps=6,scale=960:-2','-q:v','4',
                   '-c:v','mjpeg','-f','image2pipe','pipe:1']


def motion(previous, frame):
    with Image.open(io.BytesIO(frame)) as image:
        thumb = image.convert('L').resize((80,45))
    if previous is None:
        return thumb, 0
    hist = ImageChops.difference(previous,thumb).histogram()
    return thumb, sum(hist[26:])/3600


async def capture(state, source, seconds=None):
    seconds = seconds or state.seconds
    archive = state.archive
    prefix = None
    if state.record:
        prefix = uuid.uuid4().hex
    proc = await asyncio.create_subprocess_exec(*command(source,prefix,seconds,state.quality),
        cwd=archive.work, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        limit=4*1024*1024)
    previous = None
    check = 0
    try:
        while True:
            frame = await asyncio.wait_for(proc.stdout.readuntil(b'\xff\xd9'), 35)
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
        # Give FFmpeg a chance to finalize the last MP4 on Windows too.
        try:
            await asyncio.wait_for(proc.communicate(b'q' if proc.returncode is None else None), 5)
        except asyncio.TimeoutError:
            if proc.returncode is None:
                proc.kill()
            await proc.communicate()
        state.frame = None
        if prefix:
            archive.finish_parts()
