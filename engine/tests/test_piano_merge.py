import unittest
from collections import Counter

from copiadora.document import _merge_grand_staff
from copiadora.model import Part


class SoloPianoTest(unittest.TestCase):
    def test_treble_and_bass_become_one_grand_staff(self):
        clefs = {0: Counter(G=4), 1: Counter(F=4)}
        parts = _merge_grand_staff([Part("A"), Part("B")], clefs)
        self.assertEqual([(p.name, p.staves) for p in parts], [("Piano", 2)])

    def test_two_treble_parts_stay_separate(self):
        clefs = {0: Counter(G=4), 1: Counter(G=4)}
        self.assertEqual(len(_merge_grand_staff([Part("A"), Part("B")], clefs)), 2)


if __name__ == "__main__":
    unittest.main()


class BracedGrandStaffTest(unittest.TestCase):
    def setUp(self):
        from copiadora.layout import Staff
        self.staves = [Staff(0, [100.0, 110.0, 120.0, 130.0, 140.0]),
                       Staff(1, [240.0, 250.0, 260.0, 270.0, 280.0])]

    def test_duet_without_brace_stays_two_parts(self):
        from copiadora.document import _braced_slots
        self.assertEqual(_braced_slots([], [0, 1], self.staves, 600), set())
        parts = _merge_grand_staff([Part("A"), Part("B")],
                                   {0: Counter(G=4), 1: Counter(G=4)})
        self.assertEqual(len(parts), 2)

    def test_brace_marks_lower_slot_of_a_grand_staff(self):
        from copiadora.document import _braced_slots
        from copiadora.detector import Detection
        brace = Detection("grpSym_brace", 0.9, [20, 90, 40, 290], {})
        self.assertEqual(_braced_slots([brace], [0, 1], self.staves, 600), {1})
        parts = _merge_grand_staff([Part("A"), Part("B")],
                                   {0: Counter(G=4), 1: Counter(F=1)})
        self.assertEqual([(p.name, p.staves) for p in parts], [("Piano", 2)])


if __name__ == "__main__":
    unittest.main()
