import unittest
import xml.etree.ElementTree as ET

from copiadora.export import to_musicxml
from copiadora.model import Measure, Part, Score


class ClefExportTest(unittest.TestCase):
    def test_single_staff_keeps_its_clef_and_octave(self):
        part = Part(name="Bass", clefs={1: ("F", 4, 1)}, measures=[Measure(number=1)])
        root = ET.fromstring(to_musicxml(Score(parts=[part])).split("\n", 1)[1])
        clef = root.find(".//clef")
        self.assertEqual(
            [clef.findtext(tag) for tag in ("sign", "line", "clef-octave-change")],
            ["F", "4", "1"],
        )


if __name__ == "__main__":
    unittest.main()
