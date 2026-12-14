import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from recorder import command


class Resolution(unittest.TestCase):
    def test_source_ceiling(self):
        for source in ('2560x1440', '1920x1080'):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as folder:
                args = command('demo', 'clip', quality='2k')
                args.remove('-re')
                args[args.index('testsrc2=size=1280x720:rate=15')] = (
                    f'testsrc2=size={source}:rate=24:duration=1')
                subprocess.run(args, cwd=folder, stdout=subprocess.DEVNULL, check=True)
                clip = next(Path(folder).glob('clip*.mp4'))
                frame = subprocess.check_output([args[0],'-v','error','-i',str(clip),
                    '-frames:v','1','-c:v','mjpeg','-f','image2pipe','pipe:1'])
                with Image.open(io.BytesIO(frame)) as image:
                    self.assertEqual(image.size, tuple(map(int,source.split('x'))))
