"""Find printed 8va lines (an "8", a dashed line and a closing hook).

The detector has no class for them in practice, so they are read from the image.
Only a line that ends in a downward hook on the same system is accepted, so a
dashed "cresc." is not mistaken for one. A line continuing onto the next system
is not recognised.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np

MIN_DASHES = 10


def _runs(row: np.ndarray) -> np.ndarray:
    edges = np.flatnonzero(np.diff(np.concatenate(([0], row.astype(np.int8), [0]))))
    return edges.reshape(-1, 2)


def find_ottava(gray: np.ndarray, top: float, spacing: float) -> List[Tuple[float, float]]:
    """(start_x, end_x) of each 8va line above the staff starting at ``top``."""
    first, last = max(0, int(top - 9 * spacing)), max(0, int(top - spacing))
    ink = gray[first : int(top) + 1] < 160
    found: List[Tuple[float, float]] = []
    for y in range(last - first):
        chain: list = []
        for start, end in list(_runs(ink[y])) + [(10**9, 10**9)]:
            dash = 2 <= end - start <= spacing * 1.2
            if dash and (not chain or 1 <= start - chain[-1][1] <= spacing):
                chain.append((start, end))
                continue
            span = _accept(ink, y, chain, spacing) if len(chain) >= MIN_DASHES else None
            if span and not any(abs(span[1] - other[1]) <= spacing for other in found):
                found.append(span)
            chain = [(start, end)] if dash else []
    return found


def _accept(ink: np.ndarray, y: int, chain: list, spacing: float) -> Optional[Tuple[float, float]]:
    # The "8" shares some rows with the line: drop leading runs unlike a dash.
    length = float(np.median([b - a for a, b in chain]))
    gap = float(np.median([n[0] - p[1] for p, n in zip(chain, chain[1:])]))
    while len(chain) > MIN_DASHES and (
        chain[0][1] - chain[0][0] > length * 1.5 or chain[1][0] - chain[0][1] > gap * 1.5 + 2
    ):
        chain = chain[1:]
    start, end = chain[0][0], chain[-1][1]
    # Dashes are regular and thin; rows cut through lyrics or text are neither.
    lengths = np.array([b - a for a, b in chain])
    gaps = np.array([n[0] - p[1] for p, n in zip(chain, chain[1:])])
    for values in (lengths, gaps):
        if (np.abs(values - np.median(values)) <= 2).mean() < 0.85:
            return None
    reach = max(3, int(spacing * 0.4))
    for row in (y - reach, y + reach):
        if 0 <= row < ink.shape[0] and ink[row, start:end - 4].mean() > 0.15:
            return None
    # The hook: ink going down from the right-hand end of the line.
    hook = ink[y + 2 : y + 2 + int(spacing), max(0, end - 4) : end + 3]
    if not hook.size or hook.any(axis=1).mean() < 0.4:
        return None
    # The "8": a tall mark just before the first dash.
    left = max(0, start - int(spacing * 3))
    mark = ink[max(0, y - int(spacing)) : y + int(spacing), left : max(left, start - 1)]
    rows, columns = np.nonzero(mark)
    if rows.size == 0 or rows.max() - rows.min() < spacing * 0.8:
        return None
    return float(left + columns.min()), float(end)
