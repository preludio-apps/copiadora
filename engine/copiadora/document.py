"""Whole-document recognition.

Turns every page of a PDF into measures and assembles them into parts. This is
the path used for real scores; ``recognise-model`` remains useful for measured
single-system experiments.

Limitations: one time signature per document, one key per document, and no
repeat expansion. Pages and systems are processed in order.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np

from .detector import Detector
from .importing import page_count, render_page
from .interpret import measures_from
from .layout import Staff, detect_staves_robust, group_systems
from .model import Measure, Note, Part, Score
from .symbols import pitch_from_position
from .model_bridge import infer_clef, infer_key, to_detections
from .review import apply_decisions
from .symbols import Detection


def _dedupe_staves(staves: List[Staff]) -> List[Staff]:
    """Drop near-duplicate staves from Hough clustering."""
    kept: List[Staff] = []
    for staff in sorted(staves, key=lambda s: s.top):
        duplicate = False
        for other in kept:
            matched = sum(
                1
                for line in staff.lines
                if any(abs(line - other_line) < other.spacing * 0.5 for other_line in other.lines)
            )
            if matched >= 4:
                duplicate = True
                break
        if not duplicate:
            kept.append(staff)
    return kept


def _consensus_barlines(converted, system, staves):
    """Keep only barlines seen on multiple staves of the same system."""
    if len(system) < 2:
        return
    spacing = min(staves[i].spacing for i in system)
    values = []
    for index in system:
        values.extend(converted[index].barlines)
    values.sort()
    clusters = []
    for value in values:
        if clusters and value - clusters[-1][-1] <= spacing * 2:
            clusters[-1].append(value)
        else:
            clusters.append([value])
    needed = max(2, len(system) // 2)
    kept = [float(sum(group) / len(group)) for group in clusters if len(group) >= needed]
    for index in system:
        converted[index].barlines = kept
    return kept


def _system_measures(
    detections: List[Detection], staves: List[Staff], system: List[int], beats: float, page: int
) -> List[Tuple[int, Measure]]:
    """Measures from one system, tagged by part slot."""
    result = []
    for slot, index in enumerate(system):
        if index >= len(detections):
            continue
        detection = detections[index]
        notes = [
            Note(
                pitch=note.pitch,
                quarters=note.quarters,
                note_type=note.note_type,
                dot=note.dot,
                confidence=note.confidence,
                pencil_confidence=note.pencil_confidence,
                source_x=note.x,
                source_y=note.y,
                source_box=getattr(note, "source_box", None),
                cue=getattr(note, "cue", False),
                cue_confidence=getattr(note, "cue_confidence", 0.0),
                page=page,
                inferred=getattr(note, "inferred", False),
            )
            for note in detection.notes
        ]
        result.append(
            (slot, measures_from(notes, detection.barlines, beats))
        )
    return result


def recognise_document(
    source: str,
    beats: float = 4.0,
    clef: str = "G",
    fifths: int = 0,
    scale: float = 3.0,
    ink_threshold: float = 0.45,
    decisions: Optional[dict] = None,
    pages: Optional[str] = None,
    detector: Optional[Detector] = None,
    clef_map: Optional[dict] = None,
) -> Tuple[Score, dict]:
    """Recognise a PDF or image document and return its score and a report."""
    detector = detector or Detector()
    total = page_count(source)
    if pages:
        indices = []
        for part in pages.split(","):
            if "-" in part:
                start, end = [int(value) for value in part.split("-")]
                indices.extend(range(start - 1, end))
            else:
                indices.append(int(part) - 1)
    else:
        indices = list(range(total))

    parts: List[Part] = []
    note_pages: dict = {}
    notes_per_part = 0
    page_report = []
    for page in indices:
        gray = np.asarray(render_page(source, page=page, scale=scale).convert("L"))
        staves = _dedupe_staves(detect_staves_robust(gray, scale=1))
        if not staves:
            page_report.append({"page": page + 1, "staves": 0, "notes": 0})
            continue
        spacing = float(np.median([staff.spacing for staff in staves]))
        detections = detector.detect_page(gray, staff_space=spacing)
        page_fifths = infer_key(detections) if fifths == "auto" else int(fifths)
        page_clef = infer_clef(detections) if clef == "auto" else clef
        converted = to_detections(
            detections,
            staves,
            gray,
            page_clef,
            page_fifths,
            include_rests=len(staves) > 1 or bool(clef_map),
        )
        for detection in converted:
            for note in detection.notes:
                if note.pencil_confidence >= ink_threshold:
                    base = "%s@%d,%d" % (note.pitch, round(note.x), round(note.y))
                    note_pages["%s,p%d" % (base, page + 1)] = page + 1
        for system in group_systems(staves):
            _consensus_barlines(converted, system, staves)
            for slot, staff_index in enumerate(system):
                scheme = (clef_map or {}).get(str(slot))
                if not scheme:
                    continue
                chosen_clef = scheme.get("clef", "G")
                octave = scheme.get("octave", 0)
                for note in converted[staff_index].notes:
                    if note.staff_position is None:
                        continue
                    pitch = pitch_from_position(
                        note.staff_position, chosen_clef, page_fifths
                    )
                    if octave:
                        step = pitch[0]
                        tail = pitch[1:]
                        number = int("".join(ch for ch in tail if ch.isdigit()) or "4")
                        pitch = "%s%s%d" % (
                            step,
                            "".join(ch for ch in tail if not ch.isdigit()),
                            number + octave,
                        )
                    note.pitch = pitch
            for slot, measures in _system_measures(converted, staves, system, beats, page + 1):
                while len(parts) <= slot:
                    parts.append(Part("Part %d" % (len(parts) + 1)))
                for measure in measures:
                    measure.number = len(parts[slot].measures) + 1
                    parts[slot].measures.append(measure)
                    notes_per_part += len(measure.notes)
        page_report.append(
            {
                "page": page + 1,
                "staves": len(staves),
                "notes": len(detections),
                "width": gray.shape[1],
                "height": gray.shape[0],
            }
        )

    score = Score(parts=parts, key_fifths=0 if fifths == "auto" else int(fifths))
    score, ink = apply_decisions(score, decisions or {}, ink_threshold)
    for candidate in ink["candidates"]:
        candidate["page"] = note_pages.get(candidate["id"], 1)
    report = {
        "pages": page_report,
        "page": 1,
        "parts": len(score.parts),
        "notes": sum(
            len(measure.notes) for part in score.parts for measure in part.measures
        ),
        "ink": ink["counts"],
        "threshold": ink["threshold"],
        "candidates": ink["candidates"],
        "page_width": page_report[-1]["width"] if page_report else 1787,
        "page_height": page_report[-1]["height"] if page_report else 2230,
        "pencilled_candidates": len(ink["candidates"]),
    }
    return score, report
