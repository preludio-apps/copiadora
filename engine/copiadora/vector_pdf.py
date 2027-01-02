"""Direct symbol reading for digital (vector) PDFs, such as MuseScore exports.

Digital PDFs keep music as SMuFL glyphs and vector lines, so pitches and
durations can be read exactly instead of inferred from ink. Staves are grouped
into systems; each staff position within a system is one part.
"""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

import numpy as np

from .model import Measure, Note, Part, Score
from .symbols import pitch_from_position

NOTEHEADS = {0xE0A4: "black", 0xE0A3: "half", 0xE0A2: "whole"}
FLAGS = {
    0xE240: 1,
    0xE241: 1,
    0xE242: 2,
    0xE243: 2,
    0xE244: 3,
    0xE245: 3,
}
RESTS = {0xE4E3: 4.0, 0xE4E4: 2.0, 0xE4E5: 1.0, 0xE4E6: 0.5, 0xE4E7: 0.25}
CLEFS = {
    0xE050: ("G", 0),
    0xE052: ("G", -1),
    0xE053: ("G", 1),
    0xE062: ("F", 0),
    0xE064: ("F", -1),
    0xE065: ("F", 1),
}
DOT = 0xE1E7
ACCIDENTALS = {0xE260: "b", 0xE261: "", 0xE262: "#"}
TYPE_NAMES = {4.0: "whole", 2.0: "half", 1.0: "quarter", 0.5: "eighth", 0.25: "16th", 0.125: "32nd"}
SYSTEM_GAP = 10.0


class Staff:
    def __init__(self, lines: List[float], x0: float, x1: float):
        self.lines = lines
        self.bottom = lines[0]
        self.top = lines[-1]
        self.space = (self.top - self.bottom) / 4.0
        self.center = (self.top + self.bottom) / 2.0
        self.x0 = x0
        self.x1 = x1
        self.clef = ("G", 0)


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


def _tuplet_brackets(path: str, page: int, space: float) -> List[Tuple[float, float, float]]:
    """(x0, x1, y) of triplet brackets: a bracket rectangle with a '3' label centred under it."""
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTChar, LTRect

    layout = next(iter(extract_pages(path, page_numbers=[page])))
    labels, rects = [], []

    def walk(obj):
        if isinstance(obj, LTChar):
            if obj.get_text() == "3" and "Leland" not in obj.fontname:
                labels.append((obj.matrix[4], obj.matrix[5]))
        elif isinstance(obj, LTRect) and obj.y1 - obj.y0 < 3.0 and 1.5 * space <= obj.x1 - obj.x0 <= 6 * space:
            rects.append((obj.x0, obj.x1, obj.y0))
        if hasattr(obj, "__iter__") and not isinstance(obj, (str, bytes)):
            for child in obj:
                walk(child)

    walk(layout)
    brackets = []
    for lx, ly in labels:
        above = [r for r in rects if 0 < r[2] - ly <= 3 * space and abs((r[0] + r[1]) / 2 - lx) <= 1.5 * space]
        if above:
            brackets.append(min(above, key=lambda r: r[2]))
    return brackets


def _staves(curves) -> List[Staff]:
    """Find five-line staves: any bottom line plus four equally spaced lines above it."""
    horizontals = sorted(
        {round(c.y0, 1) for c in curves if abs(c.y1 - c.y0) < 0.5 and c.x1 - c.x0 > 20}
    )

    def present(y: float) -> bool:
        return any(abs(h - y) < 0.3 for h in horizontals)

    staves: List[Staff] = []
    for bottom in horizontals:
        for top_candidate in horizontals:
            space = (top_candidate - bottom) / 4.0
            if not 3.0 <= space <= 8.0:
                continue
            lines = [bottom + k * space for k in range(5)]
            if not all(present(y) for y in lines):
                continue
            if any(not (lines[-1] < s.bottom - 0.5 or lines[0] > s.top + 0.5) for s in staves):
                break
            xs = [c for c in curves if abs(c.y1 - c.y0) < 0.5 and any(abs(c.y0 - y) < 0.3 for y in lines)]
            staves.append(Staff(lines, min(c.x0 for c in xs), max(c.x1 for c in xs)))
            break
    return sorted(staves, key=lambda staff: -staff.top)


def _systems(staves: List[Staff], size: Optional[int] = None) -> List[List[Staff]]:
    if size and len(staves) % size == 0:
        return [staves[i : i + size] for i in range(0, len(staves), size)]
    systems: List[List[Staff]] = []
    for staff in staves:
        if systems and systems[-1][-1].bottom - staff.top < SYSTEM_GAP * staves[0].space:
            systems[-1].append(staff)
        else:
            systems.append([staff])
    return systems


def _nearest_staff(staves: List[Staff], y: float) -> Optional[Staff]:
    best = min(staves, key=lambda staff: abs(staff.center - y), default=None)
    if best is None or abs(best.center - y) > 6 * best.space:
        return None
    return best


def _shift_octave(pitch: str, octaves: int) -> str:
    if not octaves:
        return pitch
    match = re.match(r"^([A-G][#b]?)(-?\d+)$", pitch)
    if not match:
        return pitch
    return "%s%d" % (match.group(1), int(match.group(2)) + octaves)


def _nearest_head(heads, staff: Staff, x: float, y: float, dy_min: float, dy_max: float, dx_max: float):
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


def _system_boundaries(system: List[Staff], curves) -> List[float]:
    xs = [
        c.x0
        for c in curves
        if abs(c.x1 - c.x0) < 0.5
        and c.linewidth >= 0.7
        and c.y1 - c.y0 > system[0].space * 3
        and any(c.y0 <= staff.bottom + 0.5 and c.y1 >= staff.top - 0.5 for staff in system)
    ]
    left = min(staff.x0 for staff in system)
    bounds = sorted({round(x, 1) for x in xs if x >= left - 0.5} | {round(left, 1)})
    return bounds


SHARP, FLAT = 0xE262, 0xE260
TIME_SIG_DIGITS = {0xE080 + i: str(i) for i in range(10)}


def _multibar_rests(glyphs, staff: Staff) -> List[Tuple[float, int]]:
    """(x, count) of printed multi-bar rest numbers above ``staff``."""
    digits = [
        (x, y, TIME_SIG_DIGITS[code])
        for code, x, y in glyphs
        if code in TIME_SIG_DIGITS
        and staff.top + staff.space * 0.5 <= y <= staff.top + staff.space * 4.0
    ]
    digits.sort(key=lambda item: (round(item[1]), item[0]))
    groups: List[List[Tuple[float, float, str]]] = []
    for x, y, digit in digits:
        if groups and abs(y - groups[-1][-1][1]) <= 1.5 and 0 < x - groups[-1][-1][0] <= staff.space * 2.0:
            groups[-1].append((x, y, digit))
        else:
            groups.append([(x, y, digit)])
    return [(group[0][0], int("".join(d for _, _, d in group))) for group in groups]
TIME_SIG_COMMON = 0xE08A
TIME_SIG_CUT = 0xE08B


def _system_fifths(glyphs, system: List[Staff], default: int) -> int:
    """Key signature at the start of a system, falling back to the page key."""
    staff = system[0]
    sharps = flats = 0
    for code, x, y in glyphs:
        if staff.bottom - staff.space <= y <= staff.top + staff.space and x < staff.x0 + 40:
            if code == SHARP:
                sharps += 1
            elif code == FLAT:
                flats += 1
    return sharps - flats if sharps or flats else default


def detect_fifths(path: str, page: int = 0) -> int:
    """Key from the accidentals in the first system's key signature (0 when none)."""
    glyphs, curves = _glyphs_and_curves(path, page)
    systems = _systems(_staves(curves))
    if not systems:
        return 0
    first = systems[0][0]
    sharps = flats = 0
    for code, x, y in glyphs:
        if first.bottom - first.space <= y <= first.top + first.space and x < first.x0 + 120:
            if code == SHARP:
                sharps += 1
            elif code == FLAT:
                flats += 1
    return sharps - flats if sharps or flats else 0


def detect_meter(path: str, page: int = 0):
    """Time signature (beats, beat_type) from the first system, or None.

    Reads SMuFL time-signature digits. Common/cut time map to 4/4 and 2/2.
    Returns None when no time signature glyphs are present so callers keep
    their explicit value.
    """
    glyphs, curves = _glyphs_and_curves(path, page)
    systems = _systems(_staves(curves))
    if not systems:
        return None
    first = systems[0][0]
    top_row = []
    bottom_row = []
    for code, x, y in glyphs:
        if not (first.bottom - first.space <= y <= first.top + first.space):
            continue
        if x > first.x0 + 160:
            continue
        if code == TIME_SIG_COMMON:
            return (4, 4)
        if code == TIME_SIG_CUT:
            return (2, 2)
        if code in TIME_SIG_DIGITS:
            # In this coordinate system larger y is higher on the page.
            mid = (first.bottom + first.top) / 2.0
            (top_row if y >= mid else bottom_row).append((x, TIME_SIG_DIGITS[code]))
    if not top_row or not bottom_row:
        return None
    numerator = "".join(d for _, d in sorted(top_row))
    denominator = "".join(d for _, d in sorted(bottom_row))
    if not (numerator.isdigit() and denominator.isdigit()):
        return None
    beats, beat_type = int(numerator), int(denominator)
    if beats <= 0 or beat_type not in {1, 2, 4, 8, 16, 32}:
        return None
    return (beats, beat_type)


_TRANSPOSITIONS = (
    ("bb trumpet", -2), ("bb clarinet", -2), ("bb soprano", -2),
    ("bb tenor", -2), ("bb baritone", -2), ("b trumpet", -2),
    ("eb alto", -9), ("eb clarinet", -9), ("e alto", -9),
    ("f horn", -5), ("a clarinet", -3),
)


def _transposition_from_text(text: str) -> int:
    normalized = " ".join(text.replace("♭", "b").lower().split())
    for label, semitones in _TRANSPOSITIONS:
        if label in normalized:
            return semitones
    return 0


def detect_transposition(path: str) -> int:
    """Chromatic transposition from the printed part name, or 0."""
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTChar

    page = next(iter(extract_pages(path, page_numbers=[0])))
    chars: List[str] = []

    def walk(obj):
        if isinstance(obj, LTChar):
            chars.append(obj.get_text())
        if hasattr(obj, "__iter__") and not isinstance(obj, (str, bytes)):
            for child in obj:
                walk(child)

    walk(page)
    return _transposition_from_text("".join(chars))


def has_brace(path: str, page: int = 0) -> bool:
    """True when a piano brace glyph (SMuFL U+E000) is present."""
    glyphs, _ = _glyphs_and_curves(path, page)
    return any(code == 0xE000 for code, _, _ in glyphs)


def score_from_pdf(path: str, beats: Optional[float] = None, fifths: Optional[int] = None) -> Score:
    """Read every digital page into one score; each staff position within a system is a part."""
    from .importing import page_count

    if fifths is None:
        fifths = detect_fifths(path)
    meter = detect_meter(path)
    if beats is None:
        beats = float(meter[0]) if meter else 4.0
    beat_type = meter[1] if meter else 4
    from collections import Counter

    pages = range(page_count(path))
    sizes = Counter(
        len(system)
        for page in pages
        for system in _systems(_staves(_glyphs_and_curves(path, page)[1]))
    )
    size = sizes.most_common(1)[0][0] if sizes else None
    parts: List[Part] = []
    for page in pages:
        page_parts = _page_parts(path, page, fifths, size, 4.0 * beats / beat_type)
        for index, part in enumerate(page_parts):
            if index == len(parts):
                parts.append(Part(part.name))
            parts[index].measures.extend(part.measures)
            for staff_no, clef in part.clefs.items():
                parts[index].clefs.setdefault(staff_no, clef)
    transpose = detect_transposition(path)
    for part in parts:
        part.transpose_fifths = transpose
        for number, measure in enumerate(part.measures, start=1):
            measure.number = number
    return Score(parts=parts, key_fifths=fifths, time_beats=beats, time_beat_type=beat_type)


def _page_parts(
    path: str, page: int, fifths: int, size: Optional[int] = None, measure_quarters: float = 4.0
) -> List[Part]:
    glyphs, curves = _glyphs_and_curves(path, page)
    staves = _staves(curves)
    systems = _systems(staves, size)
    if not systems:
        return []

    heads, flags, dots, rests, accidentals, clef_changes = [], [], [], [], [], []
    for code, x, y in glyphs:
        staff = _nearest_staff(staves, y)
        if staff is None:
            continue
        if code in CLEFS:
            clef_changes.append((x, staff, CLEFS[code]))
        if code in NOTEHEADS:
            heads.append({"code": code, "x": x, "y": y, "staff": staff, "flags": 0, "dots": 0, "beams": 0})
        elif code in FLAGS:
            flags.append((x, y, staff, FLAGS[code]))
        elif code == DOT:
            dots.append((x, y, staff))
        elif code in RESTS:
            rests.append((code, x, y, staff))
        elif code in ACCIDENTALS:
            accidentals.append((x, y, staff, code))
        elif code in CLEFS:
            staff.clef = CLEFS[code]

    for x, y, staff, count in flags:
        head = _nearest_head(heads, staff, x, y, -5 * staff.space, 5 * staff.space, 2.0 * staff.space)
        if head is not None:
            head["flags"] = max(head["flags"], count)

    for head in heads:
        if NOTEHEADS[head["code"]] == "black" and not head["flags"]:
            head["beams"] = _beam_levels(head, head["staff"], curves)

    space = float(np.median([staff.space for staff in staves]))
    for x0, x1, by in _tuplet_brackets(path, page, space):
        under = [head for head in heads if x0 <= head["x"] <= x1 and NOTEHEADS[head["code"]] == "black"]
        if not under:
            continue
        nearest = min(under, key=lambda head: abs(head["y"] - by))
        group = [head for head in under if head["staff"] is nearest["staff"]]
        if len(group) == 3 and abs(nearest["y"] - by) < 12 * space:
            for head in group:
                head["tuplet"] = True

    rest_dots: dict = {}
    for x, y, staff in dots:
        head = _nearest_head(heads, staff, x, y, -staff.space, staff.space, 3.0 * staff.space)
        if head is not None:
            head["dots"] += 1
            continue
        best = None
        for index, (code, rx, ry, rstaff) in enumerate(rests):
            if rstaff is not staff:
                continue
            dx, dy = x - rx, y - ry
            if 0 < dx <= 3.0 * staff.space and abs(dy) < staff.space:
                if best is None or dx < best[0]:
                    best = (dx, index)
        if best is not None:
            rest_dots[best[1]] = rest_dots.get(best[1], 0) + 1

    for x, y, staff, code in accidentals:
        best = None
        for head in heads:
            if head["staff"] is not staff:
                continue
            dx, dy = head["x"] - x, head["y"] - y
            if 0 < dx <= 3.0 * staff.space and abs(dy) < 0.6 * staff.space:
                if best is None or (abs(dy), dx) < (best[0], best[1]):
                    best = (abs(dy), dx, head)
        if best is not None:
            best[2]["acc"] = code

    for head in heads:
        head["stem"] = _stem_dir(head, head["staff"], curves)
        prior = [c for c in clef_changes if c[1] is head["staff"] and c[0] <= head["x"] + 0.5]
        head["clef"] = prior[-1][2] if prior else head["staff"].clef

    max_parts = max(len(system) for system in systems)
    parts = [Part("Part %d" % (index + 1)) for index in range(max_parts)]
    for system in systems:
        bounds = _system_boundaries(system, curves)
        system_fifths = _system_fifths(glyphs, system, fifths)
        for index, staff in enumerate(system):
            parts[index].clefs.setdefault(1, (staff.clef[0], 2 if staff.clef[0] == "G" else 4))
            members = []
            for head in heads:
                if head["staff"] is staff:
                    members.append((head["x"], head))
            multi_rests = _multibar_rests(glyphs, staff)
            for rest_index, (code, x, y, rest_staff) in enumerate(rests):
                if rest_staff is staff:
                    dotted = rest_dots.get(rest_index, 0)
                    quarters = RESTS[code] * (2 - 0.5 ** dotted) if dotted else RESTS[code]
                    members.append((x, Note(pitch="REST", quarters=quarters, note_type=TYPE_NAMES.get(RESTS[code], "quarter"), dot=bool(dotted))))
            for left, right in zip(bounds, bounds[1:]):
                if right - left < 4:
                    continue
                expanded = next((count for x, count in multi_rests if left <= x < right), None)
                if expanded and expanded > 1:
                    rest_type = TYPE_NAMES.get(measure_quarters, "whole")
                    for _ in range(expanded):
                        parts[index].measures.append(
                            Measure(
                                number=len(parts[index].measures) + 1,
                                notes=[Note("REST", measure_quarters, rest_type)],
                            )
                        )
                    continue
                inside = sorted(
                    [item for item in members if left <= item[0] < right - 0.5], key=lambda item: item[0]
                )
                carry: dict = {}
                notes: List[Note] = []
                grouped: List[dict] = []

                def flush():
                    if grouped:
                        notes.extend(_chord_heads(grouped, staff, system_fifths, carry))
                        grouped.clear()

                for _, item in inside:
                    if isinstance(item, dict):
                        if grouped and abs(item["x"] - grouped[-1]["x"]) <= staff.space * 1.25:
                            grouped.append(item)
                            continue
                        flush()
                        grouped.append(item)
                    else:
                        flush()
                        notes.append(item)
                flush()
                parts[index].measures.append(Measure(number=len(parts[index].measures) + 1, notes=notes))

    return parts


def _stem_dir(head: dict, staff: Staff, curves) -> Optional[str]:
    """Stem direction of one notehead, or None when no stem is visible."""
    space = staff.space
    stems = [
        c for c in curves
        if abs(c.x1 - c.x0) < 0.5
        and c.y1 - c.y0 > 2.0 * space
        and c.y0 - 1.5 * space <= head["y"] <= c.y1 + 1.5 * space
        and -0.5 * space <= c.x0 - head["x"] <= 2.0 * space
    ]
    if not stems:
        return None
    stem = min(stems, key=lambda c: abs(c.x0 - head["x"]))
    return "up" if stem.y1 - head["y"] > head["y"] - stem.y0 else "down"


def _chord_heads(heads: List[dict], staff: Staff, fifths: int, carry: dict) -> List[Note]:
    """Stacked noteheads at one onset: chord if one stem, two voices if opposing stems."""
    ordered = sorted(heads, key=lambda h: h["y"])
    stems = {head.get("stem") for head in ordered if head.get("stem")}
    if "up" in stems and "down" in stems:
        result: List[Note] = []
        for direction, voice in (("up", 1), ("down", 2)):
            group = [head for head in ordered if head.get("stem") == direction]
            for key in ("flags", "beams", "dots"):
                shared = max(head.get(key, 0) for head in group)
                for head in group:
                    head[key] = shared
            for note in [_head_note(head, staff, fifths, carry) for head in group]:
                note.chord, note.voice = False, voice
                result.append(note)
        return result
    # In a chord only one head carries the stem, flag and dot; share them.
    for key in ("flags", "beams", "dots"):
        shared = max(head.get(key, 0) for head in ordered)
        for head in ordered:
            head[key] = shared
    notes = [_head_note(head, staff, fifths, carry) for head in ordered]
    for member in notes[1:]:
        member.chord = True
        member.quarters = notes[0].quarters
        member.note_type = notes[0].note_type
        member.dot = notes[0].dot
        member.tuplet = notes[0].tuplet
    return notes


def _head_note(head: dict, staff: Staff, fifths: int, carry: dict) -> Note:
    kind = NOTEHEADS[head["code"]]
    base = {"black": 1.0, "half": 2.0, "whole": 4.0}[kind]
    nominal = base
    if kind == "black" and head["flags"]:
        nominal = 1.0 / (2 ** head["flags"])
    elif kind == "black" and head["beams"]:
        nominal = 1.0 / (2 ** head["beams"])
    quarters = nominal
    if head["dots"]:
        quarters *= 2 - 0.5 ** head["dots"]
    if head.get("tuplet"):
        quarters *= 2.0 / 3.0
    position = round((head["y"] - staff.bottom) / (staff.space / 2.0)) - 4
    clef, octaves = head.get("clef", staff.clef)
    keyed = pitch_from_position(position, clef, fifths)
    octave = re.search(r"-?\d+$", keyed).group(0)
    letter = keyed[0]
    suffix = keyed[1 : len(keyed) - len(octave)]
    if head.get("acc") is not None:
        suffix = ACCIDENTALS[head["acc"]]
        carry[(letter, octave)] = suffix
    elif (letter, octave) in carry:
        suffix = carry[(letter, octave)]
    pitch = _shift_octave(letter + suffix + octave, octaves)
    return Note(
        pitch=pitch,
        quarters=quarters,
        note_type=TYPE_NAMES.get(nominal, "quarter"),
        dot=bool(head["dots"]),
        tuplet=bool(head.get("tuplet")),
        source_box=[head["x"], head["y"], head["x"], head["y"]],
    )


def _beam_levels(head: dict, staff: Staff, curves) -> int:
    """Number of beam bars crossing the stem of a notehead (0 when unbeamed)."""
    space = staff.space
    stems = [
        c
        for c in curves
        if abs(c.x1 - c.x0) < 0.5
        and c.y1 - c.y0 > 2.0 * space
        and c.y0 - 1.5 * space <= head["y"] <= c.y1 + 1.5 * space
        and -0.5 * space <= c.x0 - head["x"] <= 2.0 * space
    ]
    if not stems:
        return 0
    stem = min(stems, key=lambda c: abs(c.x0 - head["x"]))
    up = stem.y1 - head["y"] > head["y"] - stem.y0
    tip = stem.y1 if up else stem.y0
    bars = set()
    for c in curves:
        if not c.fill or c.y1 - c.y0 > 2.0 * space or c.x1 - c.x0 < 3.0:
            continue
        if not (c.x0 - 0.5 <= stem.x0 <= c.x1 + 0.5):
            continue
        centre = (c.y0 + c.y1) / 2.0
        if up and tip - 1.5 * space <= centre <= tip + 0.5 * space:
            bars.add(round(centre))
        elif not up and tip - 0.5 * space <= centre <= tip + 1.5 * space:
            bars.add(round(centre))
    return min(len(bars), 3)
