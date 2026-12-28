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
