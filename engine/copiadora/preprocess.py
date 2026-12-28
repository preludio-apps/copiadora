"""Page preprocessing: skew estimation and correction.

Skew is measured from long near-horizontal image segments, then removed with a
small rotation. This is deliberately conservative: the original page is kept by
the caller, and an angle outside ``max_degrees`` is rejected rather than
"corrected" aggressively.
"""

from __future__ import annotations

from statistics import median
from typing import Optional

import cv2
import numpy as np


def estimate_skew(gray: np.ndarray, max_degrees: float = 4.0) -> float:
    """Estimate page skew in degrees from long horizontal image segments."""
    edges = cv2.Canny(gray, 50, 150)
    lines = cv2.HoughLinesP(
        edges, 1, np.pi / 3600, threshold=50, minLineLength=60, maxLineGap=8
    )
    if lines is None:
        return 0.0
    angles = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        dx = x2 - x1
        if abs(dx) < 60:
            continue
        angle = np.degrees(np.arctan2(y2 - y1, dx))
        if abs(angle) <= max_degrees:
            angles.append(float(angle))
    return median(angles) if angles else 0.0


def deskew(gray: np.ndarray, angle: Optional[float] = None, max_degrees: float = 4.0) -> np.ndarray:
    """Rotate the page to level the staff lines.

    ``angle=None`` estimates it. Missing pixels are filled with white so that
    later thresholding does not see the rotated corners as ink.
    """
    if angle is None:
        angle = estimate_skew(gray, max_degrees)
    if abs(angle) < 0.05:
        return gray
    height, width = gray.shape[:2]
    centre = (width / 2.0, height / 2.0)
    matrix = cv2.getRotationMatrix2D(centre, angle, 1.0)
    return cv2.warpAffine(
        gray, matrix, (width, height), flags=cv2.INTER_LINEAR, borderValue=255
    )


def level_page(gray: np.ndarray, min_degrees: float = 0.2, max_degrees: float = 4.0) -> np.ndarray:
    """Remove a sub-degree tilt that :func:`estimate_skew` cannot resolve.

    Used by whole-document recognition only. Long horizontal ink is projected
    along a range of slopes; the sharpest row profile gives the tilt. Pages
    tilted less than ``min_degrees`` are returned untouched.
    """
    ink = (gray < 160).astype(np.uint8)
    ys, xs = np.nonzero(cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, 25), np.uint8)))
    if ys.size == 0:
        return gray

    def sharpness(angle: float) -> float:
        rows = np.rint(ys - xs * np.tan(np.radians(angle))).astype(int)
        counts = np.bincount(rows - rows.min()).astype(float)
        return float(np.dot(counts, counts))

    coarse = max(np.arange(-max_degrees, max_degrees + 0.01, 0.2), key=sharpness)
    angle = float(max(np.arange(coarse - 0.2, coarse + 0.201, 0.02), key=sharpness))
    return deskew(gray, angle) if abs(angle) >= min_degrees else gray


def normalize_background(gray: np.ndarray, kernel: int = 101) -> np.ndarray:
    """Flatten uneven illumination by dividing by a blurred background.

    Use only on scans. On clean digital scores it can erase thin staff lines.
    """
    background = cv2.GaussianBlur(gray, (kernel | 1, kernel | 1), 0)
    background = np.maximum(background, 32)
    normalized = np.clip(gray.astype(np.float32) / background * 220.0, 0, 255)
    return normalized.astype(np.uint8)


def deskew_warp(gray: np.ndarray, band: float = 900.0, step: float = 450.0,
                max_slope: float = 0.03) -> np.ndarray:
    """Level locally warped scans with a smooth, y-dependent vertical shear.

    A photocopy can be tilted differently on different parts of the same page,
    so a single rotation cannot level every staff. Estimate the best small
    slope per horizontal band and blend between them.
    """
    height, width = gray.shape[:2]
    factor = min(1.0, 1000.0 / width)
    small = cv2.resize(gray, (int(width * factor), int(height * factor)), interpolation=cv2.INTER_AREA)
    sh, sw = small.shape[:2]
    band_h = band * factor
    step_h = step * factor
    slopes = np.linspace(-max_slope, max_slope, 25)
    xs = np.arange(sw, dtype=np.float32)[None, :] - sw / 2.0
    map_x = np.broadcast_to(np.arange(sw, dtype=np.float32), (1, sw))
    centres = list(range(int(band_h / 2), sh, max(1, int(step_h))))
    if not centres:
        return gray
    kernel = np.ones((1, max(15, int(40 * factor))), np.uint8)
    ink = cv2.morphologyEx((small < 190).astype(np.uint8), cv2.MORPH_OPEN, kernel).astype(np.float32)
    estimates: List[Tuple[float, float]] = []
    for centre in centres:
        y0, y1 = max(0, int(centre - band_h / 2)), min(sh, int(centre + band_h / 2))
        if y1 - y0 < 60:
            continue
        crop = ink[y0:y1]
        map_x_crop = np.ascontiguousarray(np.broadcast_to(map_x, crop.shape))

        def sharpness(slope: float) -> float:
            rows = np.arange(y1 - y0, dtype=np.float32)[:, None] - np.float32(slope) * xs
            sheared = cv2.remap(crop, map_x_crop, rows, cv2.INTER_NEAREST,
                                borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            counts = (sheared > 0).sum(axis=1).astype(float)
            return float(np.dot(counts, counts))

        estimates.append((centre / factor, max(slopes, key=sharpness)))
    if len(estimates) < 2:
        return gray
    values = [value for _, value in estimates]
    if max(values) - min(values) < 0.005:  # a flat page needs no local warp
        return gray
    positions = np.array([p for p, _ in estimates], dtype=float)
    values = np.array(values, dtype=float)
    rows_y = np.arange(height, dtype=float)
    slopes_y = np.interp(rows_y, np.concatenate(([0.0], positions, [float(height)])),
                         np.concatenate(([values[0]], values, [values[-1]])))
    window = max(3, int(step * 2) | 1)
    slopes_y = cv2.blur(slopes_y.astype(np.float32).reshape(-1, 1), (1, window)).ravel()
    xs_full = np.arange(width, dtype=np.float32)[None, :] - width / 2.0
    src_y = rows_y[:, None].astype(np.float32) - slopes_y[:, None] * xs_full
    map_x_full = np.ascontiguousarray(np.broadcast_to(np.arange(width, dtype=np.float32), src_y.shape))
    return cv2.remap(gray, map_x_full, src_y, cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_CONSTANT, borderValue=255)
