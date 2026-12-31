"""Ink-provenance signal: printed vs likely pencilled marks.

This is a *flag*, not a decision. Printed music has a dark core of uniform ink;
pencil is lighter, patchier and has proportionally more mid-grey pixels. Because
scanned paper is itself grey, thresholds are taken relative to a ring of local
background around each detection instead of fixed grey levels.

The score is the grey fraction of detected ink, in [0, 1]. Higher means more
likely handwritten. Nothing here removes or reclassifies a note: the desktop
application must ask the user before including, ignoring or annotating flagged
material.
"""

from __future__ import annotations

from typing import List

import numpy as np

CORE_DROP = 100
GREY_DROP = 40
MIN_INK = 0.015
def _core_drop(gray: np.ndarray) -> float:
    """Scale the dark-core threshold to the page's ink contrast.

    Faded photocopies have a narrower dark-to-paper range, so a fixed drop
    would classify their printed ink as mid-grey pencil.
    """
    sample = gray[::8, ::8]
    paper = float(np.percentile(sample, 90))
    dark = float(np.percentile(sample, 0.5))
    return float(np.clip(0.45 * (paper - dark), 50.0, CORE_DROP))


def pencil_confidence(gray: np.ndarray, box: List[float], ring: int = 6) -> float:
    """Fraction of local ink that is mid-grey rather than dark core."""
    x1, y1, x2, y2 = [int(round(value)) for value in box]
    top, bottom = max(0, y1 - ring), min(gray.shape[0], y2 + ring)
    left, right = max(0, x1 - ring), min(gray.shape[1], x2 + ring)
    if bottom <= top or right <= left:
        return 0.0
    patch = gray[top:bottom, left:right].astype(np.float32)
    crop = gray[max(0, y1) : max(0, y2), max(0, x1) : max(0, x2)]
    if crop.size == 0:
        return 0.0

    border = np.concatenate(
        [
            patch[0].ravel(),
            patch[-1].ravel(),
            patch[:, 0].ravel(),
            patch[:, -1].ravel(),
        ]
    )
    background = float(np.median(border)) if border.size else 255.0
    core_drop = _core_drop(gray)
    core = float((crop < background - core_drop).mean())
    grey = float(
        ((crop >= background - core_drop) & (crop < background - GREY_DROP)).mean()
    )
    ink = core + grey
    if ink < MIN_INK:
        return 0.0
    return grey / ink


BLACK_DROP = 150
BLACK_FRACTION = 0.3


def is_solid_print(gray: np.ndarray, box: List[float], ring: int = 10) -> bool:
    """True when much of the box is near-black against the paper around it.

    A thin hollow notehead is mostly anti-aliased edge, so the grey fraction
    alone mistakes it for pencil. A staff line crossing a faint mark covers
    less than ``BLACK_FRACTION`` of the box, so it does not qualify.
    """
    x1, y1, x2, y2 = [max(0, int(round(value))) for value in box]
    crop = gray[y1:y2, x1:x2]
    if crop.size == 0:
        return False
    around = gray[max(0, y1 - ring) : y2 + ring, max(0, x1 - ring) : x2 + ring]
    paper = float(np.percentile(around, 90))
    return float((crop < paper - BLACK_DROP).mean()) >= BLACK_FRACTION
