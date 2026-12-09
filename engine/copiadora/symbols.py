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
from typing import List, Tuple

import numpy as np

from .importing import ImageSource, render_page
from .layout import Staff, detect_staves

_LETTERS = ["C", "D", "E", "F", "G", "A", "B"]
_BASE = {"G": 30, "C": 28, "F": 16}  # diatonic number of the bottom line note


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


@dataclass
class Detection:
    notes: List[Note]
    barlines: List[float]


def pitch_from_y(y: float, staff: Staff, clef: str = "G") -> str:
    """Convert a vertical position to a written pitch using the clef and staff.

    ``clef='G'`` assumes treble. Clef detection is not implemented yet, so the
    caller must supply it; this is recorded as a limitation in the benchmark.
    """
    step = staff.spacing / 2.0
    index = round((staff.bottom - y) / step)
    diatonic = _BASE[clef] + index
    octave, letter = divmod(diatonic, 7)
    return "%s%d" % (_LETTERS[letter], octave)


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


def _centre(gray: np.ndarray, x: float, staff: Staff) -> float:
    """Vertical centre of the notehead at ``x``, from its dark extent."""
    top = max(0, int(staff.top) - 25)
    bottom = min(gray.shape[0], int(staff.bottom) + 26)
    rows = []
    for y in range(top, bottom):
        if any(abs(y - line) < 1.5 for line in staff.lines):
            continue
        count = int((gray[y, int(x) - 12 : int(x) + 13] < 160).sum())
        if count >= 5:
            rows.append(y)
    return (min(rows) + max(rows)) / 2.0 if rows else float(np.mean(staff.lines))


def _density(gray: np.ndarray, x: float, y: float, staff: Staff, rx: int = 9, ry: int = 6) -> float:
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


def _wide_run(gray: np.ndarray, x: float, y: float) -> int:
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
        strip = (gray[row, int(x) - 25 : int(x) + 26] < 160).astype(np.int16)
        if strip.size == 0:
            continue
        delta = np.diff(np.pad(strip, (1, 1)))
        runs = np.flatnonzero(delta == -1) - np.flatnonzero(delta == 1)
        if runs.size:
            widest = max(widest, int(runs.max()))
    return widest


def _open_candidates(gray: np.ndarray, staff: Staff, x_min: int, x_max: int) -> List[float]:
    """X positions of short horizontal dark runs: open noteheads and whole notes."""
    top = max(0, int(staff.top) - 6)
    bottom = min(gray.shape[0], int(staff.bottom) + 7)
    band = _binary(gray[top:bottom, x_min:x_max], 160)
    candidates: List[float] = []
    for row in band:
        delta = np.diff(np.pad(row, (1, 1)))
        for start, end in zip(np.flatnonzero(delta == 1), np.flatnonzero(delta == -1)):
            if 14 <= end - start <= 32:
                candidates.append((start + end) / 2.0 + x_min)
    candidates.sort()
    grouped = _groups(np.array([int(c) for c in candidates]), join=14)
    return [float(np.mean(group)) for group in grouped]


def detect_symbols(
    gray: np.ndarray,
    staff: Staff,
    clef: str = "G",
    ignore_left: float = 0.15,
) -> Detection:
    """Detect noteheads and barlines on one staff of a rendered page.

    ``ignore_left`` skips the clef/key/time-signature area at the left of the
    system. It is a prototype limitation, not a general solution.
    """
    height = staff.spacing * 4.0
    y0 = max(0, int(staff.top) - 60)
    y1 = min(gray.shape[0], int(staff.bottom) + 20)
    x_min = int(gray.shape[1] * ignore_left)
    band = _binary(gray[y0:y1, x_min:], 160)
    clean = _remove_staff_lines(band, staff, y0)
    columns = _columns(clean)

    bar_X: List[float] = []
    stem_X: List[float] = []
    for group in _groups(np.flatnonzero(columns >= height)):
        x = float(np.mean(group)) + x_min
        if x > x_min + 10:
            bar_X.append(x)
    for group in _groups(np.flatnonzero((columns >= 20) & (columns < height))):
        x = float(np.mean(group)) + x_min
        if x > x_min + 10 and not any(abs(x - b) < 12 for b in bar_X):
            stem_X.append(x)

    notes: List[Note] = []
    for stem_x in stem_X:
        y = _centre(gray, stem_x, staff)
        # A stem is attached to the *edge* of a notehead, up to about 12 px
        # away. Search sideways for the darkest ellipse before classifying.
        x = max(
            range(int(stem_x) - 16, int(stem_x) + 17),
            key=lambda candidate: _density(gray, candidate, y, staff),
        )
        x = float(x)
        density = _density(gray, x, y, staff)
        filled = density > 0.6
        if filled and _wide_run(gray, x, y) < 14:
            continue  # hollow glyph (e.g. the 'C' time signature), not a note
        quarter = 1.0 if filled else 2.0
        notes.append(
            Note(
                x=x,
                y=y,
                pitch=pitch_from_y(y, staff, clef),
                quarters=quarter,
                note_type="quarter" if filled else "half",
                filled=filled,
                has_stem=True,
                confidence=min(1.0, abs(density - 0.5) * 2 + 0.5),
            )
        )

    for x in _open_candidates(gray, staff, x_min, gray.shape[1]):
        if any(abs(x - stem) < 16 for stem in stem_X):
            continue
        if any(abs(x - bar) < 12 for bar in bar_X):
            continue
        y = _centre(gray, x, staff)
        if not (staff.top - 4 <= y <= staff.bottom + 4):
            continue
        density = _density(gray, x, y, staff)
        if density > 0.6:
            continue
        notes.append(
            Note(
                x=x,
                y=y,
                pitch=pitch_from_y(y, staff, clef),
                quarters=4.0,
                note_type="whole",
                filled=False,
                has_stem=False,
                confidence=0.6,
            )
        )

    notes.sort(key=lambda note: note.x)
    return Detection(notes=notes, barlines=sorted(bar_X))


def detect_page(
    image: ImageSource,
    page: int = 0,
    scale: float = 3.0,
    clef: str = "G",
    ignore_left: float = 0.15,
) -> Tuple[List[Staff], List[Detection]]:
    """Render a page and detect symbols on every staff."""
    gray = np.asarray(render_page(image, page=page, scale=scale).convert("L"))
    staves = detect_staves(gray, scale=1, coverage=0.5)
    return staves, [detect_symbols(gray, st, clef, ignore_left) for st in staves]
