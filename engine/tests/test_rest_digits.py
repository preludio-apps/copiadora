import unittest

import numpy as np

from copiadora.rest_digits import _templates, read_rest_number


class RestDigitTest(unittest.TestCase):
    def test_reads_two_digit_number_above_the_box(self):
        digit = _templates()["2"][0]
        h, w = digit.shape
        spacing = 14.8
        box = [120.0, 170.0, 220.0, 220.0]
        by0 = int(box[3] - spacing * 7.5)
        page = np.full((400, 400), 255, np.uint8)
        for offset in (0, w + 4):
            patch = page[by0 + 40 : by0 + 40 + h, 150 + offset : 150 + offset + w]
            patch[digit > 0] = 0
        count, confidence = read_rest_number(page, box, spacing)
        self.assertEqual(count, 22)
        self.assertGreaterEqual(confidence, 0.85)

    def test_five_template_is_present(self):
        self.assertIn("5", _templates())

    def test_unreadable_number_is_not_guessed(self):
        page = np.full((400, 400), 255, np.uint8)
        count, _ = read_rest_number(page, [120, 170, 220, 220], 14.8)
        self.assertIsNone(count)
