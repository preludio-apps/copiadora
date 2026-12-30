import unittest

import numpy as np

from copiadora.layout import Staff, group_systems


def _staff(index, top):
    return Staff(index=index, lines=[top + 10.0 * i for i in range(5)])


class LinkedStaffTest(unittest.TestCase):
    def test_wide_grand_staff_is_joined_by_its_system_line(self):
        staves = [_staff(0, 20), _staff(1, 160), _staff(2, 320), _staff(3, 460)]
        gray = np.full((520, 600), 255, np.uint8)
        gray[20:201, 60:62] = 0
        gray[320:501, 60:62] = 0
        gray[:, 0:8] = 0  # scanner border
        self.assertEqual(group_systems(staves, gray), [[0, 1], [2, 3]])
        self.assertEqual(group_systems(staves), [[0], [1], [2], [3]])


if __name__ == "__main__":
    unittest.main()
