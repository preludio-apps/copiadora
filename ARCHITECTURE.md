# Copiadora — Architecture

The central design decision: **recognition and musical interpretation are
separate stages**, and **MusicXML is an export format, not the internal model**.

## 1. Principles

1. **Modular.** Recognition, interpretation, review and export are independent.
2. **Contextual.** A symbol only means something relative to its staff,
   measure, voice, instrument and neighbours.
3. **Uncertainty-aware.** Ambiguity is preserved, not resolved by guessing.
4. **Portable.** The engine must not depend on macOS or on the SwiftUI app.
5. **Offline.** All processing is local.

## 2. Pipeline

```
PDF / image
   ↓  document import
Image processing
   ↓
Page & staff analysis
   ↓
Symbol recognition
   ↓
Musical interpretation
   ↓
Internal score representation
   ↓
Validation & uncertainty analysis
   ↓
User review & correction
   ↓
MusicXML export
```

Every stage produces inspectable, testable data. No stage may reach around
another to "fix" the output.

## 3. Document import

Accepts PDF, scanned pages, photographs and single images; converts PDF pages
to images. Preserves page order, dimensions, resolution and metadata. The
original file is read-only and never modified.

## 4. Image processing

Grayscale, contrast, noise reduction, deskew, perspective, background
normalisation, page bounds. Must not destroy thin staff lines, dots, ledger
lines or small accidentals. The original image stays available for comparison.

## 5. Page and staff analysis

Page bounds; systems; staff lines and spacing; measure boundaries; part and
instrument organisation; relationships between staves. Must handle single
staves, grand staves, orchestral systems, choral layouts and dense educational
arrangements.

Staff geometry is the coordinate system every later stage relies on.

## 6. Symbol recognition

Detects notation symbols *with attributes*, not meaning: noteheads, stems,
flags/beams, rests, clefs, accidentals, key and time signatures, barlines,
dots, ties/slurs, tuplets, articulations, dynamics, repeats/endings, text and
instrument labels.

Each detection carries location, shape, confidence and staff relationship.
The recogniser does **not** decide pitch or duration.

Model strategy: evaluate existing open-source models as foundations
(Copista family, Apache-2.0; ONNX conversions). The final runtime choice
balances accuracy, portability, size and licence.

## 7. Musical interpretation

Converts symbols into musical events.

**Pitch** — clef-relative staff position, key signature, measure-scoped
accidentals; preserve *written* pitch and instrument transposition separately
from concert pitch.

**Rhythm** — durations, dots, ties, beams, tuplets, simultaneous voices,
measure completeness.

**Structure** — measures and barlines, clef/key/time changes, repeats and
endings, cross-system and cross-page relationships.

**Cue notes** — represented separately from the principal line, kept visible,
never promoted to ordinary playable notes. Classification uses notehead size,
instrument labels and musical context together — never a single global size
threshold.

**Grace notes and ornaments** — retain their distinct properties.

### Handwritten / pencilled material

Some sources (notably the Blue Danube part) contain notes and markings added
in pencil. These are **not** the printed score and must not be silently merged
into it or silently discarded.

The system must:

1. Detect likely handwritten ink from image evidence — mid-grey, variable
   stroke density, pressure variation and stroke width, contrasted with the
   uniform dark ink of printing. Confidence is reported, not a hard verdict.
2. Keep handwritten candidates separate from printed notes in the internal
   score, with source coordinates so the original region can be highlighted.
3. Ask the user whether to include, ignore or keep them as annotations. No
   pencilled note enters the MusicXML without approval.
4. Remember the decision for that source region within the session, so review
   is not repeated indefinitely.

This is a provenance decision, not a musical correction: pencilled notes may be
a performer's own corrections and may well be correct, but the user decides.

The engine-side hook is `copiadora/review.py`. `apply_decisions` withholds every
unapproved pencilled note from MusicXML, writes a report of stable note ids and
pending candidates, and applies `include` / `ignore` / `annotate` decisions
supplied by the caller. The desktop UI will render that report as the approval
prompt; the engine never guesses.

## 8. Internal score representation

The authoritative model. MusicXML is generated *from* it.

Contains: pages and systems; instruments and parts; staves and voices;
measures; notes and rests; written pitches; transposition; rhythmic values;
accidentals; ties and slurs; dynamics and articulations; cue-note status;
text and annotations; source-image coordinates; recognition confidence;
uncertainty and validation results.

Every element keeps a link back to its source region wherever practical, so the
review UI can highlight it. The model distinguishes **detected** facts from
**inferred** ones.

## 9. Validation and uncertainty

Checks measure durations, accidental consistency, rhythmic groupings, staff
assignment, unresolved ties, ambiguous noteheads, uncertain classes and
possible cue-note errors.

Categories: recognition uncertainty, musical inconsistency, missing
information, strongly suspected error. An unusual-but-valid passage is not an
error. Every flag explains *why* it needs review.

## 10. Review and correction

Side-by-side original/recognised view, optional overlay, highlighted
uncertainty, selection, user-approved corrections, region reprocessing.
Corrections are never overwritten by later processing. The source–result link
is preserved throughout.

## 11. MusicXML export

Preserves parts and instruments, written pitch and transposition, measures and
voices, rhythms, accidentals, ties/slurs, cue distinctions, dynamics and
articulations, repeats and structure. Output is validated before export.
MuseScore compatibility is a target, not a dependency.

## 12. Application

Swift + SwiftUI. Owns import, progress, review, correction, export and local
project files. Talks to the engine over structured JSON through a defined
process boundary. The engine can be replaced without rebuilding the app.

## 13. Portability

macOS 15+, Apple Silicon first. Platform-specific UI and packaging stay
separate from recognition, interpretation and MusicXML generation so Linux and
Windows ports are feasible without rewriting the core.

## 15. Decision log

**2026-12-09 — Reuse policy.** Copiadora is its own application and its own
recognition pipeline: architecture, interface, internal score model, correction
workflow and MusicXML exporter are ours. Reusing Copisteria's Apache-2.0 models
or code is permitted where they prove useful and attribution is preserved; it is
not a dependency that dictates the product. Every Copisteria-derived component
stays behind the modular boundary so it can be replaced later.

**2026-12-09 — Benchmark first.** Recognition results are scored by
`engine/copiadora/benchmark.py` against reference transcriptions, not judged by
eye. Metrics are reported per category so a strong average cannot hide a broken
rhythm or cue-note layer.

## 16. Open questions

- ONNX Runtime vs Core ML vs native.
- Copista-derived weights vs a separately trained detector.
- How much preprocessing is safe.
- Separate staff and symbol models?
- MusicXML writer/library choice.
- Internal representation of cue notes and other special notation.
- Model size vs accuracy trade-off.

Resolve each with a prototype, then record the decision here.
