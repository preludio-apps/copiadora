"""Review helpers for a converted MusicXML file.

``flag_measures`` lists measures whose note durations do not fill the time
signature, so a reviewer knows where to look. ``apply_corrections`` edits a
MusicXML file from a corrections list. It never guesses: every change must be
named explicitly by the reviewer.

A correction addresses a note by part (1-based ``P`` index), measure number and
note position within that measure (0-based, counting every ``<note>`` element,
rests included). It may set ``pitch`` (e.g. "D#4") and/or ``quarters``.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

from .musicxml import parse

TOLERANCE = 0.01
TYPE_OF = {4.0: "whole", 2.0: "half", 1.0: "quarter", 0.5: "eighth", 0.25: "16th", 0.125: "32nd"}
STEP = re.compile(r"^([A-G])(#{1,2}|b{1,2})?(-?\d+)$")
ALTER = {"#": 1, "##": 2, "b": -1, "bb": -2}


def flag_measures(path: str) -> List[dict]:
    """Measures whose filled length differs from the time signature."""
    score = parse(path)
    flags = []
    for index, part in enumerate(score.parts, start=1):
        for measure in part.measures:
            if measure.expected_beats is None:
                continue
            if abs(measure.beats - measure.expected_beats) > TOLERANCE:
                flags.append(
                    {
                        "part": index,
                        "part_name": part.name,
                        "measure": measure.number,
                        "beats": round(measure.beats, 3),
                        "expected": round(measure.expected_beats, 3),
                    }
                )
    return flags


def list_measure_notes(path: str, part: int, measure: int) -> List[dict]:
    """Notes of one measure in the order ``apply_corrections`` addresses them."""
    root = ET.parse(path).getroot()
    parts = root.findall("part")
    if not 1 <= part <= len(parts):
        raise ValueError("no such part: %d" % part)
    target = next(
        (m for m in parts[part - 1].findall("measure") if m.get("number") == str(measure)),
        None,
    )
    if target is None:
        raise ValueError("no such measure: %d" % measure)
    notes = []
    for index, note in enumerate(target.findall("note")):
        pitch = None
        pitch_el = note.find("pitch")
        if pitch_el is not None:
            step = pitch_el.findtext("step", "")
            alter = int(float(pitch_el.findtext("alter", "0")))
            accidental = {1: "#", -1: "b", 2: "##", -2: "bb"}.get(alter, "")
            pitch = "%s%s%s" % (step, accidental, pitch_el.findtext("octave", ""))
        notes.append(
            {
                "note": index,
                "pitch": pitch or "REST",
                "quarters": float(note.findtext("duration", "0")),
                "type": note.findtext("type", ""),
            }
        )
    return notes


def _set_pitch(note: ET.Element, pitch: str) -> None:
    match = STEP.match(pitch)
    if not match:
        raise ValueError("bad pitch: %s" % pitch)
    step, accidental, octave = match.group(1), match.group(2) or "", match.group(3)
    pitch_el = note.find("pitch")
    if pitch_el is None:
        rest = note.find("rest")
        if rest is not None:
            note.remove(rest)
        pitch_el = ET.Element("pitch")
        note.insert(list(note).index(note.find("duration")), pitch_el)
    for tag in ("step", "alter", "octave"):
        for child in pitch_el.findall(tag):
            pitch_el.remove(child)
    ET.SubElement(pitch_el, "step").text = step
    if accidental:
        ET.SubElement(pitch_el, "alter").text = str(ALTER[accidental])
    ET.SubElement(pitch_el, "octave").text = octave


def _set_quarters(note: ET.Element, quarters: float, divisions: float) -> None:
    duration = note.find("duration")
    if duration is None:
        raise ValueError("note without duration")
    duration.text = str(int(round(quarters * divisions)))
    note_type = note.find("type")
    name = TYPE_OF.get(quarters)
    if note_type is not None and name:
        note_type.text = name


def apply_corrections(path: str, corrections: List[dict], out_path: str) -> dict:
    """Apply explicit note corrections and write a new MusicXML file."""
    tree = ET.parse(path)
    root = tree.getroot()
    applied, errors = 0, []
    parts: Dict[int, ET.Element] = {
        index: part for index, part in enumerate(root.findall("part"), start=1)
    }
    for correction in corrections:
        part = parts.get(int(correction["part"]))
        if part is None:
            errors.append({"correction": correction, "error": "no such part"})
            continue
        measure = next(
            (m for m in part.findall("measure") if m.get("number") == str(correction["measure"])),
            None,
        )
        if measure is None:
            errors.append({"correction": correction, "error": "no such measure"})
            continue
        notes = measure.findall("note")
        position = int(correction["note"])
        if not 0 <= position < len(notes):
            errors.append({"correction": correction, "error": "no such note"})
            continue
        divisions = 1.0
        for element in part.iter("divisions"):
            divisions = float(element.text)
            break
        note = notes[position]
        try:
            if correction.get("pitch"):
                _set_pitch(note, correction["pitch"])
            if correction.get("quarters") is not None:
                _set_quarters(note, float(correction["quarters"]), divisions)
        except ValueError as error:
            errors.append({"correction": correction, "error": str(error)})
            continue
        applied += 1
    tree.write(out_path, encoding="UTF-8", xml_declaration=True)
    return {"applied": applied, "errors": errors, "out": out_path}


def load_corrections(path: str) -> List[dict]:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    return data["corrections"] if isinstance(data, dict) else data
