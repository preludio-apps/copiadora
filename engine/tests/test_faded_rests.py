import unittest

import numpy as np

from copiadora.layout import Staff
from copiadora.rest_digits import find_rest_bars, read_rest_number
from tests.test_rest_digit_sizes import _page


class FadedRestTest(unittest.TestCase):
    def test_pale_print_is_read(self):
        page, box = _page("20", 30)
        pale = np.where(page < 128, 180, 250).astype(np.uint8)
        self.assertEqual(read_rest_number(pale, box, 30)[0], 20)

    def test_digits_joined_by_blur_are_split(self):
        page, box = _page("29", 30)
        rows, columns = np.nonzero(page < 128)
        gap = [c for c in range(columns.min(), columns.max()) if not (page[:, c] < 128).any()]
        page[(rows.min() + rows.max()) // 2, gap[0] : gap[-1] + 1] = 0
        self.assertEqual(read_rest_number(page, box, 30)[0], 29)

    def test_bar_without_a_detector_box_is_found_only_with_a_number(self):
        sp = 30
        page, _ = _page("29", sp)
        staff = Staff(index=0, lines=[sp * (8.0 + i) for i in range(5)])
        page[int(sp * 9.7) : int(sp * 10.3), sp * 6 : sp * 18] = 0
        self.assertEqual(len(find_rest_bars(page, staff, [])), 1)
        page[: sp * 7] = 255
        self.assertEqual(find_rest_bars(page, staff, []), [])


if __name__ == "__main__":
    unittest.main()
