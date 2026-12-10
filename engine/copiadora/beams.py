"""Beam detection from the source image.

Beams are the main missing duration signal on scanned scores. The detector
looks for a dark horizontal bar *outside* the staff between two consecutive
noteheads — the space occupied by a beam, not by a staff line. A pair so
connected makes both notes eighths. Multiple beams (sixteenths) and flags on
single notes are not decoded yet.
"""

from __future__ import annotations

from typing import List, Set

import numpy as np

from .layout import Staff
from .symbols import Note


def beamed_indices(gray: np.ndarray, notes: List[Note], staff: Staff) -> Set[int]:
    """Indices of notes joined to a neighbour by a beam."""
    result: Set[int] = set()
    ordered = sorted(enumerate(notes), key=lambda pair: pair[1].x)
    reach = max(30, int(staff.spacing * 3))
    band_top = range(max(0, int(staff.top) - reach), int(staff.top))
    band_bottom = range(
        int(staff.bottom) + 1,
        min(gray.shape[0], int(staff.bottom) + reach),
    )
    # Staff lines are dark across the whole page and would look like beams.
    rows = [
        y
        for y in list(band_top) + list(band_bottom)
        if all(abs(y - line) >= 1 for line in staff.lines)
    ]
    for (index_a, a), (index_b, b) in zip(ordered, ordered[1:]):
        if b.x - a.x > staff.spacing * 5.5:
            continue
        start, end = int(a.x) + 4, int(b.x) - 4
        if end <= start:
            continue
        best = 0.0
        for y in rows:
            strip = gray[y, start:end]
            for threshold in (120, 160, 190, 220):
                fraction = float((strip < threshold).mean())
                if fraction > best:
                    best = fraction
        if best > 0.40:
            result.add(index_a)
            result.add(index_b)
    return result
