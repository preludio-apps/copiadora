"""Bridge model detections into Copiadora's internal score model.

The ONNX detector supplies where notes are, their staff position and their
note value. The image-based fill, beam and learned-duration tests are used only
for note classes without a known value.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np

from .beams import beam_levels
from .duration_model import TYPE_OF, duration_for
from .ink import is_solid_print, pencil_confidence
from .interpret import build_score
from .layout import Staff
from .model import Score
from .symbols import Detection, Note, pitch_from_position


# Note value the detector reports. Other note classes fall back to the image tests.
CLASS_QUARTERS = {
    "note_whole": (4.0, "whole"),
    "note_half": (2.0, "half"),
    "note_quarter": (1.0, "quarter"),
    "note_eighth": (0.5, "eighth"),
    "note_16th": (0.25, "16th"),
    "note_32nd": (0.125, "32nd"),
}


ACCIDENTALS = {"accid_sharp": "#", "accid_flat": "b", "accid_natural": ""}


def _attach_accidentals(detections: list, notes: list, spacing: float) -> None:
    """Give each printed accidental to the nearest note just right of it."""
    for item in detections:
        if item.cls not in ACCIDENTALS:
            continue
        x1, y1, x2, y2 = item.xyxy
        # A rolled-chord sign reads as a very tall sharp.
        if y2 - y1 > spacing * 3.5:
            continue
        # A flat's bowl, not the middle of its box, sits on the note's pitch.
        anchor = y1 + (y2 - y1) * (0.7 if item.cls == "accid_flat" else 0.5)
        near = [
            note
            for note in notes
            if note.pitch != "REST"
            and abs(note.y - anchor) <= spacing * 0.4
            and 0 < note.x - x2 <= spacing * 2
        ]
        if near:
            min(near, key=lambda note: note.x).accidental = ACCIDENTALS[item.cls]


def _has_dot(detections: list, box: list, spacing: float) -> bool:
    """A separately detected augmentation dot just right of a notehead."""
    right, middle = box[2], (box[1] + box[3]) / 2.0
    return any(
        item.cls == "dots_1"
        and 0 <= (item.xyxy[0] + item.xyxy[2]) / 2.0 - right <= spacing * 1.5
        and abs((item.xyxy[1] + item.xyxy[3]) / 2.0 - middle) <= spacing * 0.6
        for item in detections
    )


PENCIL_LIMIT = 0.45  # review.DEFAULT_THRESHOLD
FAINT_LIMIT = 0.6


def _mark_chords(notes: list, spacing: float) -> list:
    """Join noteheads stacked on one onset; members follow their first note."""
    ordered: list = []
    heads: list = []
    for note in sorted(notes, key=lambda n: (n.x, -n.y)):
        head = None
        if note.pitch != "REST" and note.staff_position is not None and not note.grace:
            for candidate, members in heads:
                if candidate.quarters != note.quarters:
                    continue
                dx = abs(note.x - candidate.x)
                # Notes a second apart sit on opposite sides of the stem.
                second = any(
                    abs(note.staff_position - m.staff_position) == 1 for m in members
                )
                if dx <= spacing * (1.4 if second else 0.6):
                    head = (candidate, members)
                    break
        if head:
            note.chord, note.x = True, head[0].x
            head[1].append(note)
        else:
            heads.append((note, [note]))
    for _, members in heads:
        # A faded print head borrows the score of a clearly printed hollow head
        # in its chord. Stronger marks, and all filled heads, keep their own,
        # so pencilled additions stay approval candidates.
        printed = [
            m.pencil_confidence
            for m in members
            if not m.filled and m.pencil_confidence < PENCIL_LIMIT
        ]
        for member in members:
            if printed and not member.filled and PENCIL_LIMIT <= member.pencil_confidence < FAINT_LIMIT:
                member.pencil_confidence = min(printed)
        # Printed heads first, so a withheld one never carries the chord; then
        # lowest first (the MusicXML and MuseScore convention).
        members.sort(key=lambda m: (m.pencil_confidence >= PENCIL_LIMIT, -m.y))
        for index, member in enumerate(members):
            member.chord = index > 0
        ordered.extend(members)
    return ordered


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


def infer_key(detections: list) -> int:
    """Infer key fifths from detector key-signature classes.

    ``keySig_2f`` is two flats and ``keySig_2s`` two sharps. Returns 0 when no
    signature is present.
    """
    votes = []
    for item in detections:
        cls = item.cls
        if not cls.startswith("keySig_") or cls == "keySig_0":
            continue
        tail = cls[len("keySig_") :]
        if len(tail) < 2 or not tail[0].isdigit():
            continue
        count = int(tail[0])
        if tail[1] == "f":
            votes.append(-count)
        elif tail[1] == "s":
            votes.append(count)
    if not votes:
        return 0
    return int(np.median(votes))


def infer_clef(detections: list) -> str:
    """Infer the clef from detector classes; treble is the safe default."""
    for item in detections:
        if item.cls.startswith("clef_G"):
            return "G"
        if item.cls.startswith("clef_F"):
            return "F"
        if item.cls.startswith("clef_C"):
            return "C"
    return "G"


def infer_meter(detections: list):
    """Infer (beats, beat_type) from detector meter-signature classes.

    Returns None when no meter class is present, so the caller can keep the
    user-provided or inferred fallback instead of guessing.
    """
    votes = {}
    best_conf = {}
    for item in detections:
        cls = getattr(item, "cls", "")
        if not cls.startswith("meterSig_") or cls == "meterSig_x":
            continue
        parts = cls[len("meterSig_"):].split("_")
        if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
            continue
        meter = (int(parts[0]), int(parts[1]))
        conf = getattr(item, "confidence", None)
        if conf is None:
            conf = getattr(item, "conf", 0.0)
        conf = float(conf or 0.0)
        votes[meter] = votes.get(meter, 0.0) + max(conf, 0.01)
        best_conf[meter] = max(best_conf.get(meter, 0.0), conf)
    if not votes:
        return None
    meter = max(votes.items(), key=lambda item: item[1])[0]
    return meter


def to_detections(
    detections: list,
    staves: List[Staff],
    gray: np.ndarray,
    clef: str = "G",
    fifths: int = 0,
    min_x_fraction: float = 0.12,
    use_beams: bool = True,
    beam_min_fraction: float = 0.0,
    include_rests: bool = False,
    learned_durations: bool = False,
    max_beam_level: int = 3,
) -> List[Detection]:
    """Convert detector records into per-staff ``Detection`` objects."""
    fills: Dict[int, float] = {id(item): note_fill(gray, item.xyxy) for item in detections}
    note_fills = [fills[id(item)] for item in detections if item.cls.startswith("note_")]
    threshold = _otsu(note_fills)

    results: List[Detection] = []
    owner = {}
    for item in detections:
        cy = (item.xyxy[1] + item.xyxy[3]) / 2.0
        owner[id(item)] = min(range(len(staves)), key=lambda i: abs(cy - (staves[i].top + staves[i].bottom) / 2.0))
    for staff_index, staff in enumerate(staves):
        notes: List[Note] = []
        items: list = []
        bars: List[float] = []
        for item in detections:
            cx = (item.xyxy[0] + item.xyxy[2]) / 2.0
            cy = (item.xyxy[1] + item.xyxy[3]) / 2.0
            if cx < gray.shape[1] * min_x_fraction:
                continue
            if owner[id(item)] != staff_index:
                continue
            # Ledger-line notes can sit well outside the five staff lines.
            ledger = staff.spacing * 4.0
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
                quarters, note_type = CLASS_QUARTERS.get(item.cls, (quarters, note_type))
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
                        pencil_confidence=(
                            0.0
                            if not filled and is_solid_print(gray, item.xyxy)
                            else pencil_confidence(gray, item.xyxy)
                        ),
                        source_box=[float(value) for value in item.xyxy],
                        staff_position=int(position),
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
                        staff_position=None,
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

        _attach_accidentals(detections, notes, staff.spacing)

        if use_beams:
            note_indices = [i for i, note in enumerate(notes) if note.pitch != "REST"]
            detected = beam_levels(gray, [notes[i] for i in note_indices], staff, beam_min_fraction)
            levels = {
                note_indices[index]: level for index, level in detected.items()
            }
            for index, note in enumerate(notes):
                known = items[index].cls in CLASS_QUARTERS
                level = 0 if known else levels.get(index, 0)
                if note.filled and level:
                    # On noisy full-page scans, extra horizontal bands inflate
                    # the beam count; the caller caps the level for that path.
                    capped = min(level, max_beam_level)
                    note.quarters = {1: 0.5, 2: 0.25, 3: 0.125}[capped]
                    note.note_type = {1: "eighth", 2: "16th", 3: "32nd"}[capped]
                elif not known and note.pitch != "REST" and items[index].attrs.get("dots") != "1":
                    learned = duration_for(gray, note.x, note.y, staff.spacing) if learned_durations else None
                    if learned_durations and learned is not None:
                        note.quarters = learned
                        note.note_type = TYPE_OF[learned]
                if items[index].attrs.get("dots") == "1" or (
                    note.pitch != "REST"
                    and _has_dot(detections, items[index].xyxy, staff.spacing)
                ):
                    note.quarters *= 1.5
                    note.dot = True

        widths = [
            item.xyxy[2] - item.xyxy[0]
            for index, item in enumerate(items)
            if notes[index].pitch != "REST" and item.xyxy[2] > item.xyxy[0]
        ]
        if len(widths) >= 4:
            typical = float(np.median(widths))
            for index, note in enumerate(notes):
                box = items[index].xyxy
                width = box[2] - box[0]
                if note.pitch != "REST" and width > 0 and width < typical * 0.75:
                    note.cue = True
                    note.cue_confidence = float(1.0 - width / typical)

        for index, note in enumerate(notes):
            if note.pitch != "REST" and items[index].attrs.get("grace") in ("acc", "unacc"):
                note.grace, note.quarters = True, 0.0
        notes[:] = _mark_chords(notes, staff.spacing)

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
    beats: float = 4.0,
) -> Score:
    """Build a score from ONNX detections using the same interpretation layer."""
    converted = to_detections(
        detections, staves, gray, clef, fifths, include_rests=include_rests
    )
    return build_score(converted, staff_indices, part_names, beats=beats)
