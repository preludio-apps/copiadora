import unittest

from copiadora.document import _apply_accidentals
from copiadora.symbols import Note


def _note(x, pitch, position, accidental=None):
    note = Note(x, 0, pitch, 1.0, "quarter", True, True, 1.0)
    note.staff_position, note.accidental = position, accidental
    return note


class AccidentalTest(unittest.TestCase):
    def test_carries_within_the_bar_only(self):
        notes = [
            _note(10, "D3", 4, "#"),
            _note(20, "D3", 4),
            _note(30, "D4", 11),
            _note(40, "D#3", 4, ""),
            _note(60, "D3", 4),
        ]
        _apply_accidentals(notes, [50])
        self.assertEqual([n.pitch for n in notes], ["D#3", "D#3", "D4", "D3", "D3"])


if __name__ == "__main__":
    unittest.main()
