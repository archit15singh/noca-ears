import math
import unittest
import numpy as np

from ears import hear, decide, match
from noca import resolve


def tone(hz=440, gain=.1):
    return gain*np.sin(2*math.pi*hz*np.arange(24000)/48000)


class TestListening(unittest.TestCase):
    def test_estimate(self):
        note = hear(tone(247.39))
        self.assertAlmostEqual(note.hz, 247.39, places=2)
        self.assertAlmostEqual(note.db, -23.01, places=1)

    def test_reject(self):
        for x in [np.zeros(24000), tone(2500), [1], tone()*np.nan]:
            with self.assertRaises(ValueError):
                hear(x)

    def test_steps(self):
        ref = hear(tone())
        for x, action in [(tone(330), 'Pitch up 5'), (tone(466), 'Pitch down 1'),
                          (tone(gain=.06), 'Louder'), (tone(gain=.14), 'Softer'),
                          (tone()+tone(880, .05), 'Next wave'), (tone(), None)]:
            self.assertEqual(decide(ref, hear(x)), action)

    def test_stuck(self):
        result = match(lambda button: tone(440 if button == 'Reference' else 220), limit=4)
        self.assertFalse(result['matched'])
        self.assertEqual(len(result['trace']), 5)

    def test_buttons(self):
        self.assertEqual(resolve('[3]<button />\n\tSample\n[5]<button />\n\tSofter', 'Sample'), [3])

    def test_wav(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from run import write_wav
        from ears import read_wav
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'sample.wav'
            write_wav(path, tone())
            self.assertAlmostEqual(hear(read_wav(path)).hz, 440, places=2)
            write_wav(path, tone()[:500])
            with self.assertRaises(ValueError):
                read_wav(path)

    def test_published_audio(self):
        from pathlib import Path
        from ears import read_wav
        for name in ['noca', 'playwright', 'external']:
            folder = Path(__file__).parent/'evidence'/name
            ref, start, final = [hear(read_wav(folder/(f+'.wav')))
                                 for f in ('reference', 'start', 'final')]
            self.assertIsNotNone(decide(ref, start))
            self.assertIsNone(decide(ref, final))

    def test_relative_controls(self):
        from ears import fine_decide
        reference = hear(tone(500, .4))
        label = fine_decide(reference, hear(tone(440)))
        cents, gain = map(float, label.removeprefix('Trim ').split(','))
        self.assertAlmostEqual(440*2**(cents/1200), 500, places=2)
        self.assertAlmostEqual(.1*10**(gain/20), .4, places=3)
        self.assertIsNone(fine_decide(reference, reference))

    def test_modulation(self):
        from ears import modulation
        steady = tone(500)
        self.assertEqual(modulation(steady, hear(steady)), '')
        varying = steady*(1+.09*tone(18, 1))
        curve = modulation(varying, hear(varying))
        self.assertEqual(len(curve.split(','))-1, 250)
        pairs = np.fromstring(curve[1:], sep=',').reshape(125, 2)
        self.assertLess(abs(pairs[:, 1]).max(), .01)
        self.assertGreater(np.std(pairs[:, 0]), .05)

    def test_signal_reports(self):
        import json
        from pathlib import Path
        from signals import commons
        base = Path(__file__).parent
        manifest = json.loads((base/'signals.json').read_text())
        expected = [(k, commons(name)) for k, files in manifest.items() for name in files]
        hashes = {}
        for name in ('frozen', 'discrete', 'live'):
            data = json.loads((base/'evidence'/(name+'.json')).read_text())
            self.assertEqual([(x['group'], x['source']) for x in data], expected)
            for row in data:
                self.assertEqual(hashes.setdefault(row['source'], row['sha256']), row['sha256'])
                self.assertEqual(len(row['passed']), 1 if name=='live' else 3)
                self.assertEqual(row['coarse'], name=='discrete')
                self.assertEqual(row['seed'], 84)
                for error, passed in zip(row['relative_error'], row['passed'], strict=True):
                    if passed:
                        self.assertLess(error, .03)
