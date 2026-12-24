import hashlib
import json
from pathlib import Path
import unittest

import numpy as np

from ears import read_wav
from pilot import FRAMES, steer

BASE = Path(__file__).parent


class RelayTest(unittest.TestCase):
    def test_bearing(self):
        block = read_wav(BASE/'evidence/external/reference.wav')[:FRAMES]
        # Use the existing 440 Hz fixture as interference in an asymmetric mix.
        target = np.zeros_like(block)
        # A sparse impulse contains all frequencies, including the 1 kHz band.
        target[FRAMES//2] = .2
        pairs = np.column_stack([block, target])
        self.assertEqual(steer(pairs, 'energy'), -1)
        self.assertEqual(steer(pairs), 1)
        self.assertEqual(steer(pairs[:, ::-1]), -1)
        self.assertEqual(steer(pairs, 'mono'), 0)
        self.assertEqual(steer(np.zeros_like(pairs)), 0)

    def test_provenance(self):
        sources = (BASE/'relay/SOURCES.md').read_text()
        for name in ['440_Hz.ogg', '1000Hz.ogg']:
            digest = hashlib.sha256((BASE/'relay'/name).read_bytes()).hexdigest()
            self.assertIn(digest, sources)

    def test_course_audit(self):
        report = json.loads((BASE/'evidence/relay.json').read_text())
        reference = report['first_course']['beacon']
        for mode, rows in report['first_course'].items():
            self.assertEqual(len(rows), 48)
            self.assertEqual(len(report['scores'][mode]), len(report['seeds']))
            x = hits = 0
            for i, step in enumerate(rows):
                for key in ('target', 'current', 'vent'):
                    self.assertEqual(step[key], reference[i][key])
                for d in (step['delta'], step['current']):
                    self.assertIn(d, (-1, 0, 1))
                    x = max(-4, min(4, x+d))
                self.assertEqual(step['x'], x)
                hit = x == step['target'] if i%4 == 3 else None
                self.assertEqual(step['verdict'], hit)
                hits += hit is True
            self.assertEqual(hits, report['scores'][mode][0])
