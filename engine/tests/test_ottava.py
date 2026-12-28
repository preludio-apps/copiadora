import unittest

import numpy as np

from copiadora.ottava import find_ottava


def _page(hook):
    page = np.full((300, 600), 255, np.uint8)
    page[40:66, 80:90] = 0  # the "8"
    for x in range(100, 400, 12):
        page[50:52, x : x + 6] = 0
    if hook:
        page[50:66, 400:402] = 0
        page[50:52, 396:402] = 0
    return page


class OttavaTest(unittest.TestCase):
    def test_dashed_line_needs_a_hook(self):
        self.assertEqual(find_ottava(_page(True), 120, 15), [(80.0, 402.0)])
        self.assertEqual(find_ottava(_page(False), 120, 15), [])


if __name__ == "__main__":
    unittest.main()
