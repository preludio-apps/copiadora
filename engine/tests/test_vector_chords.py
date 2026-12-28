import unittest

from copiadora import vector_pdf


class VectorChordTest(unittest.TestCase):
    def test_stacked_heads_share_one_duration(self):
        staff = vector_pdf.Staff([0.0, 5.0, 10.0, 15.0, 20.0], 0.0, 100.0)
        heads = [
            {"code": 0xE0A4, "x": 50.0, "y": 17.5, "staff": staff, "flags": 0, "dots": 0, "beams": 0},
            {"code": 0xE0A4, "x": 50.0, "y": 12.5, "staff": staff, "flags": 0, "dots": 0, "beams": 0},
        ]
        notes = vector_pdf._chord_heads(heads, staff, 0, {})
        self.assertEqual(len(notes), 2)
        self.assertFalse(notes[0].chord)
        self.assertTrue(notes[1].chord)
        self.assertEqual(notes[0].quarters, notes[1].quarters)
        self.assertEqual(notes[0].note_type, notes[1].note_type)

    def test_chord_members_share_stem_flags_and_dots(self):
        staff = vector_pdf.Staff([0.0, 5.0, 10.0, 15.0, 20.0], 0.0, 100.0)
        heads = [
            {"code": 0xE0A4, "x": 50.0, "y": 17.5, "staff": staff,
             "flags": 0, "dots": 0, "beams": 0},
            {"code": 0xE0A4, "x": 50.0, "y": 12.5, "staff": staff,
             "flags": 1, "dots": 1, "beams": 0},
        ]
        notes = vector_pdf._chord_heads(heads, staff, 0, {})
        self.assertEqual([n.quarters for n in notes], [0.75, 0.75])
        self.assertEqual([n.note_type for n in notes], ["eighth", "eighth"])
        self.assertTrue(all(n.dot for n in notes))


if __name__ == "__main__":
    unittest.main()
