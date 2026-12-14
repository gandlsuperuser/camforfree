import hashlib
import os
from pathlib import Path
import plistlib
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uninstall import uninstall


class RemovalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home/'CamForFree Test'
        self.root.mkdir()
        self.state = self.home/'.camforfree'
        self.state.mkdir()
        self.session = self.state/'session.json'
        self.session.write_text('{}')
        self.video = self.home/'blink/video.mp4'
        self.video.parent.mkdir()
        self.video.write_bytes(b'keep')
        for name in ('main.py','recorder.py','locales.txt','notes.txt'):
            (self.root/name).write_text('original')
        digest = hashlib.sha256(b'original').hexdigest()
        (self.root/'uninstall-files.txt').write_text(
            f'{digest}  main.py\n{digest}  recorder.py\n{digest}  ../outside\n')
        (self.root/'recorder.py').write_text('modified')
        (self.home/'outside').write_text('original')
        self.app = self.home/'Applications/CamForFree.app/Contents'
        (self.app/'MacOS').mkdir(parents=True)
        (self.app/'MacOS/CamForFree').touch()
        (self.app/'Info.plist').write_bytes(plistlib.dumps(
            {'CFBundleIdentifier':'org.camforfree.monitor'}))

    def remove(self, confirm='UNINSTALL', mac=True, preview=False):
        with patch('builtins.input',return_value=confirm), patch('builtins.print'):
            uninstall(self.root,self.home,mac,preview)
        self.assertEqual(self.video.read_bytes(),b'keep')
        self.assertTrue((self.home/'outside').exists())
        self.assertTrue((self.root/'notes.txt').exists())
        self.assertEqual((self.root/'recorder.py').read_text(),'modified')

    def test_cancel_preview_and_remove(self):
        self.remove(preview=True)
        self.remove('')
        self.assertTrue(self.session.exists())
        self.assertTrue(self.app.exists())
        self.remove()
        self.assertFalse(self.session.exists())
        self.assertFalse(self.app.exists())
        self.assertFalse((self.root/'main.py').exists())

    def test_other_app_and_checkout(self):
        (self.root/'.git').mkdir()
        (self.app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'other'}))
        self.remove()
        self.assertTrue(self.app.exists())
        self.assertTrue((self.root/'main.py').exists())

    @unittest.skipIf(os.name=='nt','symlink permission depends on Windows policy')
    def test_symlink(self):
        (self.root/'.venv').symlink_to(self.video.parent)
        self.remove()
        self.assertTrue((self.root/'.venv').is_symlink())

    def test_windows_layout(self):
        env = self.root/'.venv-win'
        (env/'Scripts').mkdir(parents=True)
        (env/'Scripts/python.exe').touch()
        (env/'pyvenv.cfg').touch()
        self.remove(mac=False)
        self.assertFalse(env.exists())
        self.assertTrue(self.app.exists())
