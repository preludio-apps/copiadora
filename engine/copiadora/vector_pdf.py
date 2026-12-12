"""Direct symbol reading for digital (vector) PDFs, such as MuseScore exports.

Digital PDFs keep music as SMuFL glyphs and vector lines, so durations and
pitches can be read exactly instead of inferred from ink. This module handles
single-staff systems; multi-staff systems need a grouping step first.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .model import Measure, Note, Part, Score
from .symbols import pitch_from_position

NOTEHEADS = {0xE0A4: "black", 0xE0A3: "half", 0xE0A2: "whole"}
FLAGS = {
    0xE240: (1, "up"),
    0xE241: (1, "down"),
    0xE242: (2, "up"),
    0xE243: (2, "down"),
    0xE244: (3, "up"),
    0xE245: (3, "down"),
}
RESTS = {0xE4E3: 4.0, 0xE4E4: 2.0, 0xE4E5: 1.0, 0xE4E6: 0.5, 0xE4E7: 0.25}
DOT = 0xE1E7
TYPE_NAMES = {4.0: "whole", 2.0: "half", 1.0: "quarter", 0.5: "eighth", 0.25: "16th", 0.125: "32nd"}


class Staff:
    def __init__(self, lines: List[float], x0: float, x1: float):
        self.lines = lines
        self.bottom = lines[0]
        self.top = lines[-1]
        self.space = (self.top - self.bottom) / 4.0
        self.x0 = x0
        self.x1 = x1
        self.barlines: List[float] = []


def is_digital(path: str, page: int = 0) -> bool:
    """True when the page sets music in SMuFL glyphs (e.g. Leland, Bravura)."""
    return bool(_glyphs_and_curves(path, page)[0])


def _glyphs_and_curves(path: str, page: int):
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTChar, LTCurve

    layout = next(iter(extract_pages(path, page_numbers=[page])))
    glyphs, curves = [], []

    def walk(obj):
        if isinstance(obj, LTChar):
            text = obj.get_text()
            if text and 0xE000 <= ord(text[0]) <= 0xF8FF:
                glyphs.append((ord(text[0]), obj.matrix[4], obj.matrix[5]))
        elif isinstance(obj, LTCurve):
            curves.append(obj)
        if hasattr(obj, "__iter__") and not isinstance(obj, (str, bytes)):
            for child in obj:
                walk(child)

    walk(layout)
    return glyphs, curves


def _staves(curves) -> List[Staff]:
    horizontals = sorted(
        {round(c.y0, 1) for c in curves if abs(c.y1 - c.y0) < 0.5 and c.x1 - c.x0 > 20}
    )
    staves: List[Staff] = []
    i = 0
    while i + 4 < len(horizontals):
        group = horizontals[i : i + 5]
        space = (group[-1] - group[0]) / 4.0
        gaps = [b - a for a, b in zip(group, group[1:])]
        if 3.0 <= space <= 8.0 and all(abs(g - space) <= 0.15 * space for g in gaps):
            xs = [c for c in curves if abs(c.y1 - c.y0) < 0.5 and any(abs(c.y0 - y) < 0.3 for y in group)]
            x0 = min(c.x0 for c in xs)
            x1 = max(c.x1 for c in xs)
            staves.append(Staff(group, x0, x1))
            i += 5
        else:
            i += 1
    for staff in staves:
        verticals = [
            c.x0
            for c in curves
            if abs(c.x1 - c.x0) < 0.5
            and c.y0 <= staff.bottom + 0.5
            and c.y1 >= staff.top - 0.5
        ]
        staff.barlines = sorted({round(x, 1) for x in verticals})
    return staves


def _staff_for(staves: List[Staff], y: float) -> Optional[Staff]:
    for staff in staves:
        if staff.bottom - 4 * staff.space <= y <= staff.top + 4 * staff.space:
            return staff
    return None


def _nearest_head(heads: List[dict], staff: Staff, x: float, y: float, dy_min: float, dy_max: float, dx_max: float):
    best, best_dist = None, None
    for head in heads:
        if head["staff"] is not staff:
            continue
        dx, dy = x - head["x"], y - head["y"]
        if not (-staff.space <= dx <= dx_max) or not (dy_min <= dy <= dy_max):
            continue
        dist = abs(dx) + abs(dy)
        if best is None or dist < best_dist:
            best, best_dist = head, dist
    return best


def score_from_pdf(path: str, page: int = 0, beats: float = 4.0, fifths: int = 0) -> Score:
    """Read one digital page into a single-part score, measure by measure."""
    glyphs, curves = _glyphs_and_curves(path, page)
    staves = sorted(_staves(curves), key=lambda staff: -staff.top)
    if not staves:
        return Score(parts=[], key_fifths=fifths, time_beats=beats)

    heads, flags, dots, rests = [], [], [], []
    for code, x, y in glyphs:
        staff = _staff_for(staves, y)
        if staff is None:
            continue
        if code in NOTEHEADS:
            heads.append({"code": code, "x": x, "y": y, "staff": staff, "flags": 0, "dot": False})
        elif code in FLAGS:
            flags.append((x, y, staff, FLAGS[code]))
        elif code == DOT:
            dots.append((x, y, staff))
        elif code in RESTS:
            rests.append((code, x, y, staff))

    for x, y, staff, (count, direction) in flags:
        if direction == "up":
            head = _nearest_head(heads, staff, x, y, 0.0, 5 * staff.space, 2.0 * staff.space)
        else:
            head = _nearest_head(heads, staff, x, y, -5 * staff.space, 0.0, 2.0 * staff.space)
        if head is not None:
            head["flags"] = max(head["flags"], count)

    for x, y, staff in dots:
        head = _nearest_head(heads, staff, x, y, -staff.space, staff.space, 3.0 * staff.space)
        if head is not None:
            head["dot"] = True

    notes: List[Tuple[Staff, float, Note]] = []
    for head in heads:
        staff = head["staff"]
        base = {"black": 1.0, "half": 2.0, "whole": 4.0}[NOTE_KIND[head["code"]]]
        quarters = base
        if NOTE_KIND[head["code"]] == "black" and head["flags"]:
            quarters = 1.0 / (2 ** head["flags"])
        if head["dot"]:
            quarters *= 1.5
        position = round((head["y"] - staff.bottom) / (staff.space / 2.0)) - 4
        note = Note(
            pitch=pitch_from_position(position, "G", fifths),
            quarters=quarters,
            note_type=TYPE_NAMES.get(base if not head["flags"] else quarters, "quarter"),
            dot=head["dot"],
            source_box=[head["x"], head["y"], head["x"], head["y"]],
        )
        notes.append((staff, head["x"], note))

    for code, x, y, staff in rests:
        quarters = RESTS[code]
        note = Note(pitch="REST", quarters=quarters, note_type=TYPE_NAMES.get(quarters, "quarter"))
        notes.append((staff, x, note))

    measures: List[Measure] = []
    for staff in staves:
        bounds = sorted(set([staff.x0] + [x for x in staff.barlines if x >= staff.x0 - 0.5]))
        for left, right in zip(bounds, bounds[1:]):
            if right - left < 4:
                continue
            members = [(x, note) for s, x, note in notes if s is staff and left <= x < right - 0.5]
            members.sort(key=lambda item: item[0])
            measures.append(Measure(number=len(measures) + 1, notes=[note for _, note in members]))

    return Score(
        parts=[Part("Part 1", measures=measures)],
        key_fifths=fifths,
        time_beats=beats,
    )


NOTE_KIND = {code: name for code, name in NOTEHEADS.items()}
