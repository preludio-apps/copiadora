"""Symbol detection for clean printed notation.

This stage detects noteheads and barlines from staff geometry. It does **not**
read clefs, key signatures, accidentals, rests, beams, ties or text yet; those
are flagged as limitations rather than guessed.

Notehead classification uses three deliberately simple signals:
vertical stems, dark-pixel density inside the notehead, and the vertical extent
of the dark blob. Open noteheads and whole notes have no filled interior.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median
from typing import List, Optional, Tuple

import numpy as np

from .importing import ImageSource, render_page
from .ink import pencil_confidence
from .layout import Staff, detect_staves, detect_staves_robust

_LETTERS = ["C", "D", "E", "F", "G", "A", "B"]
_BASE = {"G": 30, "C": 24, "F": 18}  # diatonic number of the bottom line note


@dataclass
class Note:
    x: float
    y: float
    pitch: str
    quarters: float
    note_type: str
    filled: bool
    has_stem: bool
    confidence: float
    pencil_confidence: float = 0.0
    dot: bool = False
    source_box: Optional[List[float]] = None
    staff_position: Optional[int] = None
    accidental: Optional[str] = None  # "#", "b" or "" (natural) when printed
    chord: bool = False  # shares the onset of the note before it
    grace: bool = False  # ornament that takes no time in the bar
    ottava: bool = False  # under an 8va line; pitch already raised


@dataclass
class Detection:
    notes: List[Note]
    barlines: List[float]


_FLAT_ORDER = ["B", "E", "A", "D", "G", "C", "F"]
_SHARP_ORDER = ["F", "C", "G", "D", "A", "E", "B"]


def apply_key(pitch: str, fifths: int) -> str:
    """Apply a key signature to a written pitch, preserving explicit alters."""
    if not fifths or "b" in pitch or "#" in pitch:
        return pitch
    step, remainder = pitch[0], pitch[1:]
    if fifths < 0 and step in _FLAT_ORDER[: -fifths]:
        return step + "b" + remainder
    if fifths > 0 and step in _SHARP_ORDER[:fifths]:
        return step + "#" + remainder
    return pitch


def _diatonic_pitch(number: int) -> str:
    octave, letter = divmod(number, 7)
    return "%s%d" % (_LETTERS[letter], octave)


def pitch_from_y(y: float, staff: Staff, clef: str = "G", fifths: int = 0) -> str:
    """Convert a vertical position to a written pitch using the clef and staff.

    ``clef='G'`` assumes treble. Clef detection is not implemented yet, so the
    caller must supply it; this is recorded as a limitation in the benchmark.
    """
    step = staff.spacing / 2.0
    index = round((staff.bottom - y) / step)
    return apply_key(_diatonic_pitch(_BASE[clef] + index), fifths)


def pitch_from_position(position, clef: str = "G", fifths: int = 0) -> str:
    """Convert Copista's ``staff_position`` attribute to a written pitch.

    ``0`` is the middle line (B4 in treble); each step is one diatonic step.
    """
    return apply_key(_diatonic_pitch(_BASE[clef] + 4 + int(position)), fifths)


def _binary(band: np.ndarray, threshold: int) -> np.ndarray:
    return (band < threshold).astype(np.int16)


def _remove_staff_lines(bw: np.ndarray, staff: Staff, offset: int) -> np.ndarray:
    clean = bw.copy()
    for line in staff.lines:
        for y in range(int(line) - offset - 1, int(line) - offset + 2):
            if 0 <= y < clean.shape[0]:
                clean[y] = 0
    return clean


def _columns(bw: np.ndarray) -> np.ndarray:
    return bw.sum(axis=0)


def _groups(indices: np.ndarray, join: int = 3) -> List[List[int]]:
    out: List[List[int]] = []
    for value in indices:
        value = int(value)
        if out and value <= out[-1][-1] + join:
            out[-1].append(value)
        else:
            out.append([value])
    return out


def _centre(gray: np.ndarray, x: float, staff: Staff, unit: float) -> float:
    """Vertical centre of the notehead at ``x``, from its dark extent."""
    top = max(0, int(staff.top) - 25)
    bottom = min(gray.shape[0], int(staff.bottom) + 26)
    half = max(8, int(round(unit * 1.3)))
    rows = []
    for y in range(top, bottom):
        if any(abs(y - line) < 1.5 for line in staff.lines):
            continue
        count = int((gray[y, int(x) - half : int(x) + half + 1] < 160).sum())
        if count >= 5:
            rows.append(y)
    return (min(rows) + max(rows)) / 2.0 if rows else float(np.mean(staff.lines))


def _density(
    gray: np.ndarray,
    x: float,
    y: float,
    staff: Staff,
    rx: int = 9,
    ry: int = 6,
) -> float:
    """Fraction of dark pixels inside a notehead-sized ellipse."""
    values = []
    for dy in range(-ry, ry + 1):
        for dx in range(-rx, rx + 1):
            if (dx / rx) ** 2 + (dy / ry) ** 2 > 1:
                continue
            py, px = round(y + dy), round(x + dx)
            if not (0 <= py < gray.shape[0] and 0 <= px < gray.shape[1]):
                continue
            if any(abs(py - line) < 1.2 for line in staff.lines):
                continue
            values.append(gray[py, px] < 160)
    return float(np.mean(values)) if values else 0.0


def _column_runs(bw: np.ndarray) -> np.ndarray:
    """Longest contiguous dark run in each column."""
    result = np.zeros(bw.shape[1], dtype=int)
    for x in range(bw.shape[1]):
        column = bw[:, x]
        delta = np.diff(np.pad(column, (1, 1)))
        starts = np.flatnonzero(delta == 1)
        ends = np.flatnonzero(delta == -1)
        result[x] = int((ends - starts).max()) if starts.size else 0
    return result


def _wide_run(gray: np.ndarray, x: float, y: float, span: int = 25) -> int:
    """Widest contiguous dark run just above/below a notehead centre.

    A filled notehead has a broad solid body (18-20 px here). The filled blob
    of a 'C' time signature is hollow and produces only short runs, which lets
    us reject it without a hard-coded left margin.
    """
    widest = 0
    for offset in (-5, 5):
        row = round(y + offset)
        if not (0 <= row < gray.shape[0]):
            continue
        strip = (gray[row, int(x) - span : int(x) + span + 1] < 160).astype(np.int16)
        if strip.size == 0:
            continue
        delta = np.diff(np.pad(strip, (1, 1)))
        runs = np.flatnonzero(delta == -1) - np.flatnonzero(delta == 1)
        if runs.size:
            widest = max(widest, int(runs.max()))
    return widest


def _glyph_extent(gray: np.ndarray, x: float, y: float, staff: Staff) -> int:
    """Height of the dark glyph around a candidate, ignoring staff-line rows.

    A notehead is roughly two staff steps tall. The 'C' time signature is much
    larger, which distinguishes it from a note without relying on a fixed left
    margin.
    """
    top = max(0, int(staff.top) - 40)
    bottom = min(gray.shape[0], int(staff.bottom) + 30)
    band = gray[top:bottom, max(0, int(x) - 20) : int(x) + 21].copy()
    for line in staff.lines:
        row = int(line) - top
        for offset in (-1, 0, 1):
            if 0 <= row + offset < band.shape[0]:
                band[row + offset] = 255
    rows = np.flatnonzero((band < 160).sum(axis=1) >= 3)
    return int(rows.max() - rows.min() + 1) if rows.size else 0


def _open_candidates(
    gray: np.ndarray, staff: Staff, x_min: int, x_max: int, unit: float
) -> List[float]:
    """X positions of short horizontal dark runs: open noteheads and whole notes."""
    top = max(0, int(staff.top) - 6)
    bottom = min(gray.shape[0], int(staff.bottom) + 7)
    band = _binary(gray[top:bottom, x_min:x_max], 160)
    candidates: List[float] = []
    for row in band:
        delta = np.diff(np.pad(row, (1, 1)))
        for start, end in zip(np.flatnonzero(delta == 1), np.flatnonzero(delta == -1)):
            if unit * 1.4 <= end - start <= unit * 3.4:
                candidates.append((start + end) / 2.0 + x_min)
    candidates.sort()
    grouped = _groups(np.array([int(c) for c in candidates]), join=14)
    return [float(np.mean(group)) for group in grouped]


def detect_symbols(
    gray: np.ndarray,
    staff: Staff,
    clef: str = "G",
    fifths: int = 0,
    ignore_left: float = 0.15,
) -> Detection:
    """Detect noteheads and barlines on one staff of a rendered page.

    ``ignore_left`` skips the clef/key/time-signature area at the left of the
    system. It is a prototype limitation, not a general solution.
    """
    # All sizes come from the detected staff geometry. The clean-score values
    # are unit=9.5px, rx=9, ry=6; scans get proportionally smaller noteheads.
    unit = staff.spacing / 2.0
    rx = max(5, int(round(unit * 0.95)))
    ry = max(4, int(round(unit * 0.60)))
    span = max(12, int(round(unit * 2.6)))
    reach = max(10, int(round(unit * 1.7)))
    height = staff.spacing * 4.0
    y0 = max(0, int(staff.top) - 60)
    y1 = min(gray.shape[0], int(staff.bottom) + 20)
    x_min = int(gray.shape[1] * ignore_left)
    # Barlines span the full staff; stems do not. Restricting the column
    # measurement to the staff band keeps long stems from becoming barlines.
    in_staff = _binary(
        gray[max(0, int(staff.top)) : min(gray.shape[0], int(staff.bottom) + 1), x_min:],
        160,
    )
    columns = _columns(in_staff)

    bar_X: List[float] = []
    stem_X: List[float] = []
    for group in _groups(np.flatnonzero(columns >= height * 0.9)):
        x = float(np.mean(group)) + x_min
        if x > x_min + 10:
            bar_X.append(x)
    for group in _groups(np.flatnonzero((columns >= unit * 1.2) & (columns < height * 0.9))):
        x = float(np.mean(group)) + x_min
        if x > x_min + 10 and not any(abs(x - bar) < reach for bar in bar_X):
            stem_X.append(x)

    notes: List[Note] = []
    for stem_x in stem_X:
        y = _centre(gray, stem_x, staff, unit)
        # Stems attach to the edge of a notehead. Search sideways for the
        # darkest correctly sized ellipse before classifying it.
        candidates = []
        for candidate in range(int(stem_x) - reach, int(stem_x) + reach + 1):
            candidate_density = _density(gray, candidate, y, staff, rx, ry)
            if candidate_density > 0.6 and _wide_run(gray, candidate, y, span) < unit * 1.4:
                continue  # barline fragment masquerading as a filled note
            candidates.append((candidate_density, candidate))
        if not candidates:
            continue
        x = float(max(candidates)[1])
        if _glyph_extent(gray, x, y, staff) > unit * 3.0:
            continue  # large glyph such as the 'C' time signature
        density = _density(gray, x, y, staff, rx, ry)
        filled = density > 0.6
        stem_strength = int(columns[max(0, int(stem_x) - x_min)])
        whole = not filled and stem_strength < unit * 1.5
        notes.append(
            Note(
                x=x,
                y=y,
                pitch=pitch_from_y(y, staff, clef, fifths),
                quarters=4.0 if whole else (1.0 if filled else 2.0),
                note_type="whole" if whole else ("quarter" if filled else "half"),
                filled=filled,
                has_stem=not whole,
                confidence=min(1.0, abs(density - 0.5) * 2 + 0.5),
                pencil_confidence=pencil_confidence(gray, [x - 10, y - 8, x + 10, y + 8]),
            )
        )

    for x in _open_candidates(gray, staff, x_min, gray.shape[1], unit):
        if any(abs(x - stem) < reach for stem in stem_X):
            continue
        if any(abs(x - bar) < reach for bar in bar_X):
            continue
        y = _centre(gray, x, staff, unit)
        if not (staff.top - 4 <= y <= staff.bottom + 4):
            continue
        if _density(gray, x, y, staff, rx, ry) > 0.6:
            continue
        notes.append(
            Note(
                x=x,
                y=y,
                pitch=pitch_from_y(y, staff, clef, fifths),
                quarters=4.0,
                note_type="whole",
                filled=False,
                has_stem=False,
                confidence=0.6,
                pencil_confidence=pencil_confidence(gray, [x - 12, y - 10, x + 12, y + 10]),
            )
        )

    notes.sort(key=lambda note: note.x)
    return Detection(notes=notes, barlines=sorted(bar_X))


def detect_page(
    image: ImageSource,
    page: int = 0,
    scale: float = 3.0,
    clef: str = "G",
    fifths: int = 0,
    ignore_left: float = 0.15,
    robust: bool = False,
) -> Tuple[List[Staff], List[Detection]]:
    """Render a page and detect symbols on every staff."""
    gray = np.asarray(render_page(image, page=page, scale=scale).convert("L"))
    staves = (
        detect_staves_robust(gray, scale=1)
        if robust
        else detect_staves(gray, scale=1, coverage=0.5)
    )
    return staves, [detect_symbols(gray, st, clef, fifths, ignore_left) for st in staves]
