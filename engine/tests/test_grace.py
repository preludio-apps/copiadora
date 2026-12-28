import unittest
import xml.etree.ElementTree as ET

from copiadora.export import to_musicxml
from copiadora.interpret import measures_from
from copiadora.model import Note, Part, Score


class GraceNoteTest(unittest.TestCase):
    def test_grace_takes_no_time(self):
        notes = [
            Note("E5", 0.0, "16th", grace=True, source_x=10.0),
            Note("E5", 4.0, "whole", source_x=20.0),
        ]
        measure = measures_from(notes, [100.0], 4.0, enforce_meter=True)[0]
        self.assertEqual([n.quarters for n in measure.notes], [0.0, 4.0])
        xml = to_musicxml(Score(parts=[Part("P", [measure])]))
        first = ET.fromstring(xml.split("\n", 1)[1]).find(".//note")
        self.assertIsNotNone(first.find("grace"))
        self.assertIsNone(first.find("duration"))


if __name__ == "__main__":
    unittest.main()
