# Copiadora — Roadmap

Guiding rule: **prove recognition before building the interface.** Every phase
ends with a testable result, not a feature count.

## Phase 0 — Foundation (complete)

Repository, architecture, licensing, dependency register, roadmap, benchmark,
licence texts, test-score policy.

**Done when:** the project has a documented architecture, a clear licence
policy, and a reproducible benchmark with at least one reference transcription.

## Phase 1 — Recognition prototype (in progress)

Priority: highest. Purpose: establish whether Copiadora can read real notation
well enough to justify the rest.

- Test material: clean digital, clean scan, degraded scan, photo; single-staff,
  grand-staff, chamber/orchestral part, band, choral, educational.
- Difficult features: dense notation, multiple voices, accidentals, ties,
  tuplets, grace notes, cue notes, transposition, handwriting.
- Evaluate Copista-family detection weights and ONNX conversions as starting
  points; keep the pipeline ours.
- Prototype must: load a PDF/image, prepare the page, detect staves and systems,
  detect basic symbols, locate noteheads, attach symbols to staves, interpret
  basic pitch and rhythm, emit a structured result.

**Done when:** useful recognition on representative scores, and the prototype
identifies its own uncertain results. Command-line testing is sufficient.

## Phase 2 — Interpretation and internal model

- Clef-aware pitch; key signatures and accidentals; durations; dots, ties,
  beams; tuplets; voices; measure boundaries; written pitch; transposition;
  cue vs ordinary notes; grace notes; repeats/endings; source coordinates;
  confidence and uncertainty.

**Done when:** the internal model can describe a real passage without depending
on the recognition model or on MusicXML.

## Phase 3 — MusicXML export and validation

- Generate MusicXML from the internal model; preserve parts, written pitch,
  transposition, rhythms, voices, ties, slurs, accidentals, tuplets, cue
  distinctions; validate; open cleanly in MuseScore.

**Done when:** representative passages export and open as editable scores
without losing essential musical information.

## Phase 4 — Desktop application

SwiftUI shell; PDF/image import; progress; original and recognised views;
project handling; engine integration; export.

**Done when:** a user can import, recognise, inspect and export without
Terminal or developer tools.

## Phase 5 — Review and correction

Side-by-side and overlay; uncertainty highlighting; warnings navigation;
note/rhythm correction; cue-note review; preserve corrections; revalidate;
re-export.

**Done when:** users can find errors, correct them and export the approved
result without altering the source.

Additional requirement: classify likely pencilled/handwritten material and ask
the user whether to include it, ignore it or keep it as an annotation. No
pencilled note enters the MusicXML without approval, and the decision is
remembered for that source region within the session. See `ARCHITECTURE.md`.

## Phase 6 — Packaging

One DMG; self-contained; no user-installed Python, Homebrew or Java; offline;
third-party notices included; unsigned-build instructions documented.

**Done when:** a clean Apple Silicon Mac installs and runs from a single
download.

## Phase 7 — Later

Linux, Windows, historical notation, handwriting, unusual notation,
multi-instrument scores, further text recognition, documented model training.

## Development rules

- No full interface before the engine is proven.
- No endless testing of another project instead of building ours.
- No third-party component before its licence is reviewed.
- No silent correction of uncertain notation.
- Never sacrifice written pitch or transposition for easier export.
- Never treat cue notes as ordinary playable notes.
- Keep recognition modular and replaceable.
- Test on real scores, not only synthetic ones.
- Record significant technical decisions.
