from __future__ import annotations

import unittest

from PIL import Image, ImageDraw

from copiadora.layout import detect_staves


def _page(lines_per_staff, x_end=560):
    image = Image.new("RGB", (600, 300), "white")
    draw = ImageDraw.Draw(image)
    for lines in lines_per_staff:
        for y in lines:
            draw.line((40, y, x_end, y), fill="black", width=2)
    return image


class StaffDetectionTests(unittest.TestCase):
    def test_one_staff(self):
        staff = detect_staves(_page([[50, 70, 90, 110, 130]]), scale=1)
        self.assertEqual(len(staff), 1)
        self.assertEqual([round(y) for y in staff[0].lines], [50, 70, 90, 110, 130])
        self.assertEqual(staff[0].spacing, 20.0)

    def test_two_staves(self):
        staff = detect_staves(
            _page([[50, 70, 90, 110, 130], [200, 220, 240, 260, 280]]), scale=1
        )
        self.assertEqual(len(staff), 2)
        self.assertEqual(round(staff[1].top), 200)

    def test_blank_page_has_no_staves(self):
        self.assertEqual(detect_staves(Image.new("RGB", (600, 300), "white"), scale=1), [])

    def test_short_system_needs_lower_coverage(self):
        image = _page([[50, 70, 90, 110, 130]], x_end=140)  # 17% of page width
        self.assertEqual(detect_staves(image, scale=1), [])
        self.assertEqual(len(detect_staves(image, scale=1, coverage=0.1)), 1)


if __name__ == "__main__":
    unittest.main()
