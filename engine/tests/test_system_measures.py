import unittest

import numpy as np

from copiadora.document import _consensus_barlines, _system_measures
from copiadora.layout import Staff
from copiadora.symbols import Detection, Note


def _note(x):
    return Note(x=x, y=0, pitch="C4", quarters=3.0, note_type="half", filled=False, has_stem=True, confidence=1.0)


class SystemMeasuresTest(unittest.TestCase):
    def test_silent_bar_does_not_shift_a_staff(self):
        bars = [100.0, 200.0, 300.0]
        upper = Detection(notes=[_note(50), _note(150), _note(250)], barlines=bars)
        lower = Detection(notes=[_note(50), _note(250)], barlines=bars)
        parts = dict(_system_measures([upper, lower], [], [0, 1], 3.0, 1))
        self.assertEqual([len(parts[0]), len(parts[1])], [3, 3])
        self.assertTrue(all(n.pitch == "REST" for n in parts[1][1].notes))


class MarginBarsTest(unittest.TestCase):
    def setUp(self):
        self.staves = [Staff(0, [100.0, 110.0, 120.0, 130.0, 140.0]),
                       Staff(1, [240.0, 250.0, 260.0, 270.0, 280.0])]

    def test_clef_key_margin_barline_and_notes_are_ignored(self):
        gray = np.full((400, 1000), 255, np.uint8)
        upper = Detection(notes=[_note(50), _note(400), _note(700)], barlines=[100.0, 400.0, 700.0])
        lower = Detection(notes=[_note(50), _note(400), _note(700)], barlines=[100.0, 400.0, 700.0])
        conv = [upper, lower]
        self.assertEqual(_consensus_barlines(conv, [0, 1], self.staves, gray), [400.0, 700.0])
        self.assertEqual([n.x for n in upper.notes], [400.0, 700.0])

    def test_note_just_past_final_barline_joins_last_bar(self):
        bars = [100.0, 200.0, 300.0]
        upper = Detection(notes=[_note(150), _note(250), _note(305)], barlines=bars)
        lower = Detection(notes=[_note(150), _note(250)], barlines=bars)
        parts = dict(_system_measures([upper, lower], self.staves, [0, 1], 3.0, 1))
        self.assertEqual(len(parts[0]), 2)  # no extra bar after the final barline
        self.assertEqual([round(n.source_x) for m in parts[0] for n in m.notes], [150, 250, 300])


if __name__ == "__main__":
    unittest.main()
