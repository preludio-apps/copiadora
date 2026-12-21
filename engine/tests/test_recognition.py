from __future__ import annotations

import unittest
from pathlib import Path

from copiadora.benchmark import score_files
from copiadora.export import write_musicxml
from copiadora.interpret import build_score, measures_from
from copiadora.layout import Staff
from copiadora.model import Note
from copiadora.symbols import detect_page, pitch_from_y

PDF = Path(__file__).resolve().parents[2] / "tests" / "source-pdfs" / "Recorder Grade 4.pdf"
REFERENCE = Path(__file__).resolve().parents[2] / "tests" / "scores" / "au_clair_de_la_lune.musicxml"
OUTPUT = Path(__file__).resolve().parent / "_recognised.musicxml"


class PitchTests(unittest.TestCase):
    def test_treble_mapping(self):
        staff = Staff(0, [1438.5, 1457.5, 1476.5, 1495.5, 1515.0])
        self.assertEqual(pitch_from_y(1515.0, staff), "E4")
        self.assertEqual(pitch_from_y(1495.5, staff), "G4")
        self.assertEqual(pitch_from_y(1485.0, staff), "A4")
        self.assertEqual(pitch_from_y(1476.5, staff), "B4")
        self.assertEqual(pitch_from_y(1466.0, staff), "C5")


class MeasureTests(unittest.TestCase):
    def test_barlines_define_measures(self):
        notes = [
            Note("G4", 1, "quarter", source_x=100),
            Note("G4", 1, "quarter", source_x=140),
            Note("A4", 1, "quarter", source_x=180),
            Note("A4", 1, "quarter", source_x=220),
            Note("B4", 2, "half", source_x=300),
            Note("C5", 2, "half", source_x=400),
        ]
        measures = measures_from(notes, [250])
        self.assertEqual([len(m.notes) for m in measures], [4, 2])
        self.assertTrue(all(m.complete for m in measures))

    def test_incomplete_measure_is_flagged(self):
        notes = [Note("G4", 1, "quarter", source_x=100)]
        measures = measures_from(notes, [])
        self.assertFalse(measures[0].complete)

    def test_zero_length_rest_is_dropped_not_emitted(self):
        notes = [
            Note("REST", 0.0, "quarter", source_x=5),
            Note("A4", 1.0, "quarter", source_x=10),
            Note("B4", 1.0, "quarter", source_x=20),
            Note("C5", 1.0, "quarter", source_x=30),
        ]
        measures = measures_from(notes, [50.0], beats=4.0)
        self.assertEqual([n.quarters for n in measures[0].notes], [1.0, 1.0, 1.0, 1.0])
        self.assertTrue(all(not (n.pitch == "REST" and n.quarters == 0.0) for n in measures[0].notes))

    def test_inferred_rest_bar_before_notes_is_merged(self):
        notes = [
            Note("REST", 0.0, "quarter"),
            Note("A4", 1.0, "quarter", source_x=60),
            Note("B4", 1.0, "quarter", source_x=80),
            Note("C5", 1.0, "quarter", source_x=100),
            Note("D5", 1.0, "quarter", source_x=120),
        ]
        measures = measures_from(notes, [-50.0, 50.0], beats=4.0)
        self.assertEqual(len(measures), 1)
        first = measures[0].notes
        self.assertEqual(first[0].pitch, "REST")
        self.assertTrue(first[0].inferred)
        self.assertIsNone(first[0].source_x)
        self.assertEqual([n.pitch for n in first[1:]], ["A4", "B4", "C5", "D5"])

    def test_detected_rest_bar_before_notes_is_kept(self):
        notes = [
            Note("REST", 0.0, "quarter", source_x=10),
            Note("A4", 1.0, "quarter", source_x=60),
            Note("B4", 1.0, "quarter", source_x=80),
            Note("C5", 1.0, "quarter", source_x=100),
            Note("D5", 1.0, "quarter", source_x=120),
        ]
        measures = measures_from(notes, [-50.0, 50.0], beats=4.0)
        self.assertEqual(len(measures), 2)
        self.assertTrue(all(n.pitch == "REST" for n in measures[0].notes))
        self.assertEqual([n.pitch for n in measures[1].notes], ["A4", "B4", "C5", "D5"])


@unittest.skipUnless(PDF.exists() and REFERENCE.exists(), "benchmark PDFs not present")
class EndToEndTests(unittest.TestCase):
    def test_recorder_passage_matches_reference(self):
        staves, detections = detect_page(str(PDF), page=5)
        score = build_score(detections, [4, 5, 6, 7], ["Recorder 1", "Recorder 2"])
        write_musicxml(score, str(OUTPUT))
        report = score_files(str(REFERENCE), str(OUTPUT)).to_dict()["summary"]
        self.assertEqual(report["pitch_accuracy"], 1.0)
        self.assertEqual(report["duration_accuracy"], 1.0)
        self.assertEqual(report["note_accuracy"], 1.0)
        self.assertEqual(report["measure_length_accuracy"], 1.0)
        self.assertEqual(report["missing"], 0)
        self.assertEqual(report["extra"], 0)


if __name__ == "__main__":
    unittest.main()
