from __future__ import annotations

import unittest

from copiadora.benchmark import compare
from copiadora.musicxml import Event, Measure, Part, Score


def _event(measure, pitch, quarters=1.0, voice="1", staff=1, cue=False, part="P1"):
    return Event(
        part=part,
        measure=measure,
        voice=voice,
        staff=staff,
        pitch=pitch,
        quarters=quarters,
        note_type=None,
        dots=0,
        cue=cue,
        grace=False,
        chord=False,
    )


def _score(events, beats=4.0, part="P1"):
    part_obj = Part(id=part, name=part)
    part_obj.events = events
    numbers = sorted({e.measure for e in events}) or [1]
    part_obj.measures = [
        Measure(number=n, beats=beats, expected_beats=4.0) for n in numbers
    ]
    return Score(parts=[part_obj])


class CompareTests(unittest.TestCase):
    def test_identical_scores_score_perfectly(self):
        score = _score([_event(1, "G4"), _event(1, "A4"), _event(2, "B4", 2.0)])
        report = compare(score, score).to_dict()["summary"]
        self.assertEqual(report["pitch_accuracy"], 1.0)
        self.assertEqual(report["duration_accuracy"], 1.0)
        self.assertEqual(report["note_accuracy"], 1.0)
        self.assertEqual(report["missing"], 0)
        self.assertEqual(report["extra"], 0)

    def test_wrong_pitch_is_counted_but_duration_passes(self):
        ref = _score([_event(1, "G4"), _event(1, "A4")])
        result = _score([_event(1, "G4"), _event(1, "B4")])
        report = compare(ref, result).to_dict()["summary"]
        self.assertEqual(report["pitch_accuracy"], 0.5)
        self.assertEqual(report["duration_accuracy"], 1.0)
        self.assertEqual(report["note_accuracy"], 0.5)

    def test_missing_note_is_reported_not_hidden(self):
        ref = _score([_event(1, "G4"), _event(1, "A4"), _event(1, "B4")])
        result = _score([_event(1, "G4"), _event(1, "B4")])
        report = compare(ref, result).to_dict()["summary"]
        self.assertEqual(report["missing"], 1)
        self.assertEqual(report["slots"], 3)
        self.assertLess(report["pitch_accuracy"], 1.0)

    def test_zero_based_reference_measure_numbering_is_normalised(self):
        ref = _score([_event(0, "G4"), _event(1, "A4")])
        result = _score([_event(1, "G4"), _event(2, "A4")])
        report = compare(ref, result).to_dict()["summary"]
        self.assertEqual(report["pitch_accuracy"], 1.0)
        self.assertEqual(report["duration_accuracy"], 1.0)
        self.assertEqual(report["measure_length_accuracy"], 1.0)

    def test_multi_staff_measure_length_uses_longest_staff(self):
        from copiadora.export import to_musicxml
        from copiadora.model import Measure as ModelMeasure, Note, Part as ModelPart, Score as ModelScore

        part = ModelPart(name="Piano", staves=2, clefs={1: ("G", 2), 2: ("F", 4)})
        m = ModelMeasure(number=1)
        m.notes = [
            Note("G4", 2.0, "half", staff=1),
            Note("D4", 0.5, "eighth", staff=1),
            Note("D4", 0.5, "eighth", staff=1),
            Note("G2", 0.5, "eighth", staff=2),
            Note("D3", 0.5, "eighth", staff=2),
            Note("B3", 1.0, "quarter", staff=2),
            Note("G3", 1.0, "quarter", staff=2),
        ]
        part.measures.append(m)
        score = ModelScore(parts=[part], time_beats=3.0)
        xml = to_musicxml(score)
        self.assertIn("<staves>2</staves>", xml)
        self.assertIn('<clef number="2">', xml)
        parsed = parse_xml_str(xml)
        self.assertEqual(parsed.parts[0].measures[0].beats, 3.0)
        self.assertEqual({e.staff for e in parsed.parts[0].events}, {1, 2})


def parse_xml_str(xml: str):
    import tempfile
    from pathlib import Path
    from copiadora.musicxml import parse

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "score.musicxml"
        path.write_text(xml, encoding="utf-8")
        return parse(str(path))

    def test_duration_error_is_counted(self):
        ref = _score([_event(1, "G4", 1.0)])
        result = _score([_event(1, "G4", 2.0)])
        report = compare(ref, result).to_dict()["summary"]
        self.assertEqual(report["pitch_accuracy"], 1.0)
        self.assertEqual(report["duration_accuracy"], 0.0)

    def test_wrong_measure_length_fails_the_measure_check(self):
        ref = _score([_event(1, "G4")], beats=4.0)
        result = _score([_event(1, "G4", 2.0)], beats=2.0)
        report = compare(ref, result).to_dict()["summary"]
        self.assertEqual(report["measures_matched"], 1)
        self.assertEqual(report["measure_length_accuracy"], 0.0)


if __name__ == "__main__":
    unittest.main()


class MeterTests(unittest.TestCase):
    def test_composite_meter(self):
        from copiadora.musicxml import _beats_from_time

        import xml.etree.ElementTree as ET

        attrs = ET.fromstring('<attributes><time><beats>3+2</beats><beat-type>8</beat-type></time></attributes>')
        self.assertAlmostEqual(_beats_from_time(attrs), 2.5)
