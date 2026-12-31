import unittest

import cv2
import numpy as np

from copiadora.rest_digits import _templates, read_rest_number


def _page(number: str, spacing: int):
    """Digits two staff spaces tall above a rest box, built from the templates."""
    page = np.full((spacing * 14, spacing * 24), 255, np.uint8)
    x = spacing * 9
    for digit in number:
        mask = _templates()[digit][-1]
        width = int(round(mask.shape[1] * 2 * spacing / mask.shape[0]))
        glyph = cv2.resize(mask * 255, (width, 2 * spacing), interpolation=cv2.INTER_AREA)
        page[spacing * 5 : spacing * 7, x : x + width][glyph > 127] = 0
        x += width + max(2, spacing // 6)
    return page, [spacing * 8.0, spacing * 9.0, spacing * 16.0, spacing * 11.0]


class RestDigitSizeTest(unittest.TestCase):
    def test_every_digit_reads_at_scan_and_photo_sizes(self):
        for spacing in (12, 20, 40):
            for number in (8, 9, 10, 16, 20, 36, 47, 52, 100):
                page, box = _page(str(number), spacing)
                self.assertEqual(read_rest_number(page, box, spacing)[0], number, (number, spacing))


if __name__ == "__main__":
    unittest.main()
