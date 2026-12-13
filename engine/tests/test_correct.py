import json
import os
import tempfile
import unittest

from copiadora.correct import apply_corrections, flag_measures, list_measure_notes

XML = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1">
<part-list><score-part id="P1"><part-name>Violin</part-name></score-part></part-list>
<part id="P1">
<measure number="1">
<attributes><divisions>4</divisions><time><beats>3</beats><beat-type>4</beat-type></time></attributes>
<note><pitch><step>D</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><type>quarter</type></note>
<note><pitch><step>E</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><type>quarter</type></note>
<note><pitch><step>F</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><type>quarter</type></note>
</measure>
<measure number="2">
<note><pitch><step>G</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><type>quarter</type></note>
<note><pitch><step>A</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><type>quarter</type></note>
</measure>
</part>
</score-partwise>
"""


class CorrectTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.source = os.path.join(self.dir, "in.musicxml")
        with open(self.source, "w") as handle:
            handle.write(XML)

    def test_flags_measure_that_does_not_fill_time_signature(self):
        flags = flag_measures(self.source)
        self.assertEqual(len(flags), 1)
        self.assertEqual(flags[0]["measure"], 2)
        self.assertEqual(flags[0]["beats"], 2.0)
        self.assertEqual(flags[0]["expected"], 3.0)

    def test_pitch_and_duration_corrections(self):
        out = os.path.join(self.dir, "out.musicxml")
        result = apply_corrections(
            self.source,
            [
                {"part": 1, "measure": 1, "note": 1, "pitch": "Eb4"},
                {"part": 1, "measure": 2, "note": 1, "quarters": 2.0},
            ],
            out,
        )
        self.assertEqual(result["applied"], 2)
        self.assertEqual(result["errors"], [])
        from copiadora.musicxml import parse

        score = parse(out)
        tokens = [(e.measure, e.token) for e in score.parts[0].events]
        self.assertIn((1, "Eb4"), tokens)
        self.assertEqual([e.quarters for e in score.parts[0].events if e.measure == 2][1], 2.0)
        self.assertEqual(flag_measures(out), [])

    def test_lists_notes_in_correction_order(self):
        notes = list_measure_notes(self.source, 1, 2)
        self.assertEqual([n["note"] for n in notes], [0, 1])
        self.assertEqual(notes[0]["pitch"], "G4")
        self.assertEqual(notes[1]["type"], "quarter")

    def test_bad_addresses_are_reported_not_applied(self):
        out = os.path.join(self.dir, "out.musicxml")
        result = apply_corrections(
            self.source,
            [
                {"part": 9, "measure": 1, "note": 0, "pitch": "C4"},
                {"part": 1, "measure": 7, "note": 0, "pitch": "C4"},
                {"part": 1, "measure": 1, "note": 9, "pitch": "C4"},
                {"part": 1, "measure": 1, "note": 0, "pitch": "H4"},
            ],
            out,
        )
        self.assertEqual(result["applied"], 0)
        self.assertEqual(len(result["errors"]), 4)


if __name__ == "__main__":
    unittest.main()
