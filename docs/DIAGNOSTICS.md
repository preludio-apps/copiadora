# Recognition diagnostics — first three sources

Date: 2026-12-09. Engine: `Copiadora` at commit `3351c04`, rendered at scale 3
(~216 DPI), default settings unless stated.

## Result table

| Source | Staves found (default) | Notes detected | Barlines | Assessment |
| --- | --- | --- | --- | --- |
| Recorder page 6 (clean digital) | **8 / 8** (exact) | 46, all correct | 4 per system | 100% pitch, duration, measure length |
| Jingle Bells page 1 (ordinary scan) | **3** (page has 7 single-staff systems) | 28–51 per staff (implausibly high) | 0–2 per staff | unusable |
| Blue Danube page 1 (difficult scan) | **0** | none | none | total failure |

## Test A — clean digital

The current pipeline works: projection-based staff lines, stem-based noteheads,
ellipse-density filled/open classification, barline-derived measures. No change
needed. It must stay as the regression baseline.

## Test B — ordinary scan

**Staff detection.** The projection threshold is tuned for lines spanning at
least 50% of page width. This scan's systems are shorter and unevenly inked, so
most are missed. A parameter sweep shows how unstable the heuristic is:

| Threshold | Coverage | Staves found |
| --- | --- | --- |
| 160 | 0.50 | 3 |
| 160 | 0.15 | 6 |
| 190 | 0.50 | 4 |
| 220 | 0.30 | **7** |
| 220 | 0.50 | 6 |

The correct answer varies with arbitrary parameters. That is not a detector; it
is a lucky setting.

**Noteheads.** At threshold 220 / coverage 0.3, staves are found, but the symbol
stage reports 28–51 notes per staff, mostly classified as half notes. The
density test (dark fraction inside a fixed 18×12 ellipse) was calibrated on the
clean score. In the scan the noteheads are smaller and lighter, so filled
quarters fall below the threshold, and stems of accents, articulations and
handwriting are accepted as notes.

**Barlines.** 0–2 per staff instead of one per measure, because the vertical
dark-run threshold is set relative to staff height on clean lines.

## Test C — difficult scan

Default staff detection finds **zero** staves. The scan is skewed by roughly
0.5–3°, inked unevenly, and contains handwritten marks; horizontal projection
never produces five clean, parallel rows. No downstream stage can run.

## Prototype for the next detector

A Hough-transform probe (`cv2.HoughLinesP`) finds many long, near-horizontal
segments even on these scans:

- Jingle Bells: **127** clusters of near-horizontal segments longer than 120 px
- Blue Danube: **168** clusters
- Recorder: **62** clusters

The segments carry angle and intercept, so a staff can be recovered by
clustering on `(angle, y-intercept)` and grouping five lines with consistent
spacing — instead of asking one global row to be dark across the page. This
also yields a measured skew angle for deskewing.

## Decision

**Build preprocessing + a robust staff detector next**, before any more pitch
or interpretation work.

1. Estimate and correct page skew from the Hough segments.
2. Detect staff lines from segment clusters, not whole-row projections.
3. Group into five-line staves by modal spacing.
4. Recalibrate notehead size and density **locally**, from the detected staff
   spacing, and reject candidates that are part of larger glyphs.

Nothing in the interpretation layer can compensate for missing staves, so this
is the highest-value next component. Constraint: Test A must remain at 100%.

## After robust detection (implemented)

`detect_staves_robust` deskews from Hough segments, groups line segments by
intercept, searches for five equally spaced lines, merges duplicates, then snaps
each line to the centre of its dark rows.

| Source | Staves before | Staves after | Notes after | Durations |
| --- | --- | --- | --- | --- |
| Recorder p6 | 8 / 8 | **8 / 8** (lines within 1 px) | 46, all correct | 100% |
| Jingle Bells p1 | 3 | **8** | 17, 11, 9, 22, 16, 16, 8, 14 | still wrong (nearly all "whole") |
| Blue Danube p1 | 0 | **9** | 4, 8, 7, 6, 5, 11, 7, 4, 5 | still wrong |

The staff-detection bottleneck is fixed and the clean regression holds at 100%.
The remaining scan failures have moved downstream: the notehead fill test and
vertical-centre estimate are calibrated at ~9.5 px per staff step, while these
scans have ~5–6.5 px. Local scaling reduced the error but dark density at a
notehead centre still falls below the fill threshold, so filled and open
noteheads are not separated. That is now the specific next component — not
staff geometry.

## Notehead calibration attempts (same day)

Three changes were tried and measured; the clean page had to stay at 100%.

1. **Scale-relative ellipse and stem thresholds.** Staff counts stayed correct,
   but density at the estimated note centre fell to 0.0–0.5 on the scans and
   almost every note was classified as a whole note.
2. **Peak-based vertical centre and a higher stem floor.** The clean page fell
   to 97.8% pitch / 93.5% duration, and scan note counts got worse. Reverted.
3. **Background normalisation before detection.** No improvement: Jingle Bells
   produced 103 notes, 89 of them "whole"; Blue Danube 51 notes, 47 "whole".

Visual inspection explains why. The Jingle Bells passage at measure 41 uses
beamed eighths, dotted notes, staccato dots and accents. Even with perfect
notehead detection, the current duration model (quarter / half / whole from a
hollow-vs-filled test) cannot represent that music. This is not a threshold
problem.

## Decision (updated)

The next recognition component is a **scale-invariant symbol detector**:
evaluate the Apache-2.0 Copista detector (ONNX conversion) behind Copiadora's
internal score model, as allowed by the recorded reuse policy. Keep the
projection/stem detector for clean scores, where it scores 100% and is exactly
explainable. Add beam/flag decoding before trusting any scan's durations.

## Copista ONNX detector (implemented, not yet integrated)

`copiadora detect` now runs the Apache-2.0 Copista 2M ONNX detector
(`copista-2m-trunk`, `copista-2m-verifier`, `copista-meta.json`) and returns
class, confidence, box and note/rest attributes. Provenance and notices are in
`DEPENDENCIES.md` and `docs/third-party/`; the weights are gitignored.

Per-staff note detections (clean page expected 11 / 11 / 11 / 13):

| Source | Notes per staff (model) | Assessment |
| --- | --- | --- |
| Recorder p6 | 11, 11, 10, 11 | close, but the classical detector is exact |
| Jingle Bells p1 | 16, 2, 5, 28, 0, 22, 5, 0 | promising on some systems, misses others |
| Blue Danube p1 | 4, 6, 12, 12, 0, 1, 7, 7, 11 | noisy and incomplete |

The model produces duration classes (`note_eighth`, `note_quarter`,
`note_long`, ...) and staff-position attributes, but its output is not yet
mapped into Copiadora's internal model, and its scan boxes do not line up with
the current staff geometry everywhere. Keep it as an alternative detector; do
not replace the 100%-scoring clean pipeline with it yet.

## Model detections mapped into the score (implemented)

`model_bridge.py` uses the detector's `staff_position` attribute for pitch
(0 = B4 in treble, each step = one diatonic step) and a locally calibrated
filled/open test (Otsu on notehead-box dark density) for duration. Barline
detections supply measure boundaries.

`copiadora recognise-model ... --staves 4,5,6,7` on the clean reference scores:

```
slots: 46   missing: 1   extra: 0
written pitch:  97.8%
duration:       97.8%
both:           97.8%
measure length: 93.8%  (15/16 measures)
```

The classical detector remains exact at 100%; the model bridge is close but
misses one note. On the scans it produces plausible note counts (Jingle Bells
16, 2, 5, 30, 0, 23, 5, 0; Blue Danube 6, 6, 12, 14, 0, 2, 7, 7, 11), but
there is no reference transcription for those passages yet, so those numbers are
not accuracy scores.

Remaining limits: the evidence model (which resolves the detector's noisy
duration classes) has not been ported; single beams are decoded, but flags,
sixteenth beams and automatic key detection are not; staff-to-part pairing is
still supplied by hand.

### Jingle Bells passage selection

Restricting detections to the passage's horizontal span (`--passage`) removed
all extra notes. Two notes were then withheld by the ink approval layer (false
positives on this scan); with an explicit `include` decision for both, the
excerpt scores **100% pitch, 86.7% duration, 86.7% both, 0 missing, 0 extra**.
This shows the earlier low scores were mostly *passage alignment* plus the ink
approval default, not recognition. Remaining duration error is one dotted note.

Barline filtering also improved: the detector emits short, wide `barLine_single`
marks that are beams/rests; requiring a barline to be tall and narrow removed
false boundaries and produced the correct five measures.

On scans, a measure containing only rests inferred from an empty barline span
(no rest glyph was detected) and immediately followed by a note-bearing measure
is merged into that following measure. This keeps notes in their true measure
when a spurious boundary splits a rest lead-in; rests backed by a detected glyph
are never merged. The merge is structural inference, not a correction of written
pitch or duration.

The remaining dotted-note discrepancy in that excerpt is **not** treated as an
engine bug. The reference came from HOMR and is internally inconsistent (its
durations do not sum to the 2/4 meter), and the dots visible in the image are
staccato marks above the noteheads. The engine is not tuned to that suspect
value.

An exact authored control score (see `tests/BENCHMARK.md`) now scores **100% on
pitch, duration and measure length**. Beam levels are decoded, beams are
searched inside the staff, and a flagged eighth is inferred from meter and
marked as inferred rather than guessed silently. Two incorrect durations in the
authored reference were fixed. A beam-ink threshold of 0.5 stopped lyric text
being read as beams, keeping the clean reference at 97.8%.

### Blue Danube pencilled material

The Blue Danube pages contain notes added in pencil. They must not be silently
accepted or silently dropped: the architecture now requires a handwritten-ink
confidence, separation from printed notes, and an explicit user decision to
include, ignore or annotate. This also explains part of the disagreement
between HOMR and the ONNX detector on that source.

**Prototype flag (not a decision).** `ink.py` measures the grey fraction of
local ink relative to a ring of surrounding paper, producing `pencil` in
`copiadora detect --json` and `pencil_confidence` on internal notes. At a
provisional threshold of 0.45:

| Source | Note detections flagged |
| --- | --- |
| Recorder p6 (clean) | 0 / 81 |
| Jingle Bells p1 | 17 / 108 |
| Blue Danube p1 | 35 / 190 |

The clean page producing zero flags and the two scans producing some is
encouraging, but those counts alone are not calibration.

**Calibration set:** 71 noteheads across Blue Danube pages 1-3 were labelled
by ink density in 3–4x zoom crops — 31 pencilled and 40 printed — in
`tests/labels/blue_danube_p*_ink.json`. Page 1
covers the cue-note and 3/8 passages; page 2 uses only extreme-density cases,
with ambiguous mid-grey marks excluded. At threshold 0.45:

| Label | Score range |
| --- | --- |
| printed (40) | 0.04 – 0.28 |
| pencil (31) | 0.70 – 1.00 |

All 71 are classified correctly, and the two groups are well separated. This
is still a single-page, author-labelled set, so it validates the signal but not
generalisation. Nothing is included or excluded on the basis of this score; a
regression test now checks the separation. Page 2 contains grey smudges beside
printed noteheads whose status is ambiguous, so it was deliberately not labelled
rather than guessed.

End-to-end approval check on Blue Danube staff 2: four pencilled notes were
listed as pending and withheld from MusicXML (8 notes exported). Supplying
`include` for one and `ignore` for another produced a report of
`include: 1, ignore: 1, pending: 2` and exported 9 notes. The engine applied the
decisions literally and made no choice of its own.

### Piano grand staff and measure numbering

Voice-plus-piano scans previously exported as three unrelated single-staff
parts (`P1`, `P2`, `P3`), which is neither standard MusicXML nor comparable to
a two-part reference: the entire bass staff was invisible to positional
scoring. A three-part score whose slots 1 and 2 are G-clef followed by F-clef
is now emitted as one two-staff Piano part (`<staves>2</staves>`, treble
`<clef number="1">` and bass `<clef number="2">`, notes tagged `<staff>1</staff>`
or `<staff>2</staff>`). The MusicXML reader measures multi-staff bars by the
longest staff rather than summing parallel staves, and the benchmark normalises
small uniform measure-number offsets (0-based vs 1-based conventions) before
positional scoring. This raised `gentle_donkey_scan` note accuracy from 0.255
to 0.523 and measure length to 1.000, with no regression on other scans.
