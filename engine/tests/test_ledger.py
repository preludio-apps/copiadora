import unittest

import numpy as np

from copiadora.detector import Detection
from copiadora.layout import Staff
from copiadora.model_bridge import to_detections


class LedgerWindowTest(unittest.TestCase):
    def test_note_three_spaces_below_the_staff_is_kept(self):
        gray = np.full((300, 400), 255, np.uint8)
        staff = Staff(index=0, lines=[80.0, 90.0, 100.0, 110.0, 120.0])
        attrs = {"staff_position": "-6", "stem_dir": "up"}
        item = Detection("note_quarter", 0.9, [200, 147, 212, 157], attrs)
        self.assertEqual(len(to_detections([item], [staff], gray)[0].notes), 1)


if __name__ == "__main__":
    unittest.main()
