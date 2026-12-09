"""Staff-line detection — the first measurable recognition stage.

This is intentionally a projection-based detector, not a learned model. It is
testable, explainable, and works on clean printed scores. On degraded scans it
is expected to fail; those failures are exactly what the benchmark records.

The output is staff geometry only. It does not decide pitch, notes or rhythm.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median
from typing import List

import numpy as np
from PIL import Image, ImageDraw

from .importing import ImageSource, render_page


@dataclass
class Staff:
    """Five staff lines, top to bottom, in source-image pixels."""

    index: int
    lines: List[float]

    @property
    def top(self) -> float:
        return self.lines[0]

    @property
    def bottom(self) -> float:
        return self.lines[-1]

    @property
    def spacing(self) -> float:
        """Distance between adjacent lines (one diatonic step = half of this)."""
        return float(median([b - a for a, b in zip(self.lines, self.lines[1:])]))

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "lines": [round(y, 2) for y in self.lines],
            "top": round(self.top, 2),
            "bottom": round(self.bottom, 2),
            "spacing": round(self.spacing, 2),
        }


def _line_rows(gray: np.ndarray, threshold: int, coverage: float) -> List[float]:
    """Rows that look like a horizontal staff line, collapsed into centres."""
    dark = gray < threshold
    width = gray.shape[1]
    if width == 0:
        return []
    counts = dark.sum(axis=1)
    rows = np.flatnonzero(counts >= width * coverage)
    if rows.size == 0:
        return []

    groups: List[List[int]] = []
    for row in rows:
        row = int(row)
        if groups and row <= groups[-1][-1] + 1:
            groups[-1].append(row)
        else:
            groups.append([row])
    return [float(np.mean(group)) for group in groups]


def detect_staves(
    image: ImageSource,
    page: int = 0,
    scale: float = 3.0,
    threshold: int = 160,
    coverage: float = 0.5,
) -> List[Staff]:
    """Find staves in a rendered page.

    ``coverage`` is the fraction of the page width that must be dark for a row
    to count as a staff line. Lower it for scores with short systems that do
    not span the full page.
    """
    rgb = render_page(image, page=page, scale=scale)
    gray = np.asarray(rgb.convert("L"))
    lines = _line_rows(gray, threshold, coverage)
    if len(lines) < 5:
        return []

    gaps = [b - a for a, b in zip(lines, lines[1:])]
    typical = min(g for g in gaps if g > 0)
    split_at = typical * 2.5

    groups: List[List[float]] = []
    # gap[i] is the distance from lines[i] to lines[i + 1]; a new group starts
    # when the gap *before* a line is large, not the gap after it.
    for line, gap in zip(lines, [0] + gaps):
        if not groups or gap > split_at:
            groups.append([line])
        else:
            groups[-1].append(line)

    staves: List[Staff] = []
    for group in groups:
        # A group may hold more than one staff if two staves are unusually
        # close together; every five consecutive lines make one staff.
        for start in range(0, len(group) - 4, 5):
            candidate = group[start : start + 5]
            if all(0 < b - a <= split_at for a, b in zip(candidate, candidate[1:])):
                staves.append(Staff(index=len(staves), lines=candidate))
    return staves


def annotate(image: ImageSource, staves: List[Staff], path: str, page: int = 0, scale: float = 3.0) -> None:
    """Draw detected staff lines in red over the page, for inspection."""
    rgb = render_page(image, page=page, scale=scale).copy()
    draw = ImageDraw.Draw(rgb)
    width = rgb.width
    for staff in staves:
        for y in staff.lines:
            draw.line((0, int(y), width, int(y)), fill=(220, 20, 40), width=2)
    rgb.save(path)
