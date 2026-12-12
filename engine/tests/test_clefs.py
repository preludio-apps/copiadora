from __future__ import annotations

import unittest

from copiadora.symbols import pitch_from_position


class ClefPitchTests(unittest.TestCase):
    def test_middle_line_pitches(self):
        self.assertEqual(pitch_from_position(0, "G"), "B4")
        self.assertEqual(pitch_from_position(0, "C"), "C4")
        self.assertEqual(pitch_from_position(0, "F"), "D3")

    def test_bottom_line_pitches(self):
        self.assertEqual(pitch_from_position(-4, "G"), "E4")
        self.assertEqual(pitch_from_position(-4, "F"), "G2")


if __name__ == "__main__":
    unittest.main()
