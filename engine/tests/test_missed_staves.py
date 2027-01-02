import unittest

from copiadora.layout import Staff, _add_missed


def _staff(top, gap=10.0):
    return Staff(index=0, lines=[top + gap * i for i in range(5)])


class MissedStaffTest(unittest.TestCase):
    def test_only_clear_matching_staves_are_added(self):
        merged = _add_missed(
            [_staff(0), _staff(200)],
            [[_staff(2), _staff(100), _staff(300, 14.0)], [_staff(101)]],
        )
        self.assertEqual([s.top for s in merged], [0.0, 100.0, 200.0])
        self.assertEqual([s.index for s in merged], [0, 1, 2])


if __name__ == "__main__":
    unittest.main()
