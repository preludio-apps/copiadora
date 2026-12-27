import os
import tempfile
import unittest

from copiadora import musicxml

NOTE = "<note><rest/><duration>%d</duration><voice>%d</voice><staff>%d</staff></note>"


def _length(body):
    xml = (
        '<score-partwise><part id="P1"><measure number="1">'
        "<attributes><divisions>1</divisions></attributes>%s"
        "</measure></part></score-partwise>" % body
    )
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "s.musicxml")
        with open(path, "w") as handle:
            handle.write(xml)
        return musicxml.parse(path).parts[0].measures[0].beats


class BackupTest(unittest.TestCase):
    def test_short_second_staff_does_not_shorten_the_measure(self):
        body = NOTE % (3, 1, 1) + "<backup><duration>3</duration></backup>" + NOTE % (2, 5, 2)
        self.assertEqual(_length(body), 3.0)

    def test_overfull_second_staff_is_still_reported(self):
        body = NOTE % (3, 1, 1) + "<backup><duration>3</duration></backup>" + NOTE % (4, 5, 2)
        self.assertEqual(_length(body), 4.0)


if __name__ == "__main__":
    unittest.main()
