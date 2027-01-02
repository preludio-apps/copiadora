"""MusicXML export from Copiadora's internal score model.

Only what the current recognition stage actually knows is written. Unknown
information (lyrics, accidentals, dynamics, cue status) is omitted rather than
invented.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from .model import Score


def to_musicxml(score: Score) -> str:
    root = ET.Element("score-partwise", version="3.1")
    work = ET.SubElement(root, "work")
    ET.SubElement(work, "work-title").text = score.title

    part_list = ET.SubElement(root, "part-list")
    for index, part in enumerate(score.parts, start=1):
        score_part = ET.SubElement(part_list, "score-part", id="P%d" % index)
        ET.SubElement(score_part, "part-name").text = part.name

    for index, part in enumerate(score.parts, start=1):
        part_el = ET.SubElement(root, "part", id="P%d" % index)
        shifted: dict = {}  # staff -> inside an 8va line
        for measure_index, measure in enumerate(part.measures):
            measure_el = ET.SubElement(part_el, "measure", number=str(measure.number))
            # Attributes belong in the first *written* measure, which need not
            # be numbered 1 when an excerpt starts partway through a score.
            if measure_index == 0:
                attributes = ET.SubElement(measure_el, "attributes")
                ET.SubElement(attributes, "divisions").text = "12"
                key = ET.SubElement(attributes, "key")
                ET.SubElement(key, "fifths").text = str(score.key_fifths)
                time = ET.SubElement(attributes, "time")
                beats_text = ("%g" % score.time_beats)
                # MusicXML expects integer beats in common cases.
                if float(beats_text).is_integer():
                    beats_text = str(int(float(beats_text)))
                ET.SubElement(time, "beats").text = beats_text
                ET.SubElement(time, "beat-type").text = str(score.time_beat_type)
                if part.staves > 1:
                    ET.SubElement(attributes, "staves").text = str(part.staves)
                defaults = {1: ("G", 2), 2: ("F", 4)}
                for staff_no in range(1, part.staves + 1):
                    sign, line, *rest = (part.clefs or defaults).get(staff_no, ("G", 2))
                    clef = ET.SubElement(attributes, "clef")
                    if part.staves > 1:
                        clef.set("number", str(staff_no))
                    ET.SubElement(clef, "sign").text = sign
                    ET.SubElement(clef, "line").text = str(line)
                    if rest and rest[0]:
                        ET.SubElement(clef, "clef-octave-change").text = str(rest[0])
                if part.transpose_fifths or part.transpose_octave:
                    transpose = ET.SubElement(attributes, "transpose")
                    ET.SubElement(transpose, "diatonic").text = "0"
                    ET.SubElement(transpose, "chromatic").text = str(part.transpose_fifths)
                    ET.SubElement(
                        transpose, "octave-change"
                    ).text = str(part.transpose_octave)
            staff_elapsed: dict = {}
            voices: dict = {}
            for note in measure.notes:
                v = note.voice + 4 * (note.staff - 1) if part.staves > 1 else note.voice
                voices.setdefault((note.staff, v), []).append(note)
            for (staff, voice), notes in voices.items():
                if staff_elapsed:
                    backup = ET.SubElement(measure_el, "backup")
                    ET.SubElement(backup, "duration").text = str(max(staff_elapsed.values()))
                elapsed = 0
                for note in notes:
                    if not note.chord:
                        elapsed += int(round(note.quarters * 12))
                    if note.ottava != shifted.get(note.staff, False):
                        shifted[note.staff] = note.ottava
                        direction = ET.SubElement(measure_el, "direction", placement="above")
                        kind = ET.SubElement(direction, "direction-type")
                        ET.SubElement(kind, "octave-shift", type="down" if note.ottava else "stop", size="8")
                        if part.staves > 1:
                            ET.SubElement(direction, "staff").text = str(note.staff)
                    note_el = ET.SubElement(measure_el, "note")
                    if note.grace:
                        ET.SubElement(note_el, "grace").set("slash", "yes")
                    if note.chord:
                        ET.SubElement(note_el, "chord")
                    if note.pitch == "REST":
                        ET.SubElement(note_el, "rest")
                        ET.SubElement(note_el, "duration").text = str(int(round(note.quarters * 12)))
                        ET.SubElement(note_el, "voice").text = str(voice)
                        ET.SubElement(note_el, "type").text = note.note_type
                        if part.staves > 1:
                            ET.SubElement(note_el, "staff").text = str(note.staff)
                        continue
                    pitch = ET.SubElement(note_el, "pitch")
                    step = note.pitch[0]
                    remainder = note.pitch[1:]
                    ET.SubElement(pitch, "step").text = step
                    if remainder.startswith("#"):
                        ET.SubElement(pitch, "alter").text = "1"
                    elif remainder.startswith("b"):
                        ET.SubElement(pitch, "alter").text = "-1"
                    digits = "".join(ch for ch in remainder if ch.isdigit())
                    ET.SubElement(pitch, "octave").text = digits or "4"
                    if not note.grace:  # MusicXML grace notes carry no duration
                        ET.SubElement(note_el, "duration").text = str(int(round(note.quarters * 12)))
                    ET.SubElement(note_el, "voice").text = str(voice)
                    ET.SubElement(note_el, "type").text = note.note_type
                    if note.dot:
                        ET.SubElement(note_el, "dot")
                    if note.tuplet:
                        modification = ET.SubElement(note_el, "time-modification")
                        ET.SubElement(modification, "actual-notes").text = "3"
                        ET.SubElement(modification, "normal-notes").text = "2"
                    if part.staves > 1:
                        ET.SubElement(note_el, "staff").text = str(note.staff)
                staff_elapsed[staff] = elapsed

    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(
        root, encoding="unicode", short_empty_elements=True
    ) + "\n"


def write_musicxml(score: Score, path: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(to_musicxml(score))
