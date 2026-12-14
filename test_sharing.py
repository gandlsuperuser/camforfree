import secrets
import time
import unittest
from types import SimpleNamespace

from aiohttp.test_utils import TestClient, TestServer
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from sharing import LiveShare


class ShareTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.share = LiveShare(SimpleNamespace(frame=b'test',last=time.time()))
        self.share.token = secrets.token_urlsafe(32)
        self.share.key = secrets.token_bytes(32)
        self.share.end = time.time()+60
        self.headers = {'Authorization':'Bearer '+self.share.token}
        self.client = TestClient(TestServer(self.share.viewer()))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)

    async def test_readonly(self):
        self.assertEqual((await self.client.get('/frame')).status,404)
        for path in ['/action','/status','/preview','/clip.mp4','/dashboard.url']:
            self.assertEqual((await self.client.get(path,headers=self.headers)).status,404)
        self.assertEqual((await self.client.post('/frame',headers=self.headers)).status,405)
        page = await (await self.client.get('/')).text()
        self.assertNotIn(self.share.token,page)
        r = await self.client.get('/frame',headers=self.headers)
        b = await r.read()
        self.assertEqual(AESGCM(self.share.key).decrypt(b[:12],b[12:],None),b'test')
        self.assertIn('no-store',r.headers['Cache-Control'])
        await self.share.stop()
        self.assertEqual((await self.client.get('/frame',headers=self.headers)).status,404)

    async def test_expiry(self):
        self.share.state.last -= 10
        self.assertEqual((await self.client.get('/frame',headers=self.headers)).status,204)
        self.share.end = time.time()-1
        self.assertEqual((await self.client.get('/frame',headers=self.headers)).status,404)
        with self.assertRaises(ValueError):
            self.share.start(60)
