import unittest
from pathlib import Path

from copiadora.document import recognise_document

ROOT = Path(__file__).resolve().parents[2]
CONTROL = ROOT / "tests" / "source-pdfs" / "_render" / "control_hi.png"


class WholeDocumentTests(unittest.TestCase):
    @unittest.skipUnless(CONTROL.exists(), "control render missing")
    def test_engraved_control_converts(self):
        score, report = recognise_document(str(CONTROL), beats=4, fifths=1)
        self.assertEqual(report["parts"], 1)
        self.assertGreaterEqual(report["notes"], 14)
        self.assertEqual(len(score.parts[0].measures), 4)

    def test_digital_pdf_auto_meter_and_key(self):
        pdf = ROOT / "tests" / "source-pdfs" / "gen_digital.pdf"
        score, report = recognise_document(str(pdf), beats="auto", fifths="auto")
        self.assertEqual((score.time_beats, score.time_beat_type), (4.0, 4))
        self.assertEqual(score.key_fifths, 0)
        self.assertEqual(report["time_beats"], 4.0)
        self.assertEqual(report["time_beat_type"], 4)


if __name__ == "__main__":
    unittest.main()
