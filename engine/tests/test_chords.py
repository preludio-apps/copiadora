import unittest
import xml.etree.ElementTree as ET

from copiadora.export import to_musicxml
from copiadora.interpret import measures_from
from copiadora.model import Note, Part, Score


class ChordTest(unittest.TestCase):
    def test_chord_takes_one_note_of_time(self):
        notes = [Note(p, 3.0, "half", dot=True, source_x=10.0) for p in ("B4", "D5", "G5")]
        for note in notes[1:]:
            note.chord = True
        measure = measures_from(notes, [100.0], 3.0, enforce_meter=True)[0]
        self.assertTrue(measure.complete)
        self.assertEqual([n.quarters for n in measure.notes], [3.0, 3.0, 3.0])
        xml = to_musicxml(Score(parts=[Part("P", [measure])], time_beats=3))
        root = ET.fromstring(xml.split("\n", 1)[1])
        self.assertEqual(len(root.findall(".//note/chord")), 2)

    def test_pencilled_chord_member_keeps_its_own_ink_confidence(self):
        from copiadora.model_bridge import _mark_chords
        from copiadora.symbols import Note as DetectedNote

        printed = DetectedNote(100, 620, "E4", 1.0, "quarter", True, True, 1.0, 0.05)
        printed.staff_position, printed.source_box = -4, [94, 614, 106, 626]
        pencilled = DetectedNote(100, 590, "B4", 1.0, "quarter", True, True, 1.0, 0.9)
        pencilled.staff_position, pencilled.source_box = 0, [94, 584, 106, 596]
        ordered = _mark_chords([printed, pencilled], 11.2)
        self.assertEqual(len(ordered), 2)
        self.assertTrue(any(n.chord for n in ordered))
        self.assertEqual([n.pencil_confidence for n in ordered], [0.05, 0.9])

    def test_faint_print_joins_a_clear_hollow_head_but_pencil_does_not(self):
        from copiadora.model_bridge import _mark_chords
        from copiadora.symbols import Note as DetectedNote

        notes = []
        for y, position, ink in ((620, -4, 0.36), (597, 0, 0.5), (586, 2, 0.9)):
            note = DetectedNote(100, y, "B4", 3.0, "half", False, True, 1.0, ink)
            note.staff_position = position
            notes.append(note)
        ordered = _mark_chords(notes, 11.2)
        self.assertEqual([n.pencil_confidence for n in ordered], [0.36, 0.36, 0.9])


if __name__ == "__main__":
    unittest.main()
