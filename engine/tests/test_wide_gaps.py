import unittest

from copiadora.document import _split_wide_gaps
from copiadora.symbols import Detection
from copiadora.detector import Detection as DetectedItem


def _detections(bars):
    return [Detection(notes=[], barlines=bars)]


class WideGapTest(unittest.TestCase):
    def test_isolated_double_gap_is_split(self):
        converted = _detections([100.0, 200.0, 300.0, 400.0, 500.0, 780.0, 900.0])
        _split_wide_gaps(converted, [0], [])
        self.assertIn(640.0, converted[0].barlines)

    def test_alternating_measures_are_not_split(self):
        bars = [100.0, 351.0, 495.0, 745.0, 889.0, 1139.0]
        converted = _detections(bars)
        _split_wide_gaps(converted, [0], [])
        self.assertEqual(converted[0].barlines, bars)

    def test_multi_rest_span_is_not_split(self):
        bars = [100.0, 200.0, 300.0, 400.0, 500.0, 780.0, 900.0]
        converted = _detections(bars)
        _split_wide_gaps(converted, [0], [DetectedItem("multiRest", 0.9, [600, 600, 760, 660], {})])
        self.assertNotIn(640.0, converted[0].barlines)


if __name__ == "__main__":
    unittest.main()
