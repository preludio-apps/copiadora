from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from copiadora.detector import Detector, MODEL_DIR

PDF = Path(__file__).resolve().parents[2] / "tests" / "source-pdfs" / "Recorder Grade 4.pdf"
MODELS_READY = (MODEL_DIR / "copista-2m-trunk.onnx").exists() and (MODEL_DIR / "copista-meta.json").exists()


class PrepareTests(unittest.TestCase):
    @unittest.skipUnless(MODELS_READY, "Copista ONNX models not downloaded")
    def test_page_is_padded_to_multiple_of_32(self):
        gray = np.full((100, 130), 255, dtype=np.uint8)
        data, dims, scale = Detector().prepare(gray, 640)
        self.assertEqual(dims[2] % 32, 0)
        self.assertEqual(dims[3] % 32, 0)
        self.assertEqual(dims, [1, 1, dims[2], dims[3]])
        self.assertEqual(data.shape, (dims[2], dims[3]))


@unittest.skipUnless(MODELS_READY and PDF.exists(), "models or PDF not present")
class DetectionTests(unittest.TestCase):
    def test_clean_page_produces_note_detections(self):
        from copiadora.importing import render_page

        gray = np.asarray(render_page(str(PDF), page=5, scale=3).convert("L"))
        detections = Detector().detect_page(gray, staff_space=19.0)
        notes = [item for item in detections if item.cls.startswith("note_")]
        self.assertGreater(len(notes), 20)
        self.assertTrue(all(0 <= item.conf <= 1 for item in detections))
        self.assertTrue(all(len(item.xyxy) == 4 for item in detections))


if __name__ == "__main__":
    unittest.main()
