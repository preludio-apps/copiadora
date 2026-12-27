import unittest

import cv2
import numpy as np

from copiadora.preprocess import level_page


def _page(rise):
    page = np.full((600, 1600), 255, np.uint8)
    for top in (100, 350):
        for line in range(5):
            y = top + 15 * line
            cv2.line(page, (50, y + rise), (1550, y - rise), 0, 2)
    return page


class LevelPageTest(unittest.TestCase):
    def test_tilt_above_threshold_is_removed(self):
        level = level_page(_page(5))  # about 0.38 degrees
        rows = np.flatnonzero((level < 128).sum(axis=1) > 750)
        self.assertGreaterEqual(rows.size, 10)

    def test_tiny_tilt_is_left_alone(self):
        page = _page(1)  # under 0.1 degrees
        self.assertIs(level_page(page), page)


if __name__ == "__main__":
    unittest.main()
