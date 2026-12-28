import unittest

from copiadora.interpret import measures_from
from copiadora.model import Note


def zero_rest():
    return Note("REST", 0.0, "quarter")


class RestMergeTests(unittest.TestCase):
    def test_zero_length_rest_markers_merge_into_one_rest(self):
        notes = [zero_rest(), zero_rest()]
        measures = measures_from(notes, [100.0], 4.0)
        self.assertEqual(len(measures), 1)
        self.assertEqual([n.pitch for n in measures[0].notes], ["REST"])
        rest = measures[0].notes[0]
        self.assertEqual(rest.quarters, 4.0)
        self.assertEqual(rest.note_type, "whole")
        self.assertTrue(rest.inferred)

    def test_silent_kept_bar_gets_one_whole_rest(self):
        measures = measures_from([], [100.0], 4.0, occupied=[0])
        self.assertEqual(len(measures), 1)
        self.assertEqual([n.pitch for n in measures[0].notes], ["REST"])
        self.assertEqual(measures[0].notes[0].quarters, 4.0)
        self.assertEqual(measures[0].notes[0].note_type, "whole")

    def test_partial_bar_still_fills_with_quarters(self):
        notes = [Note("C4", 2.0, "half")]
        measures = measures_from(notes, [100.0], 4.0)
        rests = [n for n in measures[0].notes if n.pitch == "REST"]
        self.assertEqual([n.quarters for n in rests], [1.0, 1.0])


if __name__ == "__main__":
    unittest.main()
