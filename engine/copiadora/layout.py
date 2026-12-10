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

import cv2
import numpy as np
from PIL import Image, ImageDraw

from . import preprocess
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


def _hough_line_ys(gray: np.ndarray, join: float = 2.0, min_length: float = 100.0) -> List[float]:
    """Group long near-horizontal image segments into candidate line heights."""
    edges = cv2.Canny(gray, 50, 150)
    lines = cv2.HoughLinesP(
        edges, 1, np.pi / 3600, threshold=50, minLineLength=60, maxLineGap=8
    )
    if lines is None:
        return []
    segments = []
    for x1, y1, x2, y2 in lines[:, 0]:
        dx, dy = x2 - x1, y2 - y1
        if abs(dx) < 60:
            continue
        angle = np.degrees(np.arctan2(dy, dx))
        if abs(angle) > 5:
            continue
        intercept = (y1 + y2) / 2.0 - np.tan(np.radians(angle)) * ((x1 + x2) / 2.0)
        segments.append((float(angle), float(intercept), float(abs(dx))))
    if not segments:
        return []
    skew = float(np.median([s[0] for s in segments]))
    segments = [s for s in segments if abs(s[0] - skew) < 1.2]
    segments.sort(key=lambda s: s[1])

    groups: List[dict] = []
    for angle, y, length in segments:
        if groups and y - groups[-1]["y"] <= join:
            group = groups[-1]
            group["y"] = (group["y"] * group["length"] + y * length) / (group["length"] + length)
            group["angle"] = (group["angle"] * group["length"] + angle * length) / (
                group["length"] + length
            )
            group["length"] += length
        else:
            groups.append({"y": y, "angle": angle, "length": length})
    return sorted(g["y"] for g in groups if g["length"] >= min_length)


def _refine_line(gray: np.ndarray, y: float) -> float:
    """Snap a Hough line height to the centre of the dark row cluster nearby."""
    low = max(0, int(y) - 5)
    high = min(gray.shape[0], int(y) + 6)
    counts = (gray[low:high] < 160).sum(axis=1)
    peak = counts.max()
    rows = [low + index for index, count in enumerate(counts) if count >= peak * 0.85]
    groups: List[List[int]] = []
    for row in rows:
        if groups and row <= groups[-1][-1] + 1:
            groups[-1].append(row)
        else:
            groups.append([row])
    if not groups:
        return y
    best = max(groups, key=lambda group: sum(counts[row - low] for row in group))
    return float(np.mean(best))


def detect_staves_robust(
    image: ImageSource,
    page: int = 0,
    scale: float = 3.0,
    deskew: bool = True,
) -> List[Staff]:
    """Detect staves from Hough line segments rather than whole-row projection.

    Works on short systems and mildly skewed scans where projection fails.
    Staff spacing is found by searching for five equally spaced candidate
    lines; duplicate detections of the same staff are merged.
    """
    rgb = render_page(image, page=page, scale=scale)
    gray = np.asarray(rgb.convert("L"))
    if deskew:
        gray = preprocess.deskew(gray)
    ys = _hough_line_ys(gray)
    if len(ys) < 5:
        return []

    best: List[List[float]] = []
    for spacing in np.arange(10.0, 26.5, 0.5):
        candidates: List[List[float]] = []
        for y in ys:
            staff = []
            for step in range(5):
                matches = [candidate for candidate in ys if abs(candidate - (y + step * spacing)) < 1.8]
                if not matches:
                    break
                staff.append(matches[0])
            if len(staff) == 5:
                candidates.append(staff)
        candidates.sort(key=lambda staff: float(np.mean(staff)))
        accepted: List[List[float]] = []
        for candidate in candidates:
            if any(
                abs(value - other) < spacing * 0.55
                for previous in accepted
                for value in candidate
                for other in previous
            ):
                continue
            accepted.append(candidate)
        if len(accepted) > len(best):
            best = accepted

    refined = [[_refine_line(gray, y) for y in lines] for lines in best]
    return [Staff(index=index, lines=lines) for index, lines in enumerate(refined)]


def group_systems(staves: List[Staff]) -> List[List[int]]:
    """Group staff indices into systems by vertical proximity.

    Staves in one system are separated by less than about seven staff spaces;
    systems are farther apart. This is a heuristic and is exposed as opt-in.
    """
    if not staves:
        return []
    systems: List[List[int]] = [[0]]
    for index in range(1, len(staves)):
        previous = staves[index - 1]
        gap = staves[index].top - previous.bottom
        threshold = max(previous.spacing, staves[index].spacing) * 7.0
        if gap <= threshold:
            systems[-1].append(index)
        else:
            systems.append([index])
    return systems


def annotate(image: ImageSource, staves: List[Staff], path: str, page: int = 0, scale: float = 3.0) -> None:
    """Draw detected staff lines in red over the page, for inspection."""
    rgb = render_page(image, page=page, scale=scale).copy()
    draw = ImageDraw.Draw(rgb)
    width = rgb.width
    for staff in staves:
        for y in staff.lines:
            draw.line((0, int(y), width, int(y)), fill=(220, 20, 40), width=2)
    rgb.save(path)
