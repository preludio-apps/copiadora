"""Bridge model detections into Copiadora's internal score model.

The ONNX detector supplies *where* notes are and their staff position. Durations
come from a locally calibrated filled/open test on each detected notehead; the
detector's own duration class is deliberately not trusted, because the evidence
model that resolves it has not been ported yet.

Beams and flags are not decoded, so filled notes are assumed to be quarters.
That limitation is explicit in the output and in `docs/DIAGNOSTICS.md`.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np

from .beams import beam_levels
from .ink import pencil_confidence
from .interpret import build_score
from .layout import Staff
from .model import Score
from .symbols import Detection, Note, pitch_from_position


def note_fill(gray: np.ndarray, box: List[float]) -> float:
    """Dark fraction inside a detected notehead box, ignoring its border."""
    x1, y1, x2, y2 = [int(round(value)) for value in box]
    width, height = x2 - x1, y2 - y1
    if width < 6 or height < 6:
        return 0.0
    inset_x, inset_y = width // 8, height // 8
    crop = gray[y1 + inset_y : y2 - inset_y, x1 + inset_x : x2 - inset_x]
    if crop.size == 0:
        return 0.0
    return float((crop < 160).mean())


def _otsu(values: List[float]) -> float:
    if len(values) < 4:
        return 0.62
    values = np.asarray(values, dtype=float)
    low, high = values.min(), values.max()
    if high - low < 1e-6:
        return float(low)
    candidates = np.linspace(low, high, 101)
    best, threshold = -1.0, float((low + high) / 2)
    for candidate in candidates:
        left, right = values[values <= candidate], values[values > candidate]
        if left.size == 0 or right.size == 0:
            continue
        variance = left.size * right.size * (left.mean() - right.mean()) ** 2
        if variance > best:
            best, threshold = variance, float(candidate)
    return threshold


def to_detections(
    detections: list,
    staves: List[Staff],
    gray: np.ndarray,
    clef: str = "G",
    fifths: int = 0,
    min_x_fraction: float = 0.15,
    use_beams: bool = True,
    include_rests: bool = False,
) -> List[Detection]:
    """Convert detector records into per-staff ``Detection`` objects."""
    fills: Dict[int, float] = {id(item): note_fill(gray, item.xyxy) for item in detections}
    note_fills = [fills[id(item)] for item in detections if item.cls.startswith("note_")]
    threshold = _otsu(note_fills)

    results: List[Detection] = []
    for staff in staves:
        notes: List[Note] = []
        items: list = []
        bars: List[float] = []
        for item in detections:
            cx = (item.xyxy[0] + item.xyxy[2]) / 2.0
            cy = (item.xyxy[1] + item.xyxy[3]) / 2.0
            if cx < gray.shape[1] * min_x_fraction:
                continue
            # Ledger-line notes can sit well outside the five staff lines.
            ledger = staff.spacing * 2.5
            if not (staff.top - ledger <= cy <= staff.bottom + ledger):
                continue
            if item.cls.startswith("note_"):
                position = item.attrs.get("staff_position")
                if position in (None, "<na>"):
                    continue
                filled = fills[id(item)] > threshold
                stem = item.attrs.get("stem_dir", "<na>")
                if filled:
                    quarters, note_type = 1.0, "quarter"
                elif stem == "<na>":
                    quarters, note_type = 4.0, "whole"
                else:
                    quarters, note_type = 2.0, "half"
                notes.append(
                    Note(
                        x=cx,
                        y=cy,
                        pitch=pitch_from_position(position, clef, fifths),
                        quarters=quarters,
                        note_type=note_type,
                        filled=filled,
                        has_stem=stem != "<na>",
                        confidence=float(item.conf),
                        pencil_confidence=pencil_confidence(gray, item.xyxy),
                        source_box=[float(value) for value in item.xyxy],
                    )
                )
                items.append(item)
            elif include_rests and (item.cls.startswith("rest_") or item.cls.startswith("mRest_")):
                # Rest duration classes are noisy; the interpretation layer
                # assigns exact durations from the remaining measure length.
                notes.append(
                    Note(
                        x=cx,
                        y=cy,
                        pitch="REST",
                        quarters=0.0,
                        note_type="quarter",
                        filled=False,
                        has_stem=False,
                        confidence=float(item.conf),
                        source_box=[float(value) for value in item.xyxy],
                    )
                )
                items.append(item)
            elif item.cls.startswith("barLine"):
                # Real barlines are tall and narrow; the detector also emits
                # short, wide "single" marks that are beams or rests.
                height = item.xyxy[3] - item.xyxy[1]
                width = item.xyxy[2] - item.xyxy[0]
                if height >= staff.spacing * 3.5 and width <= staff.spacing * 1.2:
                    bars.append(cx)

        if use_beams:
            note_indices = [i for i, note in enumerate(notes) if note.pitch != "REST"]
            detected = beam_levels(gray, [notes[i] for i in note_indices], staff)
            levels = {
                note_indices[index]: level for index, level in detected.items()
            }
            for index, note in enumerate(notes):
                level = levels.get(index, 0)
                if note.filled and level:
                    note.quarters = {1: 0.5, 2: 0.25, 3: 0.125}[level]
                    note.note_type = {1: "eighth", 2: "16th", 3: "32nd"}[level]
                if items[index].attrs.get("dots") == "1":
                    note.quarters *= 1.5
                    note.dot = True

        bars.sort()
        unique: List[float] = []
        bar_gap = 15.0
        for bar in bars:
            if not unique or bar - unique[-1] > bar_gap:
                unique.append(bar)
        results.append(Detection(notes=sorted(notes, key=lambda note: note.x), barlines=unique))
    return results


def recognise_model(
    detections: list,
    staves: List[Staff],
    gray: np.ndarray,
    staff_indices: List[int],
    part_names: List[str],
    clef: str = "G",
    fifths: int = 0,
    include_rests: bool = False,
) -> Score:
    """Build a score from ONNX detections using the same interpretation layer."""
    converted = to_detections(
        detections, staves, gray, clef, fifths, include_rests=include_rests
    )
    return build_score(converted, staff_indices, part_names)
