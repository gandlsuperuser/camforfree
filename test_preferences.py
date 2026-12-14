import asyncio
import unittest
from pathlib import Path
import tempfile
from main import Monitor, LANGUAGES
from recorder import command


class Preferences(unittest.IsolatedAsyncioTestCase):
    async def test_switch(self):
        with tempfile.TemporaryDirectory() as path:
            h = Path(path)
            state = Monitor(h,h/'videos',True)
            self.assertEqual((state.language,state.quality),('en','2k'))
            options = dict(op='settings',limit=25,sensitivity=.01,seconds=60,
                           reserve=5,quality='2k',language='ar')
            state.start()
            try:
                initial=state.task
                await state.action(options)
                self.assertIs(initial,state.task)
                await asyncio.sleep(.3)
                await state.action(dict(options,quality='eco',seconds=180))
                self.assertIsNot(initial,state.task)
                await asyncio.sleep(2)
                self.assertTrue(state.frame)
            finally:
                await state.stop()
            loaded = Monitor(h,h/'videos',True)
            for k,v in dict(options,quality='eco',seconds=180).items():
                if k!='op': self.assertEqual(getattr(loaded,k),v)
            for bad in [dict(limit=-1),dict(reserve=0),dict(quality='bad'),
                        dict(seconds=4),dict(language='xyz')]:
                with self.assertRaises(ValueError):
                    await loaded.action(dict(options,**bad))
            self.assertEqual(loaded.quality,'eco')

    def test_languages(self):
        self.assertEqual(len(LANGUAGES),16)
        for d in LANGUAGES.values():
            self.assertTrue(all(d.values()))
            self.assertEqual(set(d),set(LANGUAGES['en']))
