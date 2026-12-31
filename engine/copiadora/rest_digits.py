"""Read printed multi-bar rest numbers from scans.

The digit shapes are templates rendered from the openly licensed Leland
music font (SIL OFL 1.1; see docs/third-party/LELAND-OFL.txt), so no OCR
dependency is needed. Numbers that cannot be read confidently are not
guessed: they are reported for the user to fix.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

CONFIDENCE = 0.85
MARGIN = 0.06
SIZE = (24, 30)
_TEMPLATES: Optional[Dict[str, List[np.ndarray]]] = None


def _templates() -> Dict[str, List[np.ndarray]]:
    global _TEMPLATES
    if _TEMPLATES is None:
        _TEMPLATES = {}
        for path in sorted((Path(__file__).parent / "fonts").glob("leland_digit_*.png")):
            digit = path.stem.split("_")[-2]
            mask = (np.asarray(Image.open(path).convert("L")) > 127).astype(np.uint8)
            _TEMPLATES.setdefault(digit, []).append(mask)
    return _TEMPLATES


def _holes(mask: np.ndarray) -> list:
    """(height, size) of each enclosed hole, as fractions of the digit's height."""
    padded = np.pad((mask == 0).astype(np.uint8), 1, constant_values=1)
    count, _, stats, middles = cv2.connectedComponentsWithStats(padded, 4)
    smallest, tall = 0.03 * mask.size, float(mask.shape[0])
    return sorted(
        (middles[i][1] / tall, stats[i, cv2.CC_STAT_HEIGHT] / tall)
        for i in range(2, count)
        if stats[i, cv2.CC_STAT_AREA] >= smallest
    )


def _same_holes(a: np.ndarray, b: np.ndarray) -> bool:
    first, second = _holes(a), _holes(b)
    return len(first) == len(second) and all(
        abs(y - v) <= 0.12 and abs(h - w) <= 0.2 for (y, h), (v, w) in zip(first, second)
    )


def _match(component: np.ndarray, templates: Dict[str, List[np.ndarray]]) -> Tuple[Optional[str], float, float]:
    comp = cv2.resize(component.astype(np.uint8), SIZE, interpolation=cv2.INTER_AREA).astype(np.float32)
    norm = float(np.sqrt((comp * comp).sum())) + 1e-6
    scores = []
    for digit, masks in templates.items():
        best = -1.0
        for mask in masks:
            tmpl = cv2.resize(mask.astype(np.uint8), SIZE, interpolation=cv2.INTER_AREA).astype(np.float32)
            tnorm = float(np.sqrt((tmpl * tmpl).sum())) + 1e-6
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    shifted = cv2.warpAffine(tmpl, np.float32([[1, 0, dx], [0, 1, dy]]), SIZE, borderValue=0)
                    value = float((comp * shifted).sum()) / (norm * tnorm + 1e-6)
                    best = max(best, value)
        scores.append((best, digit))
    scores.sort(reverse=True)
    first, second = scores[0], scores[1] if len(scores) > 1 else (0.0, "")
    if first[0] < CONFIDENCE:
        return None, first[0], first[0] - second[0]
    if first[0] - second[0] < MARGIN:
        # Look-alikes (0, 6, 8, 9) differ in their enclosed holes. Accept the
        # best match only if it alone has as many holes as the mark.
        rivals = [digit for score, digit in scores if first[0] - score < MARGIN]
        alike = [digit for digit in rivals if _same_holes(component, templates[digit][-1])]
        if alike != [first[1]]:
            return None, first[0], first[0] - second[0]
    return first[1], first[0], first[0] - second[0]


LEVELS = (0.35, 0.5, 0.65)  # where ink ends, between print (0) and paper (1)


def _ink(crop: np.ndarray, level: float = 0.5) -> np.ndarray:
    """Binarise against this crop's own paper and print, so faded pages work."""
    paper, print_ = np.percentile(crop, 95), np.percentile(crop, 1)
    if paper - print_ < 60:  # nothing printed here
        return np.zeros(crop.shape, np.uint8)
    return (crop < print_ + level * (paper - print_)).astype(np.uint8)


def find_rest_bars(gray: np.ndarray, staff, known: List[List[float]]) -> List[List[float]]:
    """Multi-rest bars the detector missed: a long thick stroke on the middle line.

    A box is returned only when a number above it reads as two or more, so a
    flat beam in the same place is not taken for a rest.
    """
    sp = float(staff.spacing)
    middle = (staff.top + staff.bottom) / 2.0
    first, last = max(0, int(middle - sp)), min(gray.shape[0], int(middle + sp))
    thick = cv2.morphologyEx(
        _ink(gray[first:last]),
        cv2.MORPH_OPEN,
        np.ones((max(3, int(sp * 0.4)), int(sp * 3)), np.uint8),
    )
    _, _, stats, _ = cv2.connectedComponentsWithStats(thick, 8)
    found = []
    for x, _y, w, h, _area in stats[1:]:
        if h > sp * 1.2 or any(box[0] < x + w and x < box[2] for box in known):
            continue
        box = [float(x), middle - sp, float(x + w), middle + sp]
        if (read_rest_number(gray, box, sp)[0] or 0) > 1:
            found.append(box)
    return found


def read_rest_number(gray: np.ndarray, box: List[float], spacing: float) -> Tuple[Optional[int], float]:
    """Return (count, confidence) for a multiRest box, or (None, confidence).

    Faded and heavy print suit different ink levels, so several are tried and
    any disagreement between successful readings is treated as unreadable.
    """
    results = [_read_at(gray, box, spacing, level) for level in LEVELS]
    counts = {count for count, _ in results if count is not None}
    if len(counts) != 1:
        return None, max(confidence for _, confidence in results)
    return counts.pop(), max(c for count, c in results if count is not None)


def _read_at(gray: np.ndarray, box: List[float], spacing: float, level: float) -> Tuple[Optional[int], float]:
    templates = _templates()
    if not templates:
        return None, 0.0
    x0, y0, x1, y1 = [int(round(value)) for value in box]
    by0, by1 = max(0, y1 - int(spacing * 7.5)), max(0, y1 - int(spacing * 2.0))
    crop = gray[by0:by1, max(0, x0) : x1]
    if crop.size == 0:
        return None, 0.0
    ink = _ink(crop, level)
    _, _, stats, _ = cv2.connectedComponentsWithStats(ink, 8)
    components = []
    for stat in stats[1:]:
        x, y, w, h, area = [int(value) for value in stat]
        inside = y >= 2 and y + h <= by1 - by0 - 2
        if inside and 1.3 * spacing <= h <= 2.7 * spacing and 2.2 * spacing < w:
            if w >= 4 * spacing:
                return None, 0.0  # three run together: not worth guessing
            # Two digits joined by blur: cut at the thinnest column.
            mask = ink[y : y + h, x : x + w]
            low, high = int(w * 0.35), int(w * 0.65)
            cut = low + int(mask.sum(axis=0)[low:high].argmin())
            for offset, piece in ((0, mask[:, :cut]), (cut + 1, mask[:, cut + 1 :])):
                rows, columns = np.nonzero(piece)
                components.append(
                    (x + offset, piece[rows.min() : rows.max() + 1, columns.min() : columns.max() + 1])
                )
            continue
        # Limits scale with the staff, so any scan or photo resolution works.
        if (
            1.3 * spacing <= h <= 2.7 * spacing
            and 0.5 * spacing <= w <= 2.2 * spacing
            and area >= 0.45 * spacing * spacing
        ) and y >= 2 and y + h <= by1 - by0 - 2:
            components.append((x, ink[y : y + h, x : x + w]))
    components.sort(key=lambda item: item[0])
    if not 1 <= len(components) <= 4:
        return None, 0.0
    # Keep one baseline of full-height digits; smaller marks from dynamics or
    # the previous system must not be mixed into the number.
    tallest = max(component.shape[0] for _, component in components)
    main = [(x, c) for x, c in components if c.shape[0] >= tallest - max(4, 0.25 * spacing)]
    baseline_y = [int(round(np.nonzero(c)[0].min())) for _, c in main]
    keep_y = int(np.median(baseline_y))
    components = [(x, c) for x, c in main if abs(int(np.nonzero(c)[0].min()) - keep_y) <= max(4, 0.25 * spacing)]
    if not 1 <= len(components) <= 3:
        return None, 0.0
    digits, confidences = [], []
    for _, component in components:
        digit, confidence, _ = _match(component, templates)
        if digit is None:
            return None, confidence
        digits.append(digit)
        confidences.append(confidence)
    return int("".join(digits)), float(min(confidences))


def read_multi_rests(
    gray: np.ndarray, detections: list, spacing: float
) -> Tuple[List[Tuple[List[float], int, float]], List[List[float]]]:
    """Split detector multiRest boxes into confidently read and unreadable ones."""
    read, unreadable = [], []
    for item in detections:
        if item.cls != "multiRest":
            continue
        count, confidence = read_rest_number(gray, item.xyxy, spacing)
        if count and count > 1:
            read.append((item.xyxy, count, confidence))
        elif count is None:
            unreadable.append(item.xyxy)
    return read, unreadable
