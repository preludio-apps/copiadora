from __future__ import annotations

import unittest

import numpy as np

from copiadora.beams import beam_levels
from copiadora.layout import Staff
from copiadora.symbols import Note


class BeamLevelTests(unittest.TestCase):
    def _notes(self):
        return [
            Note(x=40, y=50, pitch="A4", quarters=1, note_type="quarter", filled=True, has_stem=True, confidence=1),
            Note(x=90, y=50, pitch="A4", quarters=1, note_type="quarter", filled=True, has_stem=True, confidence=1),
        ]

    def test_single_beam_is_eighth_level(self):
        gray = np.full((120, 160), 255, dtype=np.uint8)
        gray[18:21, 44:86] = 0
        staff = Staff(0, [30.0, 40.0, 50.0, 60.0, 70.0])
        levels = beam_levels(gray, self._notes(), staff)
        self.assertEqual(levels, {0: 1, 1: 1})

    def test_two_beams_are_sixteenth_level(self):
        gray = np.full((120, 160), 255, dtype=np.uint8)
        gray[14:17, 44:86] = 0
        gray[18:21, 44:86] = 0
        staff = Staff(0, [30.0, 40.0, 50.0, 60.0, 70.0])
        levels = beam_levels(gray, self._notes(), staff)
        self.assertEqual(levels, {0: 2, 1: 2})

    def test_no_beam_means_no_level(self):
        gray = np.full((120, 160), 255, dtype=np.uint8)
        staff = Staff(0, [30.0, 40.0, 50.0, 60.0, 70.0])
        self.assertEqual(beam_levels(gray, self._notes(), staff), {})


if __name__ == "__main__":
    unittest.main()
