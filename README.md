# Copiadora

An offline, open-source optical music recognition (OMR) application.

Copiadora turns a printed musical score — a digital PDF, a scan, or a
photograph — into editable notation, and exports MusicXML for MuseScore and
other notation editors. Everything runs on your Mac. Nothing is uploaded.

Repository: https://github.com/preludio-apps/copiadora

> Status: **development / recognition prototype**. Import, staff and symbol
> detection, pitch and duration interpretation, MusicXML export, handwritten-ink
> approval and a SwiftUI review panel all exist as command-line tools and a
> prototype panel. Exact control and Blue Danube passages score 100% on pitch,
> duration and measure length; the clean recorder reference scores 97.8%.
> Nothing is packaged or published yet. See `tests/BENCHMARK.md` and
> `docs/BENCHMARK_RESULTS.json`.

## What it is

- A **desktop application**, not a plugin wrapper.
- **Offline**: no account, no upload, no server, no paid API.
- **Self-contained**: one DMG, no Terminal, no Homebrew, no Java, no
  user-installed Python.
- **Transparent**: uncertain recognition is flagged, never silently corrected.
- **Faithful**: written pitches and instrument transposition are preserved.
- **Practical defaults**: meter and key are auto-detected when the score exposes them; you can override them.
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

Run the first end-to-end recognition on page 6 of the clean score:

```sh
copiadora recognise "../tests/source-pdfs/Recorder Grade 4.pdf" \
  --page 5 --staves 4,5,6,7 --out /tmp/auclair.musicxml
copiadora score tests/scores/au_clair_de_la_lune.musicxml /tmp/auclair.musicxml
```

`--staves` is a prototype control: it selects the upper/lower staff pairs that
make up the passage. Automatic staff-to-part assignment is not implemented.

A model-based alternative is available as `copiadora recognise-model` (requires
the Apache-2.0 Copista ONNX weights described in `engine/README.md`). It scored
97.8% on the same clean reference; the classical detector remains exact. For an
excerpt, `--passage MIN:MAX` restricts detections to a horizontal span.

`copiadora.cli convert PDF --out result.musicxml` recognises every page and
staff of a whole document. `CopiadoraApp` opens a PDF chooser and uses this
whole-document path; `CopiadoraApp <pdf>` runs recognition immediately. The
start screen takes beats per measure and key fifths before recognition. After
recognition, the **Corrections** pane lists every measure whose durations do not
fill the meter. Choosing a measure shows its notes in correction order; the
reviewer can set an explicit written pitch and/or length and apply the list to
the preview. **Finalise score** re-runs with the saved ink decisions, applies
the correction list and saves the approved MusicXML through a standard file
dialog. Handwritten notes with no decision block finalisation and send the user
to the **Ink review** pane, which has a page picker (flagged notes are tagged
with their source page), per-decision colour coding, summary counts,
ignore-all-pending and visible errors. Recognition runs off the main thread so
the window stays responsive. `scripts/review.sh <pdf>` recognises a staff,
writes a review report and opens the SwiftUI panel. `recognise-model --json`
emits a machine-readable summary.

`scripts/package.sh [out.dmg]` builds an unsigned development DMG with the
engine, models, notices, the SwiftUI panel and a private CPython runtime. It
bundles only what the engine imports: HOMR, RapidOCR and other development-only
packages in the source venv are removed, so their licences stay separate. Every
remaining distribution's licence text and a versioned inventory are written into
the app. `copiadora doctor` reports missing models or tools.

`scripts/verify-bundle.sh Copiadora.dmg` mounts a built image with a fake HOME
and the system Python hidden, rejects HOMR/RapidOCR, imports the bundled
libraries and converts a sample PDF. Set `COPIADORA_SMOKE_APP=1` to launch the
GUI and wait for its recognised score.

`copiadora prepare-control` engraves the control score with MuseScore and renders
its PNG; run it before `copiadora benchmark --out docs/BENCHMARK_RESULTS.json`,
which runs every configured case and records metrics plus ink decisions.

`copiadora detect --json` includes a `pencil` score for each detection. It is a
flag only: handwritten candidates are never included or excluded automatically.
`recognise-model --review-report REPORT.json` lists pending pencilled notes with
stable ids. Pass `--decisions FILE.json` mapping an id to `include`, `ignore` or
`annotate`; unapproved notes are withheld. See `ARCHITECTURE.md` §7.

## Licensing

Copiadora is **GPL-3.0-only**. Third-party code, models, fonts and data are
tracked individually in [DEPENDENCIES.md](DEPENDENCIES.md). See
[LICENSING.md](LICENSING.md).

## Contributing

Not open for contributions yet. The recognition pipeline is being established
first. When it opens, contributions in recognition, interpretation, MusicXML
export, testing and portability will be welcome.
