import unittest

import numpy as np

from copiadora.ink import is_solid_print

BOX = [20, 20, 40, 35]


def _page(ring_value):
    page = np.full((60, 60), 250, np.uint8)
    page[20:35, 20:40] = ring_value
    page[23:32, 24:36] = 250  # hollow centre
    page[27:29, :] = 0  # staff line
    return page


class SolidPrintTest(unittest.TestCase):
    def test_black_hollow_note_is_print(self):
        self.assertTrue(is_solid_print(_page(0), BOX))

    def test_grey_mark_on_a_staff_line_is_not(self):
        self.assertFalse(is_solid_print(_page(150), BOX))


if __name__ == "__main__":
    unittest.main()
