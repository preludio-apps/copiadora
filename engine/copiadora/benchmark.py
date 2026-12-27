"""Score a recognition result against a reference transcription.

The metrics follow ``tests/BENCHMARK.md``. They are intentionally blunt:

* **written-pitch accuracy** — of the note slots that line up, how many carry the
  exact written pitch (including accidentals and octave, ignoring transposition).
* **duration accuracy** — of the same slots, how many carry the exact duration.
* **note accuracy** — slots correct on both pitch and duration.
* **measure length** — of the measures present in both files, how many contain
  exactly the number of beats their time signature requires.

Slots are aligned per ``(part, measure, voice, staff)`` in document order.
Because alignment is positional, an *inserted* or *missing* note shifts
everything after it in that measure; missing slots are counted separately so the
shift is visible rather than silently rewarded.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from . import musicxml
from .musicxml import Event, Score

SlotKey = Tuple[str, int, str, int]


@dataclass
class PartReport:
    part: str
    name: str
    slots: int = 0
    pitch_ok: int = 0
    duration_ok: int = 0
    both_ok: int = 0
    missing: int = 0
    extra: int = 0
    cue_expected: int = 0
    cue_detected: int = 0

    def to_dict(self) -> dict:
        return {
            "part": self.part,
            "name": self.name,
            "slots": self.slots,
            "pitch_ok": self.pitch_ok,
            "duration_ok": self.duration_ok,
            "both_ok": self.both_ok,
            "missing": self.missing,
            "extra": self.extra,
            "cue_expected": self.cue_expected,
            "cue_detected": self.cue_detected,
            "pitch_accuracy": _ratio(self.pitch_ok, self.slots),
            "duration_accuracy": _ratio(self.duration_ok, self.slots),
            "note_accuracy": _ratio(self.both_ok, self.slots),
        }


@dataclass
class Report:
    parts: List[PartReport] = field(default_factory=list)
    measures_reference: int = 0
    measures_result: int = 0
    measures_matched: int = 0
    measures_length_ok: int = 0

    @property
    def slots(self) -> int:
        return sum(p.slots for p in self.parts)

    @property
    def pitch_ok(self) -> int:
        return sum(p.pitch_ok for p in self.parts)

    @property
    def duration_ok(self) -> int:
        return sum(p.duration_ok for p in self.parts)

    @property
    def both_ok(self) -> int:
        return sum(p.both_ok for p in self.parts)

    @property
    def missing(self) -> int:
        return sum(p.missing for p in self.parts)

    @property
    def extra(self) -> int:
        return sum(p.extra for p in self.parts)

    def to_dict(self) -> dict:
        return {
            "summary": {
                "slots": self.slots,
                "pitch_accuracy": _ratio(self.pitch_ok, self.slots),
                "duration_accuracy": _ratio(self.duration_ok, self.slots),
                "note_accuracy": _ratio(self.both_ok, self.slots),
                "missing": self.missing,
                "extra": self.extra,
                "measures_reference": self.measures_reference,
                "measures_result": self.measures_result,
                "measures_matched": self.measures_matched,
                "measure_length_accuracy": _ratio(
                    self.measures_length_ok, self.measures_matched
                ),
            },
            "parts": [p.to_dict() for p in self.parts],
        }

    def summary(self) -> str:
        lines = []
        s = self.to_dict()["summary"]
        lines.append("slots: %d   missing: %d   extra: %d" % (s["slots"], s["missing"], s["extra"]))
        lines.append("written pitch: %5.1f%%" % (100 * s["pitch_accuracy"]))
        lines.append("duration:      %5.1f%%" % (100 * s["duration_accuracy"]))
        lines.append("both:          %5.1f%%" % (100 * s["note_accuracy"]))
        lines.append(
            "measure length: %5.1f%%  (%d/%d measures)"
            % (
                100 * s["measure_length_accuracy"],
                self.measures_length_ok,
                self.measures_matched,
            )
        )
        for part in self.parts:
            d = part.to_dict()
            lines.append(
                "  %-12s pitch %5.1f%%  duration %5.1f%%  slots %d"
                % (part.name or part.part, 100 * d["pitch_accuracy"], 100 * d["duration_accuracy"], part.slots)
            )
        return "\n".join(lines)


def _ratio(ok: int, total: int) -> float:
    return (ok / total) if total else 0.0


def _group(events: List[Event]) -> Dict[SlotKey, List[Event]]:
    grouped: Dict[SlotKey, List[Event]] = {}
    for event in events:
        grouped.setdefault((event.part, event.measure, event.voice, event.staff), []).append(event)
    return grouped


def _same_pitch(a: Event, b: Event) -> bool:
    return a.token == b.token


def _same_duration(a: Event, b: Event) -> bool:
    return abs(a.quarters - b.quarters) < 1e-6


def compare(expected: Score, actual: Score) -> Report:
    """Compare an engine result (``actual``) against a reference (``expected``).

    Measure numbering is a convention (some MusicXML references start at 0,
    others at 1). A small uniform offset per part is normalised before
    positional scoring so a numbering difference is not mistaken for an
    alignment error in the recognition itself.
    """
    report = Report()

    actual_by_id = {part.id: part for part in actual.parts}
    for index, ref_part in enumerate(expected.parts):
        act_part = actual_by_id.get(ref_part.id)
        if act_part is None:
            act_part = actual.parts[index] if index < len(actual.parts) else None
        best_offset, best_score = 0, -1
        if act_part is not None:
            for offset in (-2, -1, 0, 1, 2):
                shifted = _shift_measures(act_part, offset)
                score = _compare_part(ref_part, shifted)[3]
                if score > best_score:
                    best_score, best_offset = score, offset
            if best_offset:
                act_part = _shift_measures(act_part, best_offset)
        part_report, length_ok, length_matched, _ = _compare_part(ref_part, act_part)
        report.parts.append(part_report)
        report.measures_reference += len(ref_part.measures)
        report.measures_matched += length_matched
        report.measures_length_ok += length_ok
        if act_part is not None:
            report.measures_result += len(act_part.measures)

    if not expected.parts:
        report.measures_result = sum(len(p.measures) for p in actual.parts)

    return report


def _shift_measures(part: Part, offset: int) -> Part:
    from dataclasses import replace

    events = [replace(e, measure=e.measure + offset) for e in part.events]
    measures = [replace(m, number=m.number + offset) for m in part.measures]
    return replace(part, events=events, measures=measures)


def _compare_part(ref_part: Part, act_part: Optional[Part]):
    """Return (PartReport, measures_length_ok, measures_matched) for one part."""
    part_report = PartReport(part=ref_part.id, name=ref_part.name)
    length_ok, length_matched = 0, 0
    if act_part is not None:
        ref_groups = _group(ref_part.events)
        act_groups = _group(act_part.events)
        for key, ref_events in ref_groups.items():
            act_events = act_groups.get(key, [])
            part_report.slots += len(ref_events)
            part_report.cue_expected += sum(1 for e in ref_events if e.cue)
            part_report.cue_detected += sum(1 for e in act_events if e.cue)
            part_report.missing += max(0, len(ref_events) - len(act_events))
            part_report.extra += max(0, len(act_events) - len(ref_events))
            for ref_event, act_event in zip(ref_events, act_events):
                if _same_pitch(ref_event, act_event):
                    part_report.pitch_ok += 1
                if _same_duration(ref_event, act_event):
                    part_report.duration_ok += 1
                if _same_pitch(ref_event, act_event) and _same_duration(ref_event, act_event):
                    part_report.both_ok += 1
        act_numbers = {m.number: m for m in act_part.measures}
        for ref_measure in ref_part.measures:
            act_measure = act_numbers.get(ref_measure.number)
            if act_measure is None:
                continue
            length_matched += 1
            required = ref_measure.expected_beats
            if required is None:
                continue
            if abs(act_measure.beats - required) < 1e-6:
                length_ok += 1
    else:
        part_report.slots = len(ref_part.events)
        part_report.missing = len(ref_part.events)

    score = part_report.pitch_ok + part_report.duration_ok
    return part_report, length_ok, length_matched, score


def aligned_accuracy(expected: Score, actual: Score) -> Dict[str, float]:
    """Order-tolerant accuracy: longest matching blocks of (pitch, duration).

    A single early extra or missing note no longer shifts every later comparison.
    """
    from difflib import SequenceMatcher

    ref = [(e.token, round(e.quarters, 3)) for part in expected.parts for e in part.events if e.token != "REST"]
    res = [(e.token, round(e.quarters, 3)) for part in actual.parts for e in part.events if e.token != "REST"]
    ref_pitch = [t for t, _ in ref]
    res_pitch = [t for t, _ in res]
    both = SequenceMatcher(None, ref, res, autojunk=False)
    pitch = SequenceMatcher(None, ref_pitch, res_pitch, autojunk=False)
    matched = sum(block.size for block in both.get_matching_blocks())
    matched_pitch = sum(block.size for block in pitch.get_matching_blocks())
    total = len(ref) or 1
    return {
        "aligned_note_accuracy": matched / total,
        "aligned_pitch_accuracy": matched_pitch / total,
    }


def compare_flattened(expected: Score, actual: Score) -> Report:
    """Compare all notes in document order, ignoring measure numbering.

    Useful for excerpts where the engine's measure boundaries do not line up
    with the reference's. This is a *sequence* score, not a structural one.
    """
    report = Report()
    for index, ref_part in enumerate(expected.parts):
        act_part = actual.parts[index] if index < len(actual.parts) else None
        part_report = PartReport(part=ref_part.id, name=ref_part.name)
        ref_events = list(ref_part.events)
        act_events = list(act_part.events) if act_part else []
        part_report.slots = len(ref_events)
        part_report.missing = max(0, len(ref_events) - len(act_events))
        part_report.extra = max(0, len(act_events) - len(ref_events))
        part_report.cue_expected = sum(1 for e in ref_events if e.cue)
        part_report.cue_detected = sum(1 for e in act_events if e.cue)
        for ref_event, act_event in zip(ref_events, act_events):
            if _same_pitch(ref_event, act_event):
                part_report.pitch_ok += 1
            if _same_duration(ref_event, act_event):
                part_report.duration_ok += 1
            if _same_pitch(ref_event, act_event) and _same_duration(ref_event, act_event):
                part_report.both_ok += 1
        report.parts.append(part_report)
    return report


def score_files(
    reference_path: str,
    result_path: str,
    flattened: bool = False,
    notes_only: bool = False,
) -> Report:
    expected = musicxml.parse(reference_path)
    actual = musicxml.parse(result_path)
    if notes_only:
        from dataclasses import replace

        expected.parts = [
            replace(part, events=[event for event in part.events if event.token != "REST"])
            for part in expected.parts
        ]
        actual.parts = [
            replace(part, events=[event for event in part.events if event.token != "REST"])
            for part in actual.parts
        ]
    return compare_flattened(expected, actual) if flattened else compare(expected, actual)
