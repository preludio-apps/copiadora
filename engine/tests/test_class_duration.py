import unittest

import numpy as np

from copiadora.detector import Detection
from copiadora.layout import Staff
from copiadora.model_bridge import to_detections


class ClassDurationTest(unittest.TestCase):
    def test_note_value_comes_from_the_detector_class(self):
        gray = np.full((200, 400), 255, np.uint8)
        attrs = {"staff_position": "4", "stem_dir": "up", "dots": "1"}
        staff = Staff(index=0, lines=[80.0, 90.0, 100.0, 110.0, 120.0])
        item = Detection("note_eighth", 0.9, [200, 95, 212, 105], attrs)
        note = to_detections([item], [staff], gray)[0].notes[0]
        self.assertEqual((note.quarters, note.note_type, note.dot), (0.75, "eighth", True))


if __name__ == "__main__":
    unittest.main()
