import unittest
import xml.etree.ElementTree as ET

from copiadora.export import to_musicxml
from copiadora.model import Measure, Note, Part, Score


class GrandStaffExportTest(unittest.TestCase):
    def test_second_staff_has_backup_and_voice_5(self):
        measure = Measure(number=1)
        for staff in (1, 2):
            note = Note("C4", 3.0, "half")
            note.staff = staff
            measure.notes.append(note)
        part = Part(name="Piano", staves=2, measures=[measure])
        root = ET.fromstring(to_musicxml(Score(parts=[part], time_beats=3)).split("\n", 1)[1])
        self.assertEqual([v.text for v in root.iter("voice")], ["1", "5"])
        self.assertEqual(root.find(".//backup/duration").text, "36")


if __name__ == "__main__":
    unittest.main()
