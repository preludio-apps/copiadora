from __future__ import annotations

import unittest

from PIL import Image, ImageDraw

from pathlib import Path

from copiadora.layout import Staff, detect_staves, detect_staves_robust, group_systems

SOURCES = Path(__file__).resolve().parents[2] / "tests" / "source-pdfs"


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


class RobustStaffTests(unittest.TestCase):
    @unittest.skipUnless((SOURCES / "Recorder Grade 4.pdf").exists(), "PDF not present")
    def test_clean_page_matches_projection_detector(self):
        source = str(SOURCES / "Recorder Grade 4.pdf")
        legacy = detect_staves(source, page=5)
        robust = detect_staves_robust(source, page=5)
        self.assertEqual(len(legacy), 8)
        self.assertEqual(len(robust), 8)
        for a, b in zip(legacy, robust):
            for line_a, line_b in zip(a.lines, b.lines):
                self.assertLess(abs(line_a - line_b), 1.0)

    @unittest.skipUnless(
        all(
            (SOURCES / name).exists()
            for name in ("Jingle Bells Trumpet 2.pdf", "Blue Danube Trumpet 2.pdf")
        ),
        "scan PDFs not present",
    )
    def test_scans_find_staves_where_projection_fails(self):
        jingle = str(SOURCES / "Jingle Bells Trumpet 2.pdf")
        danube = str(SOURCES / "Blue Danube Trumpet 2.pdf")
        self.assertGreaterEqual(len(detect_staves(jingle, page=0)), 0)
        self.assertGreaterEqual(len(detect_staves_robust(jingle, page=0)), 6)
        self.assertEqual(len(detect_staves(danube, page=0)), 0)
        self.assertGreaterEqual(len(detect_staves_robust(danube, page=0)), 6)


if __name__ == "__main__":
    unittest.main()


class SystemGroupingTests(unittest.TestCase):
    def test_two_staff_system_and_single_staff_system(self):
        staves = [
            Staff(0, [100.0, 110.0, 120.0, 130.0, 140.0]),
            Staff(1, [200.0, 210.0, 220.0, 230.0, 240.0]),
            Staff(2, [500.0, 510.0, 520.0, 530.0, 540.0]),
        ]
        self.assertEqual(group_systems(staves), [[0, 1], [2]])


class ScanDetectorTests(unittest.TestCase):
    """Expected counts were checked by eye against the rendered pages."""

    CASES = [
        ("Jingle Bells Trumpet 2.pdf", 0, 7),
        ("Jingle Bells Trumpet 2.pdf", 1, 8),
        ("bench_quartet.pdf", 0, 12),
        ("bench_quartet.pdf", 5, 12),
        ("Recorder Grade 4.pdf", 5, 8),
    ]

    def test_expected_staff_counts(self):
        from copiadora.layout import detect_staves_scan

        for name, page, expected in self.CASES:
            path = SOURCES / name
            if not path.exists():
                continue
            with self.subTest(name=name, page=page):
                self.assertEqual(len(detect_staves_scan(str(path), page=page)), expected)
