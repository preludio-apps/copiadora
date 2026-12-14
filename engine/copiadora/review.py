"""Approval layer for handwritten ink candidates.

This is the hook the future desktop UI will call. It does not make the decision
itself: unapproved pencilled notes are *withheld* from MusicXML and listed in a
report with a stable id, so the UI can offer include / ignore / annotate and
store the user's answer.

Rules:

* A printed note is always kept.
* A pencilled note is kept only when its decision is ``include``.
* ``ignore`` removes it; ``annotate`` keeps it out of the sounding score but
  records it as an annotation in the report.
* A missing decision is ``pending`` and is withheld, never guessed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

from .model import Note, Score

DEFAULT_THRESHOLD = 0.45
DECISIONS = ("include", "ignore", "annotate", "pending")


def note_id(note: Note) -> str:
    """Stable identifier from source coordinates and written pitch."""
    base = "%s@%d,%d" % (note.pitch, round(note.source_x or 0), round(note.source_y or 0))
    return base if note.page == 1 else "%s,p%d" % (base, note.page)


def collect_candidates(score: Score, threshold: float = DEFAULT_THRESHOLD) -> List[dict]:
    """All notes above the ink threshold, in score order."""
    result = []
    for part in score.parts:
        for measure in part.measures:
            for note in measure.notes:
                if note.pencil_confidence >= threshold:
                    result.append(
                        {
                            "id": note_id(note),
                            "part": part.name,
                            "measure": measure.number,
                            "pitch": note.pitch,
                            "quarters": note.quarters,
                            "source_x": note.source_x,
                            "source_y": note.source_y,
                            "box": note.source_box,
                            "pencil": round(note.pencil_confidence, 3),
                            "page": note.page,
                            "cue": note.cue,
                            "cue_confidence": round(note.cue_confidence, 3),
                            "decision": "pending",
                        }
                    )
    return result


def apply_decisions(
    score: Score,
    decisions: Dict[str, str],
    threshold: float = DEFAULT_THRESHOLD,
) -> Tuple[Score, dict]:
    """Filter pencilled notes according to explicit user decisions."""
    for value in decisions.values():
        if value not in DECISIONS:
            raise ValueError("unknown ink decision: %s" % value)

    candidates = collect_candidates(score, threshold)
    report = {"threshold": threshold, "candidates": [], "counts": {}}

    for candidate in candidates:
        decision = decisions.get(candidate["id"], "pending")
        entry = dict(candidate)
        entry["decision"] = decision
        report["candidates"].append(entry)

    included_ids = {entry["id"] for entry in report["candidates"] if entry["decision"] == "include"}
    for part in score.parts:
        for measure in part.measures:
            measure.notes = [
                note
                for note in measure.notes
                if note.pencil_confidence < threshold or note_id(note) in included_ids
            ]
            filled = sum(note.quarters for note in measure.notes)
            # Removing a pencilled note can leave a hole. Fill it from the
            # meter and mark the rests as inferred, never as recognition.
            expected = score.measure_quarters
            if filled < expected - 1e-6:
                remaining = expected - filled
                whole = int(remaining)
                for _ in range(whole):
                    measure.notes.append(Note("REST", 1.0, "quarter", inferred=True))
                fraction = remaining - whole
                if fraction > 1e-6:
                    fraction_type = {0.5: "eighth", 0.25: "16th", 0.125: "32nd"}.get(
                        fraction, "eighth"
                    )
                    measure.notes.append(Note("REST", fraction, fraction_type, inferred=True))
                filled = expected
            measure.complete = abs(filled - expected) < 1e-6

    counts: Dict[str, int] = {}
    for entry in report["candidates"]:
        counts[entry["decision"]] = counts.get(entry["decision"], 0) + 1
    report["counts"] = counts
    report["cue_candidates"] = [
        entry for entry in report["candidates"] if entry["cue"]
    ]
    return score, report


def load_decisions(path: str | None) -> Dict[str, str]:
    if not path:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))
