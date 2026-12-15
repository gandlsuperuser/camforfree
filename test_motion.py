import asyncio
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import recorder
from main import Monitor


class MotionTests(unittest.IsolatedAsyncioTestCase):
    async def test_settings(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root)
            m = Monitor(home,home/'clips',True)
            self.assertEqual(m.limit,5)
            self.assertTrue(m.compact)
            opts = dict(op='settings',limit=5,sensitivity=.035,motionOnly=True,compact=False)
            await m.action(opts)
            saved = Monitor(home,home/'clips',True)
            self.assertTrue(saved.motion_only)
            self.assertFalse(saved.compact)
            with self.assertRaises(ValueError):
                await saved.action(dict(opts,motionOnly='false'))

    async def test_idle_trigger_and_finish(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root)
            m = Monitor(home,home/'clips',True)
            m.motion_only = True
            m.quality = 'eco'
            original = recorder.command
            def fixture(*args):
                cmd = original(*args)
                cmd[cmd.index('-i')+1] = 'color=black:size=640x360:rate=15'
                return cmd
            with patch('recorder.command',fixture):
                job = asyncio.create_task(recorder.capture(m,'demo'))
                try:
                    await asyncio.sleep(4)
                    self.assertTrue(m.frame)
                    self.assertEqual(m.event,0)
                    self.assertEqual(list(m.archive.work.glob('*.mp4')),[])
                    m.event = m.last
                    for _ in range(40):
                        await asyncio.sleep(.5)
                        if m.archive.clips() and not m.archive.active:
                            break
                    self.assertFalse(job.done())
                    self.assertIsNone(m.archive.active)
                    clips = m.archive.clips()
                    self.assertEqual(len(clips),1)
                    self.assertTrue(clips[0].with_suffix('.motion').exists())
                    subprocess.run([recorder.imageio_ffmpeg.get_ffmpeg_exe(),'-v','error',
                                    '-xerror','-i',str(clips[0]),'-f','null','-'],check=True)
                finally:
                    job.cancel()
                    await asyncio.gather(job,return_exceptions=True)
