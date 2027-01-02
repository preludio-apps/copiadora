"""Staff-line detection — the first measurable recognition stage.

This is intentionally a projection-based detector, not a learned model. It is
testable, explainable, and works on clean printed scores. On degraded scans it
is expected to fail; those failures are exactly what the benchmark records.

The output is staff geometry only. It does not decide pitch, notes or rhythm.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from statistics import median
from typing import List, Optional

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
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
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


def _linked(gray: np.ndarray, upper: Staff, lower: Staff) -> bool:
    """True when a drawn line (system barline) runs from one staff to the next.

    The outer 3% of the page is ignored: photocopy and scanner borders there
    would otherwise join every staff.
    """
    edge = int(gray.shape[1] * 0.03)
    gap = gray[int(upper.bottom) + 2 : int(lower.top) - 2, edge : gray.shape[1] - edge]
    if gap.shape[0] < upper.spacing:
        return False
    ink = (gap < 160).astype(np.uint8)
    ink = cv2.dilate(ink, np.ones((1, 5), np.uint8))  # tolerate a slight tilt
    return bool((ink.mean(axis=0) >= 0.95).any())


def group_systems(staves: List[Staff], gray: Optional[np.ndarray] = None) -> List[List[int]]:
    """Group staff indices into systems by vertical proximity.

    Staves in one system are separated by less than about seven staff spaces;
    systems are farther apart. With the page image, staves joined by a drawn
    line are grouped too, however far apart they are.
    """
    if not staves:
        return []
    systems: List[List[int]] = [[0]]
    for index in range(1, len(staves)):
        previous = staves[index - 1]
        gap = staves[index].top - previous.bottom
        threshold = max(previous.spacing, staves[index].spacing) * 7.0
        if gap <= threshold or (gray is not None and _linked(gray, previous, staves[index])):
            systems[-1].append(index)
        else:
            systems.append([index])
    sizes = [len(system) for system in systems if len(system) > 1]
    typical = Counter(sizes).most_common(1)[0][0] if sizes else 0
    merged: List[List[int]] = []
    for system in systems:
        if merged and len(merged[-1]) < typical and len(system) < typical and len(merged[-1]) + len(system) <= typical:
            merged[-1].extend(system)
        else:
            merged.append(system)
    return merged


def annotate(image: ImageSource, staves: List[Staff], path: str, page: int = 0, scale: float = 3.0) -> None:
    """Draw detected staff lines in red over the page, for inspection."""
    rgb = render_page(image, page=page, scale=scale).copy()
    draw = ImageDraw.Draw(rgb)
    width = rgb.width
    for staff in staves:
        for y in staff.lines:
            draw.line((0, int(y), width, int(y)), fill=(220, 20, 40), width=2)
    rgb.save(path)


def detect_staves_scan(
    image: ImageSource,
    page: int = 0,
    scale: float = 3.0,
    min_run: int = 40,
    relative: float = 0.3,
) -> List[Staff]:
    """Scan-tolerant detector: adaptive binarisation + long-horizontal-run filter.

    Local thresholding copes with uneven ink; the morphological opening keeps
    only horizontal runs of at least ``min_run`` px, so text, stems and
    handwriting drop out before staff lines are grouped.
    """
    rgb = render_page(image, page=page, scale=scale)
    gray = preprocess.deskew(np.asarray(rgb.convert("L")))
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 61, 12
    )

    def pass_(run: int, level: float) -> List[Staff]:
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (run, 1))
        lines = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
        return staves_from_profile(
            np.where(lines > 0, 0, 255).astype(np.uint8), 170, level, local=True
        )

    # Extra passes rescue single staves: a stricter level separates a line that
    # ran into a slur or text; longer runs suppress noise around a faint staff.
    return _add_missed(pass_(min_run, relative), [pass_(min_run, 0.45), pass_(150, relative)])


def _add_missed(staves: List[Staff], others: List[List[Staff]]) -> List[Staff]:
    """Add staves from the other passes that fill a hole and match the spacing."""
    if not staves:
        return staves
    spacing = float(np.median([staff.spacing for staff in staves]))
    result = list(staves)
    for candidate in (staff for found in others for staff in found):
        clear = all(
            candidate.bottom < staff.top - spacing or candidate.top > staff.bottom + spacing
            for staff in result
        )
        if clear and abs(candidate.spacing - spacing) <= 0.08 * spacing:
            result.append(candidate)
    result.sort(key=lambda staff: staff.top)
    return [Staff(index=n, lines=staff.lines) for n, staff in enumerate(result)]


def detect_staves_profile(
    image: ImageSource,
    page: int = 0,
    scale: float = 3.0,
    threshold: int = 170,
    relative: float = 0.4,
) -> List[Staff]:
    """Row-profile detector with a page-relative threshold, after deskew.

    Staff-line rows are those whose dark count reaches ``relative`` times the
    page's strongest rows, so it adapts to short or unevenly inked systems.
    Five rows with near-equal spacing make a staff; spacing may vary a few
    percent, which a fixed-grid search cannot follow.
    """
    rgb = render_page(image, page=page, scale=scale)
    gray = preprocess.deskew(np.asarray(rgb.convert("L")))
    return staves_from_profile(gray, threshold, relative)


def staves_from_profile(
    gray: np.ndarray, threshold: int = 170, relative: float = 0.4, local: bool = False
) -> List[Staff]:
    """Profile detection on an already deskewed grayscale page."""
    counts = (gray < threshold).sum(axis=1).astype(float)
    top = float(np.percentile(counts, 99.5))
    if top <= 0:
        return []
    if local:
        half = 150
        padded = np.pad(counts, half, mode="edge")
        local_max = np.lib.stride_tricks.sliding_window_view(padded, 2 * half + 1).max(axis=1)
        reference = np.maximum(local_max, 0.1 * top)
        rows = np.flatnonzero((counts >= relative * reference) & (counts >= 0.08 * top))
    else:
        rows = np.flatnonzero(counts >= relative * top)
    groups: List[List[int]] = []
    for row in rows:
        if groups and row <= groups[-1][-1] + 1:
            groups[-1].append(int(row))
        else:
            groups.append([int(row)])
    ys = [float(np.average(g, weights=counts[g])) for g in groups]

    found = []
    for i in range(len(ys)):
        for j in range(i + 1, len(ys)):
            d = ys[j] - ys[i]
            if d < 6:
                continue
            if d > 60:
                break
            tol = max(1.8, 0.12 * d)
            lines, err = [ys[i], ys[j]], 0.0
            for k in range(2, 5):
                want = lines[-1] + d
                near = min(ys, key=lambda y: abs(y - want))
                if abs(near - want) > tol:
                    break
                err += abs(near - want)
                lines.append(near)
                d = (lines[-1] - lines[0]) / (len(lines) - 1)
            if len(lines) == 5:
                found.append((err, lines))
    found.sort(key=lambda item: item[0])
    chosen: List[List[float]] = []
    for _, lines in found:
        if all(lines[-1] < c[0] - 1 or lines[0] > c[-1] + 1 for c in chosen):
            chosen.append(lines)
    spacings = [np.median(np.diff(c)) for c in chosen]
    if spacings:
        med = float(np.median(spacings))
        chosen = [c for c, s in zip(chosen, spacings) if abs(s - med) <= 0.25 * med]
    chosen.sort(key=lambda c: c[0])
    return [Staff(index=n, lines=c) for n, c in enumerate(chosen)]
