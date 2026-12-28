import unittest

import numpy as np

from copiadora.document import _consensus_barlines
from copiadora.layout import Staff
from copiadora.symbols import Detection


def _staff(index, top):
    return Staff(index=index, lines=[top + 10.0 * i for i in range(5)])


class SingleStaffBarlineTest(unittest.TestCase):
    def test_kept_only_when_drawn_between_the_staves(self):
        staves = [_staff(0, 20), _staff(1, 140)]
        gray = np.full((220, 300), 255, np.uint8)
        gray[20:181, 100:102] = 0  # joins both staves
        converted = [Detection(notes=[], barlines=[100.0, 200.0]), Detection(notes=[], barlines=[])]
        _consensus_barlines(converted, [0, 1], staves, gray)
        self.assertEqual(converted[1].barlines, [100.0])


if __name__ == "__main__":
    unittest.main()
