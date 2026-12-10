from __future__ import annotations

import unittest

from copiadora.model import Measure, Note, Part, Score
from copiadora.review import apply_decisions, note_id


def _score() -> Score:
    printed = Note("G4", 1, "quarter", pencil_confidence=0.1, source_x=100, source_y=200)
    pencil = Note("A4", 1, "quarter", pencil_confidence=0.9, source_x=300, source_y=400)
    part = Part("P1", [Measure(1, [printed, pencil])])
    score = Score(parts=[part], time_beats=4)
    score.parts[0].measures[0].complete = False
    return score


class InkApprovalTests(unittest.TestCase):
    def test_pending_pencil_note_is_withheld(self):
        score, report = apply_decisions(_score(), {})
        self.assertEqual([note.pitch for note in score.parts[0].measures[0].notes if note.pitch != "REST"], ["G4"])
        self.assertEqual(report["counts"], {"pending": 1})

    def test_include_keeps_it(self):
        score_word = _score()
        identifier = note_id(score_word.parts[0].measures[0].notes[1])
        score, report = apply_decisions(score_word, {identifier: "include"})
        self.assertEqual([note.pitch for note in score.parts[0].measures[0].notes if note.pitch != "REST"], ["G4", "A4"])
        self.assertEqual(report["counts"], {"include": 1})

    def test_ignore_and_annotate_withhold_it(self):
        for decision in ("ignore", "annotate"):
            score_word = _score()
            identifier = note_id(score_word.parts[0].measures[0].notes[1])
            score, report = apply_decisions(score_word, {identifier: decision})
            self.assertEqual([note.pitch for note in score.parts[0].measures[0].notes if note.pitch != "REST"], ["G4"])
            self.assertEqual(report["candidates"][0]["decision"], decision)

    def test_invalid_decision_is_rejected(self):
        score_word = _score()
        identifier = note_id(score_word.parts[0].measures[0].notes[1])
        with self.assertRaises(ValueError):
            apply_decisions(score_word, {identifier: "maybe"})


if __name__ == "__main__":
    unittest.main()
