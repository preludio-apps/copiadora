from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from copiadora.model_bridge import _otsu, note_fill
from copiadora.symbols import pitch_from_position

MODELS = Path(__file__).resolve().parents[1] / "models"
PDF = Path(__file__).resolve().parents[2] / "tests" / "source-pdfs" / "Recorder Grade 4.pdf"
REFERENCE = Path(__file__).resolve().parents[2] / "tests" / "scores" / "au_clair_de_la_lune.musicxml"
READY = (MODELS / "copista-2m-trunk.onnx").exists() and PDF.exists() and REFERENCE.exists()


class MappingTests(unittest.TestCase):
    def test_staff_position_maps_to_treble_pitch(self):
        self.assertEqual(pitch_from_position(0), "B4")
        self.assertEqual(pitch_from_position(-1), "A4")
        self.assertEqual(pitch_from_position(-2), "G4")
        self.assertEqual(pitch_from_position(1), "C5")
        self.assertEqual(pitch_from_position(2), "D5")

    def test_otsu_separates_two_clusters(self):
        values = [0.1, 0.12, 0.11, 0.9, 0.88, 0.91]
        threshold = _otsu(values)
        self.assertTrue(all(value < threshold for value in values[:3]))
        self.assertTrue(all(value > threshold for value in values[3:]))


@unittest.skipUnless(READY, "models or benchmark files not present")
class ModelRecognitionTests(unittest.TestCase):
    def test_clean_passage_scores_above_95_percent(self):
        from copiadora.benchmark import score_files
        from copiadora.detector import Detector
        from copiadora.export import write_musicxml
        from copiadora.importing import render_page
        from copiadora.layout import detect_staves_robust
        from copiadora.model_bridge import recognise_model

        gray = np.asarray(render_page(str(PDF), page=5, scale=3).convert("L"))
        staves = detect_staves_robust(gray, scale=1)
        detections = Detector().detect_page(gray, staff_space=19.0)
        score = recognise_model(detections, staves, gray, [4, 5, 6, 7], ["Recorder 1", "Recorder 2"])
        out = Path(__file__).resolve().parent / "_model_recognised.musicxml"
        write_musicxml(score, str(out))
        summary = score_files(str(REFERENCE), str(out)).to_dict()["summary"]
        self.assertGreaterEqual(summary["pitch_accuracy"], 0.95)
        self.assertGreaterEqual(summary["note_accuracy"], 0.95)
        self.assertEqual(summary["extra"], 0)


if __name__ == "__main__":
    unittest.main()
