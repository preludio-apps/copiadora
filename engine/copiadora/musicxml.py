"""Read MusicXML into the small, flat form used by the benchmark scorer.

This is deliberately *not* Copiadora's internal score model. It is a comparison
format: enough structure to line up notes, durations, voices, staves and
measures between a reference transcription and an engine result.

Supported now: parts, measures, divisions, time signatures, voices, staves,
rests, chords, grace notes, cue notes, ties, dots. Tuplets are reduced to their
real duration in quarter notes.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Event:
    """One sounding note or rest, positioned in the score."""

    part: str
    measure: int
    voice: str
    staff: int
    pitch: Optional[str]  # e.g. "G4", "F#5"; None for rests
    quarters: float
    note_type: Optional[str]
    dots: int
    cue: bool
    grace: bool
    chord: bool

    @property
    def token(self) -> str:
        """Pitch used for comparison. Rests compare as ``REST``."""
        return self.pitch if self.pitch is not None else "REST"


@dataclass
class Measure:
    number: int
    beats: float  # actual filled length, in quarter notes
    expected_beats: Optional[float]  # from the time signature in force


@dataclass
class Part:
    id: str
    name: str
    measures: List[Measure] = field(default_factory=list)
    events: List[Event] = field(default_factory=list)


@dataclass
class Score:
    parts: List[Part] = field(default_factory=list)


_ALTER = {2: "##", 1: "#", 0: "", -1: "b", -2: "bb"}


def _pitch_string(note: ET.Element) -> Optional[str]:
    pitch = note.find("pitch")
    if pitch is None:
        return None
    step = pitch.findtext("step", "")
    alter = int(float(pitch.findtext("alter", "0")))
    octave = pitch.findtext("octave", "")
    return "%s%s%s" % (step, _ALTER.get(alter, "?%+d" % alter), octave)


def _beats_from_time(attributes: ET.Element) -> Optional[float]:
    time = attributes.find("time")
    if time is None:
        return None
    beats = time.findtext("beats")
    beat_type = time.findtext("beat-type")
    if beats is None or beat_type is None:
        return None
    if "/" in beats:
        beats = beats.split("/")[0]
    if "+" in beats:
        beats = sum(int(x) for x in beats.split("+"))
    return int(beats) * 4.0 / int(beat_type)


def _measure_number(text: Optional[str], fallback: int) -> int:
    if not text:
        return fallback
    digits = "".join(ch for ch in text if ch.isdigit())
    return int(digits) if digits else fallback


def parse(path: str) -> Score:
    root = ET.parse(path).getroot()
    if root.tag != "score-partwise":
        raise ValueError("only score-partwise MusicXML is supported: %s" % path)

    names: Dict[str, str] = {}
    for score_part in root.findall("./part-list/score-part"):
        names[score_part.get("id", "")] = score_part.findtext("part-name", "")

    score = Score()
    for part_el in root.findall("part"):
        part = Part(id=part_el.get("id", ""), name=names.get(part_el.get("id", ""), ""))
        divisions = 1.0
        expected_beats: Optional[float] = None

        for index, measure_el in enumerate(part_el.findall("measure"), start=1):
            number = _measure_number(measure_el.get("number"), index)
            attributes = measure_el.find("attributes")
            if attributes is not None:
                divisions = float(attributes.findtext("divisions", str(divisions)))
                beats = _beats_from_time(attributes)
                if beats is not None:
                    expected_beats = beats

            # MusicXML has one time cursor per measure: notes and <forward>
            # advance it, <backup> rewinds it. The measure's length is the
            # furthest point it reaches, so document order matters.
            position = beats_in_measure = 0.0
            for note in measure_el:
                if note.tag in ("backup", "forward"):
                    step = float(note.findtext("duration", "0")) / divisions
                    position += -step if note.tag == "backup" else step
                    beats_in_measure = max(beats_in_measure, position)
                    continue
                if note.tag != "note" or note.find("chord") is not None:
                    continue  # a chord pitch shares the previous onset
                grace = note.find("grace") is not None
                duration = 0.0 if grace else float(note.findtext("duration", "0")) / divisions
                part.events.append(
                    Event(
                        part=part.id,
                        measure=number,
                        voice=note.findtext("voice", "1"),
                        staff=int(note.findtext("staff", "1")),
                        pitch=_pitch_string(note),
                        quarters=duration,
                        note_type=note.findtext("type"),
                        dots=len(note.findall("dot")),
                        cue=note.find("cue") is not None,
                        grace=grace,
                        chord=False,
                    )
                )
                position += duration
                beats_in_measure = max(beats_in_measure, position)

            part.measures.append(
                Measure(number=number, beats=beats_in_measure, expected_beats=expected_beats)
            )

        score.parts.append(part)

    return score
