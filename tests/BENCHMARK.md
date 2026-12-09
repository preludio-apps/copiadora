# Copiadora — Initial recognition benchmark

One central question: **can Copiadora convert real printed notation into an
accurate, editable musical representation?**

The first collection is deliberately small: three image conditions, three
musical situations, no large testing project.

## Test A — Clean printed score

- File: *Recorder Grade 4.pdf* — *The Recorder Resource 1, Duet Parts*
- Excerpt: page 6, "7. Au Clair de la Lune"
- Two soprano-recorder staves, treble clefs, G major, 4/4, French lyrics,
  repeated section, "2 bar intro" annotation.
- Purpose: baseline under favourable conditions; separates symbol, staff,
  pitch and rhythm errors.

## Test B — Ordinary scan

- File: *Jingle Bells Trumpet 2.pdf* — *Jingle Bells Fantasy*, B♭ Trumpet 2
  (Pierpont / arr. John Wasson), two pages.
- Scanned print, handwritten marks, long and multi-measure rests, meter changes,
  accidentals, ties, slurs, articulations, dynamics, dense passages.
- Purpose: ordinary scanning; structure across a longer orchestral part. Watch
  measure numbering, rests, meter changes, rhythmic completeness.

## Test C — Difficult scan

- File: *Blue Danube Trumpet 2.pdf* — *An der schönen blauen Donau*,
  Trumpet II in F (J. Strauss II), three pages.
- Uneven contrast, damaged areas, handwriting, dense notation, multiple
  sections, cue notes with instrument labels, repeats/endings, transposition.
- Purpose: difficult source material while preserving musical meaning. Watch
  cue-note classification, written vs concert pitch, instrument labels, rests,
  measure boundaries.

## Evaluation categories

**Image/layout** — page, staff-line, system and staff detection; measure
boundaries.
**Symbols** — noteheads, rests, clefs, keys, accidentals, stems/beams, dots,
ties/slurs, articulations, dynamics, text/labels.
**Interpretation** — pitch, written pitch, duration, measure, voice, accidental
scope, ties/tuplets, cue notes, transposition.
**Export** — valid MusicXML, part structure, written pitches, rhythms, notation
preservation, opens in MuseScore.

## Measurement

Measure each category separately: precision/recall/F1 for symbols; exact
written-pitch accuracy; exact duration accuracy; correct measure completeness;
correct part/staff/voice assignment; cue-note classification; transposition
correctness; export validity.

A combined score may exist later but must not hide weak categories. Recognising
most noteheads while producing wrong rhythms is not success.

## Ground truth

Preferred, in order: original MusicXML; reliable existing digital notation; a
manually verified transcription of a selected passage.

A PDF alone cannot support automated scoring. References must preserve written
pitch, transposition and cue status where applicable.

## Procedure

Process the file → save output → compare to reference → compute metrics →
record errors and uncertainty → find causes → make targeted fixes → repeat.

Source files and references never change. Keep results per prototype version so
improvements and regressions are visible.

## Error classification

Image processing · staff/layout · symbol detection · symbol classification ·
musical interpretation · contextual inference · MusicXML export.

The cause matters: a pitch error from bad staff detection has a different fix
from one caused by accidental handling.

## Uncertainty

Score the system on knowing when it is unsure. Flag when a symbol is ambiguous,
several readings are plausible, context conflicts with the image, staff/measure
assignment is uncertain, or cue classification is unresolved.

**No credit for a silent guess that happens to be right.**

## Initial scope

The first prototype need not process all three documents. Target passages:
Recorder page 6; a representative passage from Jingle Bells page 1; the Blue
Danube opening including cue notes. Expand after the pipeline works.

## Status

- Documents identified and inspected.
- Reference transcriptions: *Au Clair de la Lune*
  (`tests/scores/au_clair_de_la_lune.musicxml`) — **verified** against
  `tests/source-pdfs/Recorder Grade 4.pdf`, page 6, by reading staff geometry
  and notehead centres for both staves and both systems, including open
  noteheads and the repeat. Both recorder parts, all 8 measures, lyrics and the
  repeat agree.
- Next: establish references for the Jingle Bells and Blue Danube passages.
