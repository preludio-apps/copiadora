"""Training samples for the duration model, taken from digital pages.

The vector reader knows the exact duration of every notehead on a digital
page. Rendering that page at several resolutions and degradations gives
labelled windows that look like scans.
"""

from __future__ import annotations

from typing import List, Tuple

import numpy as np

from .duration_model import CLASS_OF, features

HEAD_CENTRE = 0.6


def samples_from_page(path: str, page: int, fifths: int, dpis=(150, 200, 300), blurs=(0.0, 1.0), noises=(0.0, 10.0), seed: int = 0):
    import pypdfium2 as pdfium
    from PIL import Image, ImageFilter

    from .vector_pdf import _glyphs_and_curves, _page_parts, _staves

    labelled = []
    for part in _page_parts(path, page, fifths):
        for measure in part.measures:
            for note in measure.notes:
                if note.pitch == "REST" or note.dot or note.source_box is None:
                    continue
                if round(note.quarters, 3) in CLASS_OF:
                    labelled.append((note.source_box[0], note.source_box[1], CLASS_OF[round(note.quarters, 3)]))
    if not labelled:
        return np.zeros((0, 960), np.float32), np.zeros(0, np.int64)

    _, curves = _glyphs_and_curves(path, page)
    staves = _staves(curves)
    space_pt = float(np.median([staff.space for staff in staves])) if staves else 4.95

    doc = pdfium.PdfDocument(path)
    page_height = doc[page].get_height()
    rng = np.random.default_rng(seed)
    X: List[np.ndarray] = []
    y: List[int] = []
    for dpi in dpis:
        scale = dpi / 72.0
        base = doc[page].render(scale=scale).to_pil().convert("L")
        for blur in blurs:
            for noise in noises:
                img = base.filter(ImageFilter.GaussianBlur(blur)) if blur else base
                arr = np.asarray(img).astype(np.float32)
                if noise:
                    arr = arr + rng.normal(0, noise, arr.shape)
                gray = np.clip(arr, 0, 255).astype(np.uint8)
                for x, yv, label in labelled:
                    jitter = rng.uniform(-0.25, 0.25) * space_pt
                    cx = (x + HEAD_CENTRE * space_pt + jitter) * scale
                    cy = (page_height - yv) * scale
                    X.append(features(gray, cx, cy, space_pt * scale))
                    y.append(label)
    return np.stack(X).astype(np.float32), np.asarray(y, dtype=np.int64)


def build(pages: List[Tuple[str, int, int]]):
    Xs, ys = [], []
    for path, page, fifths in pages:
        X, y = samples_from_page(path, page, fifths)
        Xs.append(X)
        ys.append(y)
    return np.concatenate(Xs), np.concatenate(ys)
