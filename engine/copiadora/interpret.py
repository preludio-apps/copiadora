"""Turn detected symbols into measures and parts.

Measure boundaries come from detected barlines when available. When a staff has
no barlines, the fallback fills measures up to the time signature — but that is
*inferred* information and is marked as such.
"""

from __future__ import annotations

from typing import List, Optional, Set

from .model import Measure, Note, Part, Score
from .symbols import Detection

_DURATION_TYPES = {
    0.125: "32nd",
    0.25: "16th",
    0.5: "eighth",
    1.0: "quarter",
    2.0: "half",
    4.0: "whole",
}


def _restore_chords(measure: Measure, ordered: List[Note]) -> None:
    """Put chord members back after their first note, sharing its duration."""
    result: List[Note] = []
    for note in measure.notes:
        result.append(note)
        if note.source_x is None:
            continue
        for member in ordered:
            if member.chord and (member.source_x, member.staff) == (note.source_x, note.staff):
                member.quarters, member.note_type = note.quarters, note.note_type
                result.append(member)
    measure.notes = result


def _restore_graces(measure: Measure, graces: List[Note]) -> None:
    """Put each grace note before the first note to its right on its staff."""
    for grace in graces:
        place = next(
            (
                index
                for index, note in enumerate(measure.notes)
                if note.staff == grace.staff
                and note.source_x is not None
                and not note.grace
                and note.source_x > (grace.source_x or 0.0)
            ),
            len(measure.notes),
        )
        measure.notes.insert(place, grace)


def measures_from(
    notes: List[Note], barlines: List[float], beats: float = 4.0, enforce_meter: bool = False,
    occupied: Optional[Set[int]] = None,
) -> List[Measure]:
    """Group notes into measures by barline position (or by beat count).

    ``beats`` is the measure capacity in quarter-note units. ``occupied`` lists
    the barline segments (0-based) in which any staff of the system has notes;
    those are kept even when this staff is silent, so parts stay in step.
    """
    capacity = float(beats)
    ordered = sorted(notes, key=lambda note: note.source_x or 0)
    measures: List[Measure] = []
    if not barlines:
        current = Measure(number=1)
        total = 0.0
        for note in ordered:
            if note.pitch == "REST" and (note.quarters or 0.0) <= 1e-6:
                continue
            total += note.quarters
            if total > capacity and current.notes:
                current.complete = False
                measures.append(current)
                current = Measure(number=len(measures) + 1)
                total = note.quarters
            current.notes.append(note)
        if current.notes or not measures:
            current.complete = abs(total - capacity) < 1e-6
            measures.append(current)
        return measures

    boundaries = [float("-inf")] + sorted(barlines) + [float("inf")]
    for index, (left, right) in enumerate(zip(boundaries, boundaries[1:]), start=1):
        measure = Measure(number=index)
        for note in ordered:
            if note.chord or note.grace:
                continue  # takes no time of its own; put back below
            x = note.source_x or 0.0
            if left < x <= right or (index == 1 and x <= right):
                measure.notes.append(note)
        if measure.notes or (occupied is not None and index - 1 in occupied):
            filled = sum(note.quarters for note in measure.notes)
            rests = [note for note in measure.notes if note.pitch == "REST"]
            unknown_rests = [r for r in rests if (r.quarters or 0.0) <= 1e-6]
            if unknown_rests and filled < capacity:
                if not any(note.pitch != "REST" for note in measure.notes):
                    # Only zero-length rest markers in this bar: they all
                    # denote one silent bar, so merge them into a single
                    # rest spanning the remaining length.
                    deficit = capacity - filled
                    drop = {id(rest) for rest in unknown_rests[1:]}
                    measure.notes = [n for n in measure.notes if id(n) not in drop]
                    unknown_rests[0].quarters = deficit
                    if deficit in _DURATION_TYPES:
                        unknown_rests[0].note_type = _DURATION_TYPES[deficit]
                        unknown_rests[0].inferred = True
                    filled = sum(note.quarters for note in measure.notes)
                else:
                    each = (capacity - filled) / len(unknown_rests)
                    if each in _DURATION_TYPES:
                        for rest in unknown_rests:
                            rest.quarters = each
                            rest.note_type = _DURATION_TYPES[each]
                            rest.inferred = True
                        filled = sum(note.quarters for note in measure.notes)
            elif rests and filled < capacity:
                each = (capacity - filled) / len(rests)
                if each in _DURATION_TYPES:
                    for rest in rests:
                        rest.quarters = each
                        rest.note_type = _DURATION_TYPES[each]
                        rest.inferred = True
                    filled = capacity
            elif not rests and filled < capacity - 1e-6:
                # No rest was detected: fill the deficit from the meter and
                # mark every inserted rest as inferred.
                remaining = capacity - filled
                if not any(note.pitch != "REST" for note in measure.notes):
                    # The bar is completely silent: one rest spanning the
                    # whole bar rather than several empty quarters.
                    if remaining in _DURATION_TYPES:
                        measure.notes.append(
                            Note("REST", remaining, _DURATION_TYPES[remaining], inferred=True)
                        )
                    filled = sum(note.quarters for note in measure.notes)
                    measure.complete = abs(filled - capacity) < 1e-6
                    _restore_chords(measure, ordered)
                    measures.append(measure)
                    continue
                whole = int(remaining)
                for _ in range(whole):
                    measure.notes.append(
                        Note("REST", 1.0, "quarter", inferred=True)
                    )
                fraction = remaining - whole
                if fraction > 1e-6 and fraction in _DURATION_TYPES:
                    measure.notes.append(
                        Note("REST", fraction, _DURATION_TYPES[fraction], inferred=True)
                    )
                filled = sum(note.quarters for note in measure.notes)
            # Drop any still-zero rests (unknown and unfillable) rather than emit invalid 0-length rests.
            if any(note.pitch == "REST" and (note.quarters or 0.0) <= 1e-6 for note in measure.notes):
                measure.notes = [n for n in measure.notes if not (n.pitch == "REST" and (n.quarters or 0.0) <= 1e-6)]
                filled = sum(note.quarters for note in measure.notes)
            # A single unbeamed filled note that overshoots the meter by half a
            # beat is most likely a flagged eighth. This is an inference, and
            # is marked as such rather than silently treated as recognition.
            candidates = [
                note
                for note in measure.notes
                if note.note_type == "quarter" and not note.dot
            ]
            if abs(filled - capacity - 0.5) < 1e-6 and candidates:
                note = candidates[0]
                note.quarters = 0.5
                note.note_type = "eighth"
                note.inferred = True
                filled -= 0.5

            if enforce_meter:
                # If the measure is still over capacity, some note durations are
                # too long. Reduce the least-confident reducible notes
                # (quarter→eighth, half→quarter) until the measure fits. This is
                # an inference: the measure cannot legitimately contain more beats
                # than the meter allows, so something must be wrong.
                while filled > capacity + 1e-6:
                    reducible = [
                        n for n in measure.notes
                        if n.pitch != "REST"
                        and not n.dot
                        and not n.inferred
                        and (
                            (n.note_type == "quarter" and n.quarters == 1.0)
                            or (n.note_type == "half" and n.quarters == 2.0)
                        )
                    ]
                    if not reducible:
                        break
                    reducible.sort(key=lambda n: n.confidence)
                    note = reducible[0]
                    if note.note_type == "quarter":
                        note.quarters = 0.5
                        note.note_type = "eighth"
                        filled -= 0.5
                    else:
                        note.quarters = 1.0
                        note.note_type = "quarter"
                        filled -= 1.0
                    note.inferred = True

            measure.complete = abs(filled - capacity) < 1e-6
            _restore_chords(measure, ordered)
            _restore_graces(
                measure,
                [
                    n
                    for n in ordered
                    if n.grace
                    and (n.source_x or 0.0) <= right
                    and (index == 1 or (n.source_x or 0.0) > left)
                ],
            )
            measures.append(measure)

    # A measure made entirely of inferred rests immediately before a
    # note-bearing measure is usually a spurious barline, not a real silent
    # bar. Merge it into the following measure so the notes keep their true
    # position. Leading rest runs are left alone: they are common lead-ins.
    merged: List[Measure] = []
    index = 0
    while index < len(measures):
        measure = measures[index]
        if (
            occupied is None
            and index + 1 < len(measures)
            and all(
                note.pitch == "REST"
                and note.inferred
                and not note.source_x
                for note in measure.notes
            )
            and any(note.pitch != "REST" for note in measures[index + 1].notes)
        ):
            following = measures[index + 1]
            following.notes = measure.notes + following.notes
            filled = sum(note.quarters for note in following.notes)
            following.complete = abs(filled - capacity) < 1e-6
            merged.append(following)
            index += 2
        else:
            merged.append(measure)
            index += 1
    for number, measure in enumerate(merged, start=1):
        measure.number = number
    return merged


def build_score(
    detections: List[Detection],
    staff_indices: List[int],
    part_names: List[str],
    title: str = "",
    beats: float = 4.0,
) -> Score:
    """Build a two-part score from pairs of staves (upper part, lower part).

    Each consecutive pair of selected staves contributes one system; systems
    are appended as further measures of the same parts.
    """
    if len(staff_indices) % 2:
        raise ValueError("staves must be given in upper/lower pairs")
    if len(part_names) != 2:
        raise ValueError("exactly two part names are required")

    score = Score(title=title, time_beats=beats)
    parts = [Part(name=name) for name in part_names]
    for start in range(0, len(staff_indices), 2):
        for slot, part in enumerate(parts):
            detection = detections[staff_indices[start + slot]]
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
                source_box=note.source_box,
                )
                for note in detection.notes
            ]
            measures = measures_from(notes, detection.barlines, beats)
            offset = len(part.measures)
            for measure in measures:
                measure.number = offset + measure.number
                part.measures.append(measure)

    score.parts = parts
    return score


def build_single_part_score(
    detections: List[Detection],
    staff_indices: List[int],
    name: str,
    beats: float = 4.0,
) -> Score:
    """Build a one-part score, used for single-staff orchestral excerpts."""
    part = Part(name=name)
    for index in staff_indices:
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
                source_box=note.source_box,
            )
            for note in detection.notes
        ]
        measures = measures_from(notes, detection.barlines, beats)
        offset = len(part.measures)
        for measure in measures:
            measure.number = offset + measure.number
            part.measures.append(measure)
    return Score(parts=[part], time_beats=beats)
