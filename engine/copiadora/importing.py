"""Document import: PDF page rasterisation and image loading.

Uses pypdfium2 (Apache-2.0 / BSD components) and Pillow (HPND). Both are
recorded in ``DEPENDENCIES.md``. No MuseScore, macOS framework or network call
is involved.
"""

from __future__ import annotations

from pathlib import Path
from typing import Union

import numpy as np
from PIL import Image

PathLike = Union[str, Path]
ImageSource = Union[str, Path, Image.Image, np.ndarray]


def is_pdf(path: PathLike) -> bool:
    return str(path).lower().endswith(".pdf")


def page_count(path: PathLike) -> int:
    """Number of pages in a PDF (1 for image files)."""
    if not is_pdf(path):
        return 1
    import pypdfium2 as pdfium

    with pdfium.PdfDocument(str(path)) as pdf:
        return len(pdf)


def render_page(path: PathLike, page: int = 0, scale: float = 3.0) -> Image.Image:
    """Render a PDF page (or open an image) as an RGB image.

    ``page`` is zero-based. ``scale=3`` gives roughly 216 DPI for a typical
    letter/A4 page, enough to keep thin staff lines intact.
    """
    if isinstance(path, Image.Image):
        return path.convert("RGB")
    if isinstance(path, np.ndarray):
        return Image.fromarray(path).convert("RGB")
    if is_pdf(path):
        import pypdfium2 as pdfium

        with pdfium.PdfDocument(str(path)) as pdf:
            if not 0 <= page < len(pdf):
                raise IndexError("page %d out of range (document has %d pages)" % (page, len(pdf)))
            return pdf[page].render(scale=scale).to_pil().convert("RGB")
    return Image.open(path).convert("RGB")
