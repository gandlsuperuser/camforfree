import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from main import Monitor
from recorder import command, lan_source


class LanTest(unittest.IsolatedAsyncioTestCase):
    def test_addresses(self):
        for host in ['192.168.2.3','10.1.2.3','172.30.5.9']:
            url = f'rtsp://{host}:554/channel/1'
            self.assertEqual(lan_source(url),url)
            args = command(url,None)
            self.assertIn('-rtsp_transport',args)
            self.assertNotIn('mpegts',args)
        for host in ['localhost','127.0.0.1','169.254.1.1','8.8.8.8','172.32.0.1',
                     'user:pass@10.0.0.2','10.0.0.2:99999','10.1.2.3/path?token=x']:
            with self.assertRaises(ValueError):
                lan_source('rtsp://'+host)

    async def test_connect_disconnect(self):
        with tempfile.TemporaryDirectory() as f:
            h = Path(f)
            m = Monitor(h,h/'clips')
            url = 'rtsp://192.168.1.3/stream'
            with patch.object(m,'start') as start:
                await m.action(dict(op='lan',url=url))
                start.assert_called_once()
            self.assertTrue(m.status()['lan'])
            self.assertNotIn(url,str(m.status()))
            m.configure()
            self.assertNotIn(url,m.settings.read_text())
            await m.action(dict(op='disconnect'))
            self.assertFalse(m.status()['lan'])
            self.assertEqual(m.phase,'login')
