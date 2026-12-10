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

## Control score (exact ground truth)

`tests/scores/control_engraved.musicxml` is an authored 4-measure score with
exact durations: quarters, eighths, sixteenths, a dotted quarter, half and whole
notes, in G major. It was engraved to PDF with MuseScore's command-line
`mscore -o` (the PDF itself is gitignored). Unlike the other references, this one
contains no OMR-derived guesses.

Measured with the ONNX detector + bridge at a high-resolution render:

```
slots: 14   missing: 0   extra: 0
written pitch:  100.0%
duration:       100.0%
both:           100.0%
measure length: 100.0%  (4/4 measures)
```

Pitch and duration are now exact on the control score, including ledger-line
notes, F♯4, sixteenths, the dotted quarter and the flagged eighth. The flagged
eighth is inferred from meter (a single unbeamed quarter overshooting by half a
beat) and marked `inferred` in the internal model — it is not a visual flag
detection. Two half-note durations in the authored reference were wrong and
were corrected. The beam ink threshold of 0.5 stops lyric text being read as
beams on the clean reference.

## Status

- Documents identified and inspected.
- Reference transcriptions: *Au Clair de la Lune*
  (`tests/scores/au_clair_de_la_lune.musicxml`) — **verified** against
  `tests/source-pdfs/Recorder Grade 4.pdf`, page 6, by reading staff geometry
  and notehead centres for both staves and both systems, including open
  noteheads and the repeat. Both recorder parts, all 8 measures, lyrics and the
  repeat agree.
- Jingle Bells passage: `tests/scores/jingle_bells_m27_31.musicxml`,
  5 measures (2/4) of the beamed section on page 1, derived from HOMR output and
  visually checked against the image (note order, beams, key signature and the
  final half note). It is a **provisional** reference, not an independent
  transcription.
- Blue Danube: no trustworthy reference yet. HOMR reads the 3/8 opening as
  repeated E4 notes with two quarter rests per bar; the ONNX detector reports
  different staff positions on the same notes, and the degraded scan makes a
  confident manual reading impossible without further work. The page also
  contains **pencilled-in notes**. A reference for this source must record which
  notes are printed and which are handwritten, and record the user's decision
  for each, rather than reducing them to one undifferentiated note list.
  A labelled calibration set exists at `tests/labels/blue_danube_p1_ink.json`
  (31 pencilled, 40 printed noteheads on pages 1-3); scores and limits are in
  `docs/DIAGNOSTICS.md`.

Because engine measure boundaries do not match the reference, use
`copiadora score REFERENCE RESULT --flatten` for these excerpts. It compares
notes in document order and reports sequence accuracy, not structural accuracy.

## First prototype result (2026-12-09)

`copiadora recognise ... --page 5 --staves 4,5,6,7` scored against the verified
reference:

```
slots: 46   missing: 0   extra: 0
written pitch:  100.0%
duration:       100.0%
both:           100.0%
measure length: 100.0%  (16/16 measures)
```

This is a **narrow** result. It holds only because the source is a clean digital
score, the staves were selected by hand, treble clef was supplied, and the
passage contains no rests, accidentals, beams, ties or cue notes. Key signature
and lyrics are not detected. Every one of those limitations is listed so the
result cannot be mistaken for a general OMR claim.

Next measurements: the same passage with key/lyrics removed from the reference,
then the Jingle Bells and Blue Danube passages, where the limitations above will
show up as real errors.

## Scans (2026-12-09)

The pipeline was run on both scans. It found 3 of 7 systems on Jingle Bells with
implausible note counts (28–51 per staff), and **zero** staves on Blue Danube.
Full measurements, the parameter sweep, and the reason the next component is
preprocessing + robust staff detection are in `docs/DIAGNOSTICS.md`.

### Jingle Bells excerpt — both detectors (2026-12-09)

Scored with `--flatten` against the provisional 5-measure reference (15 notes):

| Detector | Pitch | Duration | Both | Extra |
| --- | --- | --- | --- | --- |
| Classical (stems/density) | 13.3% | 0.0% | 0.0% | 7 |
| Copista ONNX + bridge, before key/beams | 33.3% | 13.3% | 13.3% | 15 |
| Copista ONNX + bridge, `--key -1` + beams | 33.3% | **46.7%** | 6.7% | 15 |
| Same, restricted to passage (`--passage`) | **93.3%** | 0.0% | 0.0% | **0** |
| Passage + include both flagged notes | **100.0%** | **86.7%** | **86.7%** | **0** |

The two withheld notes were flagged as possibly pencilled (`pencil` 0.70 and
0.89) by the ink detector on this scan — a false positive here. Approving them
through the normal decision file restored all 15 notes. A MusicXML export bug
was also fixed: key/time/divisions attributes were written only when a measure
was numbered 1, so excerpts starting at measure 2 had no divisions and every
duration was misread.

Key signatures (`--key`, applied to written pitch) and a beam detector were
added; a MusicXML export bug that truncated sub-beat durations to zero was also
fixed (divisions are now 4). Duration accuracy on this excerpt rose from 13.3%
to 46.7% while the clean reference stayed at 100%.

Pitch remains at 33.3% because the flattened note sequences are misaligned by
extra detections, and "both" falls as a consequence. Flags, sixteenths and
automatic key detection are still missing. These numbers are provisional because
the reference itself is HOMR-derived.

## Blue Danube provisional reference

`tests/scores/blue_danube_walzer.musicxml` covers five 3/4 measures on page 1
(measures 9-13): printed E4 quarter plus two quarter rests in each. The printed
notes were taken from HOMR and checked for staff position; pencilled noteheads
are deliberately excluded pending approval and are labelled in
`tests/labels/blue_danube_p1_ink.json`.

Scored with `--flatten --notes-only` (rests excluded, since rest detection is
not implemented) and with all pencilled candidates set to `ignore`:

```
slots: 5   missing: 0   extra: 2
written pitch:  80.0%
duration:       80.0%
both:           80.0%
```

The two extra notes are printed notes from outside the selected passage; the
engine does not yet detect rests. This is a provisional reference, not a
verified ground truth.

Rest detection is implemented behind `recognise-model --rests` and fills exact
durations from the remaining measure length, marked `inferred`. It is off by
default: on the control and clean references it introduced false rests and
broke scores, so it is not enabled until rest detection is reliable. The Blue
Danube reference still scores poorly with it enabled because the detector emits
duplicate rest marks and misses one pencilled note.

## Degraded control (robustness probe)

`copiadora prepare-control` also writes a skewed, blurred and noisy render of
the exact control score. Scored with rests excluded:

```
written pitch:  100.0%
duration:        85.7%
```

All noteheads are found with correct pitches, but beam levels collapse under
blur/noise, so most durations are wrong. This isolates beam detection as the
next robustness target; it is recorded with a zero accuracy threshold so the
daily check keeps passing while the gap is visible in the results.
