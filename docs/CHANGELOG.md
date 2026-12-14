# Copiadora changelog

## Unreleased

- Auto meter/key: digital PDF conversion reads SMuFL time-signature glyphs and
  key signatures; scan conversion reads detector `meterSig_*` and key classes.
  `--beats`/`--key` accept `auto`; defaults remain `4`/`0` (opt-in). Explicit values still win.
  MusicXML exports the detected beat type and review/fill logic uses quarter-note
  measure capacity.
- Packaging: ship only the engine's Python runtime closure, excluding HOMR
  (AGPL-3.0) and other development-only packages; bundle the Copista 2m models
  only; copy every bundled licence text and generate a versioned inventory.
  Verified the app and engine run from the DMG with a fake HOME and system
  Python hidden.
- Desktop correction flow: measure-length flags, per-measure note listing and
  explicit pitch/length edits; finalise re-applies the saved decisions and
  corrections before export. Handwritten notes without a decision block export.
- Added beats-per-measure and key-fifths fields to the app, and a CLI `notes`
  command that lists a measure in correction order.
- Fixed broken classical `recognise` command, benchmark path resolution,
  cross-page decision IDs, per-page review geometry, absent file importer,
  stale save dialog timing, and ignored cue/page fields in score builders.
- Made key inference, fractional rests, composite meters and time-beats safer.
- Removed hardcoded dev Python path and process-specific temp files.

## 0.2.0.dev0

- ONNX Copista detector, internal score model, MusicXML export.
- Staff detection for clean and scanned pages; deskew and Hough grouping.
- Notehead, pitch, beam-level, barline, measure and rest interpretation.
- Handwritten-ink confidence, label sets and approval hook.
- Automatic key/clef inference and system/part selection.
- SwiftUI ink-review panel and unsigned development DMG script.
- Repeatable benchmark runner with thresholds and decision files.

Measured: control and Blue Danube excerpts 100% on pitch/duration/measures;
clean recorder excerpt 97.8%. No public release.
