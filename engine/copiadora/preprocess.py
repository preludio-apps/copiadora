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


def normalize_background(gray: np.ndarray, kernel: int = 101) -> np.ndarray:
    """Flatten uneven illumination by dividing by a blurred background.

    Use only on scans. On clean digital scores it can erase thin staff lines.
    """
    background = cv2.GaussianBlur(gray, (kernel | 1, kernel | 1), 0)
    background = np.maximum(background, 32)
    normalized = np.clip(gray.astype(np.float32) / background * 220.0, 0, 255)
    return normalized.astype(np.uint8)
