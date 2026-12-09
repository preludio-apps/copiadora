# Copiadora

An offline, open-source optical music recognition (OMR) application.

Copiadora turns a printed musical score — a digital PDF, a scan, or a
photograph — into editable notation, and exports MusicXML for MuseScore and
other notation editors. Everything runs on your Mac. Nothing is uploaded.

> Status: **Phase 0 — foundation**. No recognition engine or application is
> implemented yet. This repository contains the architecture, licensing policy,
> roadmap, initial benchmark, and the tool that scores results against it.

## What it is

- A **desktop application**, not a plugin wrapper.
- **Offline**: no account, no upload, no server, no paid API.
- **Self-contained**: one DMG, no Terminal, no Homebrew, no Java, no
  user-installed Python.
- **Transparent**: uncertain recognition is flagged, never silently corrected.
- **Faithful**: written pitches and instrument transposition are preserved.
- **Musical, not just visual**: cue notes, grace notes, voices, ties and
  accidentals are interpreted in context.

## What it is not

- Not a renamed copy of Copisteria. Copisteria is an Apache-2.0 project used
  as a technical reference.
- Not a wrapper around Audiveris. Audiveris is AGPL-3.0 and is a research
  reference only.
- Not a text-OCR tool. Titles and lyrics matter, but recognising glyphs is not
  recognising music.

## Settled decisions

| Area | Decision |
| --- | --- |
| Platform (first release) | Apple Silicon Mac |
| Minimum OS | macOS 15 Sequoia |
| UI | Swift + SwiftUI |
| Engine | Modular, bundled private Python runtime initially |
| Inference | ONNX Runtime or Core ML to be evaluated |
| Distribution | One unsigned DMG via GitHub Releases |
| Licence | GPL-3.0-only |
| Interchange format | MusicXML |
| Internal format | Copiadora's own score model (MusicXML is an export target) |

## Repository layout

```
Copiadora/
├── engine/            Recognition + interpretation + MusicXML export
├── macOS/             SwiftUI application (later phases)
├── tests/             Benchmark scores and reference transcriptions
├── docs/              Supporting notes
├── ARCHITECTURE.md
├── ROADMAP.md
├── LICENSING.md
├── DEPENDENCIES.md
└── LICENSE            GPL-3.0
```

## Development order

Recognition quality comes before interface polish:

1. Prove the pipeline on real scores.
2. Build the musical interpretation layer.
3. Emit and validate MusicXML.
4. Build the app around a working engine.
5. Add review and correction.
6. Package one DMG.

See [ROADMAP.md](ROADMAP.md) for completion criteria.

## Benchmark

Three fixed scores, described in [tests/BENCHMARK.md](tests/BENCHMARK.md):

- clean printed score — *Au Clair de la Lune* (recorder duet),
- ordinary scan — *Jingle Bells Fantasy*, Trumpet 2,
- difficult scan — *Blue Danube*, Trumpet II in F.

Ground truth lives in `tests/scores/`. The first reference transcription is
`tests/scores/au_clair_de_la_lune.musicxml`.

Score any engine result against a reference:

```sh
cd engine
python3 -m copiadora.cli score ../tests/scores/au_clair_de_la_lune.musicxml result.musicxml
python3 -m unittest discover -s tests
```

Reports written-pitch accuracy, duration accuracy, note accuracy, missing and
extra notes, and measure-length correctness, per part.

## Licensing

Copiadora is **GPL-3.0-only**. Third-party code, models, fonts and data are
tracked individually in [DEPENDENCIES.md](DEPENDENCIES.md). See
[LICENSING.md](LICENSING.md).

## Contributing

Not open for contributions yet. The recognition pipeline is being established
first. When it opens, contributions in recognition, interpretation, MusicXML
export, testing and portability will be welcome.
