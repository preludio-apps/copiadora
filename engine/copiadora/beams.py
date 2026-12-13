"""Beam detection from the source image.

Beams are the main missing duration signal on scanned scores. A beam is a dark
horizontal band outside the staff between two consecutive noteheads. Counting
distinct bands gives the beam level: one band = eighth, two = sixteenth, three =
thirty-second. Notes with no band keep their base duration.

Flags on single notes and tuplets are not decoded yet.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np

from .layout import Staff
from .symbols import Note

MIN_FRACTION = 0.65
MIN_THICKNESS = 5
SCAN_MIN_THICKNESS_FRACTION = 0.36


def beam_levels(gray: np.ndarray, notes: List[Note], staff: Staff, min_fraction: float = 0.0) -> Dict[int, int]:
    """Return beam level (0-3) for each note, by index in ``notes``."""
    levels: Dict[int, int] = {}
    ordered = sorted(enumerate(notes), key=lambda pair: pair[1].x)
    reach = max(30, int(staff.spacing * 6))
    rows = [
        y
        for y in range(
            max(0, int(staff.top) - reach),
            min(gray.shape[0], int(staff.bottom) + reach),
        )
        if all(abs(y - line) >= 3 for line in staff.lines)
    ]

    for (index_a, a), (index_b, b) in zip(ordered, ordered[1:]):
        if b.x - a.x > staff.spacing * 8.0:
            continue
        start, end = int(a.x) + 4, int(b.x) - 4
        if end <= start:
            continue
        bands, thickness = 0, 0
        minimum = max(MIN_THICKNESS, min_fraction * staff.spacing)
        for y in rows:
            fraction = float((gray[y, start:end] < 190).mean())
            if fraction >= MIN_FRACTION:
                thickness += 1
            else:
                if thickness >= minimum:
                    bands += 1
                thickness = 0
        if thickness >= minimum:
            bands += 1
        if bands:
            levels[index_a] = max(levels.get(index_a, 0), min(bands, 3))
            levels[index_b] = max(levels.get(index_b, 0), min(bands, 3))
    return levels


def beamed_indices(gray: np.ndarray, notes: List[Note], staff: Staff) -> set:
    """Backward-compatible set of notes with at least one beam."""
    return {index for index, level in beam_levels(gray, notes, staff).items() if level}
