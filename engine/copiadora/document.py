"""Whole-document recognition.

Turns every page of a PDF into measures and assembles them into parts. This is
the path used for real scores; ``recognise-model`` remains useful for measured
single-system experiments.

Limitations: one time signature per document, one key per document, and no
repeat expansion. Pages and systems are processed in order.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from typing import List, Optional, Tuple

import numpy as np

from .beams import SCAN_MIN_THICKNESS_FRACTION
from .detector import Detector
from .importing import page_count, render_page
from .interpret import measures_from
from .layout import Staff, detect_staves_scan, group_systems
from .model import Measure, Note, Part, Score
from .ottava import find_ottava
from .preprocess import deskew_warp, level_page
from .detector import Detection as Box
from .rest_digits import find_rest_bars, read_multi_rests
from .symbols import Note as RestNote, pitch_from_position
from .vector_pdf import is_digital


def _vector_staves(source, page):
    from .vector_pdf import _glyphs_and_curves, _staves

    return _staves(_glyphs_and_curves(source, page)[1])
from .model_bridge import infer_clef, infer_key, infer_meter, to_detections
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


def _joins_staves(gray, x: float, staves, system) -> bool:
    """True when the page has an unbroken vertical line between two staves."""
    ordered = sorted((staves[i] for i in system), key=lambda s: s.top)
    left = max(0, int(x) - 4)
    for upper, lower in zip(ordered, ordered[1:]):
        gap = gray[int(upper.bottom) + 2 : int(lower.top) - 2, left : int(x) + 5]
        if gap.size and float((gap < 160).any(axis=1).mean()) >= 0.95:
            return True
    return False


def _consensus_barlines(converted, system, staves, gray=None):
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
    kept = []
    for group in clusters:
        x = float(sum(group) / len(group))
        if len(group) >= needed or (gray is not None and _joins_staves(gray, x, staves, system)):
            kept.append(x)
    # A barline close to the page edge followed by normally spaced barlines
    # is the system-start rule after the clef and key signature, not a bar
    # boundary. Ignore it together with any detections in that margin.
    if len(kept) >= 2:
        gaps = [b - a for a, b in zip(kept, kept[1:])]
        if kept[0] < 0.6 * float(np.median(gaps)):
            margin = kept[0]
            kept = kept[1:]
            for index in system:
                converted[index].notes = [
                    note for note in converted[index].notes if note.x >= margin
                ]
    for index in system:
        converted[index].barlines = kept
    return kept


def _split_wide_gaps(converted, system, detections) -> None:
    """Split a barline gap about twice the neighbouring bar width.

    A single thin barline can be missed between two drawn ones, leaving two
    bars merged into one. Multi-bar rest spans have no internal barlines and
    are left alone.
    """
    rest_centers = [
        (item.xyxy[0] + item.xyxy[2]) / 2.0
        for item in detections
        if item.cls in ("multiRest", "mRest_measure")
    ]
    for index in system:
        bars = converted[index].barlines
        if len(bars) < 3:
            continue
        gaps = [b - a for a, b in zip(bars, bars[1:])]
        med = float(np.median(gaps))
        # Engraved systems with alternating wide/narrow measures must not be
        # split: require a single isolated outlier among uniform neighbours.
        wide = [g for g in gaps if g > med * 1.5]
        if len(wide) != 1:
            continue
        extra = [
            (left + right) / 2.0
            for left, right in zip(bars, bars[1:])
            if med * 1.95 < right - left <= med * 2.9
            and not any(left <= c <= right for c in rest_centers)
        ]
        if extra:
            converted[index].barlines = sorted(bars + extra)


def _apply_accidentals(notes, barlines) -> None:
    """Carry each printed accidental to the end of its bar, same line or space."""
    bars = sorted(barlines)
    current, active = None, {}
    for note in sorted(notes, key=lambda n: n.x):
        if note.pitch == "REST" or note.staff_position is None:
            continue
        segment = bisect_left(bars, note.x)
        if segment != current:
            current, active = segment, {}
        if note.accidental is not None:
            active[note.staff_position] = note.accidental
        if note.staff_position in active:
            octave = "".join(ch for ch in note.pitch[1:] if ch.isdigit())
            note.pitch = note.pitch[0] + active[note.staff_position] + octave


def _apply_ottava(notes, spans, spacing: float) -> None:
    for note in notes:
        if note.pitch != "REST" and any(a - spacing <= note.x <= b + spacing for a, b in spans):
            note.pitch = note.pitch[:-1] + str(int(note.pitch[-1]) + 1)
            note.ottava = True


def _system_measures(
    detections: List[Detection], staves: List[Staff], system: List[int], beats: float, page: int
) -> List[Tuple[int, Measure]]:
    """Measures from one system, tagged by part slot."""
    result = []
    spacing = float(np.median([s.spacing for s in staves])) if staves else 0.0
    for index in system:
        bars = detections[index].barlines
        if not bars:
            continue
        # A note just past the final barline belongs to the last measure;
        # a slightly misplaced barline must not create an extra bar.
        for note in detections[index].notes:
            if bars[-1] < note.x <= bars[-1] + 1.0 * spacing:
                note.x = bars[-1] - 0.5
    # A courtesy signature after the final barline is not a bar. The common
    # time "C" there is read as a lone whole note hugging the barline.
    for index in system:
        bars, notes = sorted(detections[index].barlines), detections[index].notes
        if not bars:
            continue
        after = [n for n in notes if n.x > bars[-1]]
        courtesy = all(n.pitch == "REST" and n.x <= bars[-1] + 6 * spacing for n in after) or (
            len(after) == 1 and after[0].quarters == 4.0 and after[0].x <= bars[-1] + 3 * spacing
        )
        if after and courtesy:
            detections[index].notes = [n for n in notes if n not in after]
    occupied = {
        bisect_left(sorted(detections[index].barlines), note.x)
        for index in system
        if index < len(detections)
        for note in detections[index].notes
    }
    # Two barlines a bar apart enclose a bar, even if nothing in it was read.
    # Single-staff parts only: in larger systems the other staves show the bars.
    for index in system if len(system) == 1 else []:
        bars = sorted(detections[index].barlines)
        # Room for a clef and a bar before the first barline: a bar is there.
        if bars and spacing and bars[0] >= 14 * spacing:
            occupied.add(0)
        occupied |= {
            segment
            for segment in range(1, len(bars))
            if spacing and bars[segment] - bars[segment - 1] >= 3 * spacing
        }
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
                chord=note.chord,
                grace=note.grace,
                ottava=note.ottava,
            )
            for note in detection.notes
        ]
        result.append(
            (slot, measures_from(
                notes, detection.barlines, beats, enforce_meter=True, occupied=occupied
            ))
        )
    return result


def _auto_clefs(detections, system_staves, width: int) -> dict:
    """Per-slot clef and octave from the detector's clef classes at each staff's left edge."""
    found = {}
    for slot, staff in enumerate(system_staves):
        spacing = staff.spacing
        for item in detections:
            if not item.cls.startswith("clef_"):
                continue
            cx = (item.xyxy[0] + item.xyxy[2]) / 2.0
            cy = (item.xyxy[1] + item.xyxy[3]) / 2.0
            if cx > width * 0.3 or not (staff.top - 2 * spacing <= cy <= staff.bottom + 2 * spacing):
                continue
            parts = item.cls.split("_")
            if parts[1][0] not in "GFC":
                continue
            octave = 1 if parts[-1].endswith("8a") else -1 if parts[-1].endswith("8b") else 0
            found[slot] = {"clef": parts[1][0], "octave": octave}
            break
    return found


def _braced_slots(detections, system: List[int], staves: List[Staff], width: float) -> set:
    """Lower staff slots of a grand staff marked by a printed brace."""
    if len(system) < 2:
        return set()
    found = set()
    for item in detections:
        if "grpSym_brace" not in item.cls:
            continue
        x1, y1, x2, y2 = item.xyxy
        if (x1 + x2) / 2.0 > width * 0.2:
            continue
        for slot in range(1, len(system)):
            upper, lower = staves[system[slot - 1]], staves[system[slot]]
            if y1 <= upper.top + upper.spacing and y2 >= lower.bottom - lower.spacing:
                found.add(slot)
    return found


def _merge_grand_staff(parts: List[Part], part_clefs: Dict[int, Counter]) -> List[Part]:
    """Combine adjacent treble/bass parts into one two-staff piano part.

    When a score has two or three parts (piano, or voice + piano), a G-clef part
    immediately followed by an F-clef part is a grand staff rather than two
    independent instruments. MusicXML represents this as a single part with
    ``<staves>2</staves>``: the upper staff is staff 1 (treble), the lower is
    staff 2 (bass).
    """
    if len(parts) not in (2, 3):  # solo piano, or one line plus piano
        return parts
    for index in range(len(parts) - 1):
        upper = part_clefs.get(index, Counter())
        lower = part_clefs.get(index + 1, Counter())
        if not upper or not lower:
            continue
        if upper.most_common(1)[0][0] != "G" or lower.most_common(1)[0][0] != "F":
            continue
        upper_part, lower_part = parts[index], parts[index + 1]
        merged = Part(
            name="Piano",
            staves=2,
            clefs={
                1: upper_part.clefs.get(1, ("G", 2)),
                2: lower_part.clefs.get(1, ("F", 4)),
            },
        )
        count = max(len(upper_part.measures), len(lower_part.measures))
        for number in range(1, count + 1):
            measure = Measure(number=number)
            for staff_no, part in ((1, upper_part), (2, lower_part)):
                for source in part.measures:
                    if source.number != number:
                        continue
                    for note in source.notes:
                        note.staff = staff_no
                        measure.notes.append(note)
            measure.notes.sort(key=lambda n: (n.staff, n.source_x or 0))
            merged.measures.append(measure)
        return parts[:index] + [merged] + parts[index + 2 :]
    return parts


def recognise_document(
    source: str,
    beats = 4.0,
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
    unreadable_rests: List[dict] = []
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
    beats_arg = None if str(beats) == "auto" else float(beats)

    if str(source).lower().endswith(".pdf") and not pages and is_digital(source):
        from .vector_pdf import has_brace, score_from_pdf

        def _vector_has_brace(path: str) -> bool:
            return any(has_brace(path, page) for page in range(total))

        score = score_from_pdf(source, beats=beats_arg, fifths=None if str(fifths) == "auto" else int(fifths))
        clefs = {
            index: Counter({sign: 1})
            for index, part in enumerate(score.parts)
            for sign, _line in part.clefs.values()
        }
        if len(score.parts) == 2 and _vector_has_brace(source):
            clefs[1] = Counter(F=1)
        score.parts = _merge_grand_staff(score.parts, clefs)
        # Some engraving fonts are unknown to the vector reader. An empty
        # score is useless, so read those pages as images instead.
        if any(n.pitch != "REST" for p in score.parts for m in p.measures for n in m.notes):
            notes = sum(len(m.notes) for part in score.parts for m in part.measures)
            report = {
                "pages": [
                    {
                        "page": index + 1,
                        "source": "vector",
                        "staves": len(_vector_staves(source, index)),
                        "notes": 0,
                        "width": 612,
                        "height": 792,
                    }
                    for index in range(total)
                ],
                "page": 1,
                "parts": len(score.parts),
                "notes": notes,
                "ink": {},
                "threshold": 0.0,
                "candidates": [],
                "page_width": 612,
                "page_height": 792,
                "pencilled_candidates": 0,
                "unreadable_multi_rests": unreadable_rests,
                "reader": "vector",
                "time_beats": score.time_beats,
                "time_beat_type": score.time_beat_type,
                "key_fifths": score.key_fifths,
            }
            return score, report

    def _expand_multi_rests(converted, system, rest_boxes, spacing, width):
        """Split a multi-bar rest box into its number of silent bar segments."""
        bars = converted[system[0]].barlines
        extra: List[float] = []
        segments: List[List[float]] = []
        for left, right in zip([0.0] + bars, bars + [float(width)]):
            spans = [box for box in rest_boxes if left <= (box[0][0] + box[0][2]) / 2.0 < right]
            count = max((box[1] for box in spans), default=1)
            if count > 1 and right - left > spacing * 2:
                sub = [left + (right - left) * k / count for k in range(1, count)]
                extra.extend(sub)
                segments.append([left] + sub + [right])
        if not extra:
            return
        mid_y = (staves[system[0]].top + staves[system[0]].bottom) / 2.0
        for index in system:
            converted[index].barlines = sorted(set(converted[index].barlines + extra))
            for bounds in segments:
                converted[index].notes = [
                    n for n in converted[index].notes
                    if n.pitch != "REST" or not (bounds[0] <= n.x <= bounds[-1])
                ]
                for left, right in zip(bounds, bounds[1:]):
                    converted[index].notes.append(
                        RestNote((left + right) / 2.0, mid_y, "REST", 0.0, "quarter",
                                 False, False, 1.0, 0.0)
                    )

    parts: List[Part] = []
    part_clefs: Dict[int, Counter] = {}
    clef_octaves: Dict[int, Counter] = {}
    braced_slots: set = set()
    note_pages: dict = {}
    notes_per_part = 0
    page_report = []
    page_staves = {}
    system_sizes: list = []
    for page in indices:
        gray_page = deskew_warp(level_page(np.asarray(render_page(source, page=page, scale=scale).convert("L"))))
        page_staves[page] = _dedupe_staves(detect_staves_scan(gray_page, scale=1))
        system_sizes += [len(system) for system in group_systems(page_staves[page], gray_page)]
    parts_per_system = Counter(system_sizes).most_common(1)[0][0] if system_sizes else 1
    page_beats = []
    page_beat_types = []
    page_keys = []
    for page in indices:
        # Level the page once, so staves, detector and beams share coordinates.
        gray = deskew_warp(level_page(np.asarray(render_page(source, page=page, scale=scale).convert("L"))))
        staves = _dedupe_staves(detect_staves_scan(gray, scale=1))
        if not staves:
            page_report.append({"page": page + 1, "staves": 0, "notes": 0})
            continue
        spacing = float(np.median([staff.spacing for staff in staves]))
        detections = detector.detect_page(gray, staff_space=spacing)
        meter = infer_meter(detections)
        if meter:
            page_beats.append(meter[0])
            page_beat_types.append(meter[1])
        page_fifths = infer_key(detections) if str(fifths) == "auto" else int(fifths)
        if str(fifths) == "auto":
            page_keys.append(page_fifths)
        page_clef = infer_clef(detections) if clef == "auto" else clef
        converted = to_detections(
            detections,
            staves,
            gray,
            page_clef,
            page_fifths,
            include_rests=len(staves) > 1 or bool(clef_map),
            learned_durations=True,
            beam_min_fraction=SCAN_MIN_THICKNESS_FRACTION,
            max_beam_level=1,
        )
        for detection in converted:
            for note in detection.notes:
                if note.pencil_confidence >= ink_threshold:
                    base = "%s@%d,%d" % (note.pitch, round(note.x), round(note.y))
                    note_pages["%s,p%d" % (base, page + 1)] = page + 1
        # Measure grouping uses quarter-note capacity. When auto, prefer the
        # most common meter seen so far; fall back to 4/4 until one is found.
        if beats_arg is not None:
            selected_beats = beats_arg
        elif page_beats and page_beat_types:
            meter_counts = Counter(zip(page_beats, page_beat_types))
            beat_n, beat_d = meter_counts.most_common(1)[0][0]
            selected_beats = beat_n * 4.0 / beat_d
        else:
            selected_beats = 4.0
        for system in [group[:parts_per_system] for group in group_systems(staves, gray)]:
            braced_slots |= _braced_slots(detections, system, staves, gray.shape[1])
            _consensus_barlines(converted, system, staves, gray)
            _split_wide_gaps(converted, system, detections)
            auto = _auto_clefs(detections, [staves[i] for i in system], gray.shape[1])
            for slot, staff_index in enumerate(system):
                scheme = (clef_map or {}).get(str(slot)) or auto.get(slot)
                if not scheme:
                    continue
                chosen_clef = scheme.get("clef", "G")
                octave = scheme.get("octave", 0)
                clef_octaves.setdefault(slot, Counter())[(chosen_clef, octave)] += 1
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
                    part_clefs.setdefault(slot, Counter())[chosen_clef] += 1
            for staff_index in system:
                _apply_accidentals(converted[staff_index].notes, converted[staff_index].barlines)
                staff = staves[staff_index]
                _apply_ottava(
                    converted[staff_index].notes,
                    find_ottava(gray, staff.top, staff.spacing),
                    staff.spacing,
                )
            system_detections = [
                item
                for item in detections
                if any(
                    staves[staff_index].top - 4 * staves[staff_index].spacing
                    <= (item.xyxy[1] + item.xyxy[3]) / 2.0
                    <= staves[staff_index].bottom + 4 * staves[staff_index].spacing
                    for staff_index in system
                )
            ]
            known = [item.xyxy for item in system_detections if item.cls == "multiRest"]
            for staff_index in system:
                system_detections += [
                    Box("multiRest", 1.0, box)
                    for box in find_rest_bars(gray, staves[staff_index], known)
                ]
            inside, unclear = read_multi_rests(gray, system_detections, spacing)
            for box in unclear:
                entry = {"page": page + 1, "box": [round(float(v)) for v in box]}
                if entry not in unreadable_rests:
                    unreadable_rests.append(entry)
            _expand_multi_rests(converted, system, inside, spacing, gray.shape[1])
            for slot, measures in _system_measures(converted, staves, system, selected_beats, page + 1):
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

    chosen_meter = Counter(zip(page_beats, page_beat_types)).most_common(1)[0][0] if page_beats else None
    if beats_arg is None and chosen_meter:
        time_beats, time_beat_type = float(chosen_meter[0]), int(chosen_meter[1])
    elif beats_arg is None:
        # No meter detected: keep the historical 4/4 default rather than guess.
        time_beats, time_beat_type = 4.0, 4
    else:
        # Explicit numeric beat count. Beat type is unknown unless detected;
        # default to quarter-note beat (the existing CLI contract).
        time_beats = float(beats_arg)
        time_beat_type = 4
    chosen_key = int(Counter(page_keys).most_common(1)[0][0]) if str(fifths) == "auto" and page_keys else (0 if str(fifths) == "auto" else int(fifths))
    # Pitches carry the sounding octave; the clef has to say so (8va / 8vb).
    lines = {"G": 2, "F": 4, "C": 3}
    for slot, part in enumerate(parts):
        if clef_octaves.get(slot):
            sign, octave = clef_octaves[slot].most_common(1)[0][0]
            part.clefs = {1: (sign, lines[sign], octave)}
    for slot in braced_slots:
        upper = part_clefs.get(slot - 1)
        if upper and upper.most_common(1)[0][0] == "G":
            part_clefs[slot] = Counter(F=1)
    parts = _merge_grand_staff(parts, part_clefs)
    score = Score(
        parts=parts,
        key_fifths=chosen_key,
        time_beats=time_beats,
        time_beat_type=time_beat_type,
    )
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
        "unreadable_multi_rests": unreadable_rests,
        "time_beats": time_beats,
        "time_beat_type": time_beat_type,
        "key_fifths": score.key_fifths,
    }
    return score, report
