import unittest

from copiadora.layout import Staff as LayoutStaff
from copiadora.vector_pdf import Staff, _multibar_rests


class MultiBarRestTest(unittest.TestCase):
    def test_reads_digit_glyphs_above_the_staff(self):
        staff = Staff([100.0, 110.0, 120.0, 130.0, 140.0], 0.0, 600.0)
        # "21" at x=200, "2" at x=400; time signature "2/4" inside the staff
        glyphs = [
            (0xE082, 200.0, 155.0), (0xE081, 208.0, 155.0),
            (0xE082, 400.0, 155.0),
            (0xE082, 40.0, 120.0), (0xE084, 40.0, 105.0),
        ]
        self.assertEqual(_multibar_rests(glyphs, staff), [(200.0, 21), (400.0, 2)])
        self.assertIsNotNone(LayoutStaff(0, [100.0, 110.0, 120.0, 130.0, 140.0]))


if __name__ == "__main__":
    unittest.main()
