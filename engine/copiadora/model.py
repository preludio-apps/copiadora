"""Copiadora's internal score model.

This is deliberately independent of both the recognition engine and MusicXML.
MusicXML is generated *from* this model by :mod:`copiadora.export`.

Fields for confidence and source coordinates are present from the start so the
review interface can highlight uncertain notes later without a format change.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Note:
    pitch: str
    quarters: float
    note_type: str
    dot: bool = False
    voice: int = 1
    tuplet: bool = False
    confidence: float = 1.0
    pencil_confidence: float = 0.0
    source_x: Optional[float] = None
    source_y: Optional[float] = None
    source_box: Optional[List[float]] = None
    cue: bool = False
    cue_confidence: float = 0.0
    page: int = 1
    inferred: bool = False
    staff: int = 1
    chord: bool = False  # shares the onset of the note before it
    grace: bool = False  # ornament that takes no time in the bar
    ottava: bool = False  # under an 8va line; pitch already raised


@dataclass
class Measure:
    number: int
    notes: List[Note] = field(default_factory=list)
    complete: bool = True


@dataclass
class Part:
    name: str
    measures: List[Measure] = field(default_factory=list)
    transpose_fifths: int = 0
    transpose_octave: int = 0
    staves: int = 1
    clefs: Dict[int, tuple] = field(default_factory=dict)


@dataclass
class Score:
    title: str = ""
    key_fifths: int = 0
    time_beats: float = 4.0
    time_beat_type: int = 4
    parts: List[Part] = field(default_factory=list)

    @property
    def measure_quarters(self) -> float:
        return float(self.time_beats) * 4.0 / float(self.time_beat_type)
