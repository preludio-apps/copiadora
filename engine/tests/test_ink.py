from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

from copiadora.ink import pencil_confidence

LABELS = list(
    (Path(__file__).resolve().parents[2] / "tests" / "labels").glob("blue_danube_p*_ink.json")
)


class InkTests(unittest.TestCase):
    def test_dark_print_scores_low(self):
        gray = np.full((30, 30), 255, dtype=np.uint8)
        gray[10:20, 10:20] = 20
        self.assertLess(pencil_confidence(gray, [10, 10, 20, 20]), 0.1)

    def test_mid_grey_pencil_scores_high(self):
        gray = np.full((30, 30), 255, dtype=np.uint8)
        gray[0:8, 0:8] = 20  # dark print defines the page's ink contrast
        gray[10:20, 10:20] = 175
        self.assertGreater(pencil_confidence(gray, [10, 10, 20, 20]), 0.9)

    def test_faded_print_on_a_low_contrast_page_scores_low(self):
        gray = np.full((40, 40), 255, dtype=np.uint8)
        gray[0:12, 0:12] = 80  # faded printed ink
        gray[20:30, 20:30] = 195  # lighter pencil mark
        self.assertLess(pencil_confidence(gray, [0, 0, 12, 12]), 0.2)
        self.assertGreater(pencil_confidence(gray, [20, 20, 30, 30]), 0.8)

    def test_mixture_is_proportional(self):
        gray = np.full((32, 20), 255, dtype=np.uint8)
        gray[6:16] = 20  # printed half
        gray[16:26] = 175  # pencilled half
        score = pencil_confidence(gray, [0, 6, 20, 26])
        self.assertAlmostEqual(score, 0.5, places=2)

    def test_empty_box_scores_zero(self):
        gray = np.full((20, 20), 255, dtype=np.uint8)
        self.assertEqual(pencil_confidence(gray, [0, 0, 0, 0]), 0.0)

    @unittest.skipUnless(LABELS, "pencil labels not present")
    def test_calibration_set_separates_printed_from_pencil(self):
        from copiadora.importing import render_page

        for label_file in LABELS:
            data = json.loads(label_file.read_text())
            records = data["records"]
            threshold = data["threshold"]
            by_page: dict = {}
            for record in records:
                by_page.setdefault(record.get("page", 1), []).append(record)
            for page, page_records in by_page.items():
                gray = np.asarray(
                    render_page(
                        str(Path(__file__).resolve().parents[2] / "tests" / "source-pdfs" / "Blue Danube Trumpet 2.pdf"),
                        page=page - 1,
                        scale=3,
                    ).convert("L")
                )
                predicted = [
                    (record["label"] == "pencil")
                    == (pencil_confidence(gray, record["box"]) >= threshold)
                    for record in page_records
                ]
                self.assertTrue(
                    all(predicted),
                    "ink threshold fails in %s on page %d" % (label_file.name, page),
                )


if __name__ == "__main__":
    unittest.main()
