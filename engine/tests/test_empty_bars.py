import unittest

from copiadora.document import _system_measures
from copiadora.layout import Staff
from copiadora.symbols import Detection, Note


def _note(x, pitch="C4"):
    return Note(x, 0, pitch, 4.0, "whole", False, False, 1.0)


class EmptyBarTest(unittest.TestCase):
    def test_unread_bar_is_kept_and_courtesy_signature_is_not_a_bar(self):
        staves = [Staff(index=0, lines=[100.0 + 10 * i for i in range(5)])]
        detection = Detection(
            notes=[_note(50), _note(250), _note(330, "REST")], barlines=[100.0, 200.0, 300.0]
        )
        parts = dict(_system_measures([detection], staves, [0], 4.0, 1))
        self.assertEqual(len(parts[0]), 3)

    def test_unread_first_bar_and_common_time_mark(self):
        staves = [Staff(index=0, lines=[100.0 + 10 * i for i in range(5)])]
        detection = Detection(notes=[_note(250), _note(415)], barlines=[200.0, 300.0, 400.0])
        parts = dict(_system_measures([detection], staves, [0], 4.0, 1))
        self.assertEqual(len(parts[0]), 3)


if __name__ == "__main__":
    unittest.main()
