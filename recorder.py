import asyncio
import io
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


class Archive:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.active = None

    def clips(self):
        return sorted((p for p in self.folder.glob('cam-*.mp4')
                       if PATTERN.fullmatch(p.name) and not p.is_symlink()
                       and p.is_file()), key=lambda p: p.stat().st_mtime_ns)

    def prune(self, limit, reserve=2*GB):
        files = self.clips()
        total = sum(p.stat().st_size for p in files)
        for path in files:
            if total <= limit and shutil.disk_usage(self.folder).free >= reserve:
                break
            if path != self.active and not path.with_suffix('.lock').exists():
                total -= path.stat().st_size
                path.unlink()
                path.with_suffix('.motion').unlink(missing_ok=True)
        return total, total <= limit and shutil.disk_usage(self.folder).free >= reserve


# Maximum width, frame rate, H.264 CRF and AAC bitrate.
PROFILES = {'eco': (854, 10, 30, '48k'), 'balanced': (1280, 12, 26, '64k'),
            'high': (1920, 15, 23, '96k'), '2k': (2560, None, 21, '128k')}


def command(source, prefix, seconds=60, quality='2k'):
    width, fps, crf, audio = PROFILES[quality]
    args = [imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-loglevel', 'error']
    if source == 'demo':
        args += ['-re','-f','lavfi','-i','testsrc2=size=1280x720:rate=15']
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
        prefix = datetime.now().strftime('cam-%Y%m%d-%H%M%S-') + uuid.uuid4().hex[:8]
    proc = await asyncio.create_subprocess_exec(*command(source,prefix,seconds,state.quality),
        cwd=archive.folder, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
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
                    archive.active = max(archive.folder.glob(prefix+'-*.mp4'),default=None)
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
        archive.active = None
        state.frame = None
