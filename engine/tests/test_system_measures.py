import unittest

from copiadora.document import _system_measures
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


if __name__ == "__main__":
    unittest.main()
