import asyncio
import tempfile
import unittest
import subprocess
from pathlib import Path
import imageio_ffmpeg
from main import Monitor
from recorder import capture


class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        self.state = Monitor(folder,folder/'blink',True)

    def test_cleanup(self):
        a = self.state.archive
        other = a.folder/'family.mp4'
        other.write_bytes(b'family')
        files = [a.folder/f'cam-20260101-000000-12345678-{i}.mp4' for i in range(4)]
        for f in files:
            f.write_bytes(b'123')
        files[0].with_suffix('.lock').touch()
        a.active = files[-1]
        self.assertEqual(a.prune(6,0),(6,True))
        self.assertEqual(set(a.clips()),{files[0],files[-1]})
        self.assertTrue(other.exists())
        self.assertFalse(a.prune(1,0)[1])

    async def test_video(self):
        s = self.state
        job = asyncio.create_task(capture(s,'demo',2))
        await asyncio.sleep(5)
        job.cancel()
        await asyncio.gather(job,return_exceptions=True)
        if not job.cancelled():
            job.result()
        clips = s.archive.clips()
        self.assertGreaterEqual(len(clips),2)
        for clip in clips:
            self.assertRegex(clip.name,r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}\.mp4$")
        self.assertGreater(s.event,0)
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-xerror',
                        '-i',str(clips[0]),'-f','null','-'],check=True)

    def test_dates_collisions_and_retention(self):
        from datetime import datetime
        from recorder import clip_date
        a = self.state.archive
        when = datetime(2026,12,13,18,45,30)
        foreign = a.folder/'2026-12-13_18-45-30.mp4'
        foreign.write_bytes(b'keep')
        def publish(i):
            part = a.work/('a'*32+f'-{i:05d}.mp4')
            part.write_bytes(b'123')
            part.with_suffix('.motion').touch()
            a.started[part] = when.timestamp()
            return a.publish(part)
        first, second = publish(0),publish(1)
        self.assertEqual(first.name,'2026-12-13_18-45-30-01.mp4')
        self.assertEqual(second.name,'2026-12-13_18-45-30-02.mp4')
        self.assertEqual(clip_date(first),'2026-12-13 18:45:30')
        first.with_suffix('.lock').touch()
        self.assertEqual(a.prune(3,0),(3,True))
        self.assertTrue(first.with_suffix('.motion').exists())
        self.assertFalse(second.with_suffix('.motion').exists())
        self.assertEqual(foreign.read_bytes(),b'keep')
        self.assertEqual(a.clips(),[first])
