# engine/

The recognition engine. Independent of the macOS app; it must be runnable and
testable from the command line.

## Planned modules

```
engine/
├── copiadora/
│   ├── import/          PDF/image loading, page rasterisation
│   ├── preprocess/      grayscale, deskew, contrast, bounds
│   ├── layout/          page, system, staff, measure geometry
│   ├── symbols/         symbol detection (model inference)
│   ├── interpret/       pitch, rhythm, structure, cue notes, transposition
│   ├── model/           internal score representation (+ confidence, coords)
│   ├── validate/        consistency and uncertainty analysis
│   ├── musicxml/        export and validation
│   └── cli.py           `python -m copiadora.cli recognise in.pdf -o out/`
└── tests/
```

## Rules

- The internal model is the source of truth; MusicXML is generated from it.
- Detected facts and inferred facts are stored separately.
- Every recognised element keeps its source coordinates and confidence.
- No module silently "fixes" another module's uncertainty.
- No dependency enters without an entry in `../DEPENDENCIES.md`.

## Status

Working end to end on the clean Recorder passage: `importing` renders the page,
`layout` finds staves, `symbols` finds noteheads/pitches/durations and barlines,
`interpret` assembles measures and parts, `model` is the internal score, and
`export` writes MusicXML. `benchmark` scores the result against the reference.

Known limitations of the classical pipeline: no clef, key or time-signature
detection (values supplied by caller), no rests, accidentals, beams, flags,
ties, tuplets, voices, cue notes or lyrics; staff pairs selected manually.

`detector.py` is an alternative, learnable symbol detector using Apache-2.0
Copista ONNX weights. It returns detections with class, confidence, box and
note/rest attributes; it does not yet feed the interpretation layer. Download
the development weights with:

```sh
BASE=https://huggingface.co/pauldubois98/musicocr-models/resolve/main
mkdir -p models
for f in copista-2m-trunk.onnx copista-2m-verifier.onnx \
         copista-evidence.onnx copista-meta.json NOTICE LICENSE; do
  curl -fsSL "$BASE/$f" -o "models/$f"
done
```

Run `copiadora detect FILE --page N [--json]`. Weights are gitignored; licence
text and NOTICE are in `docs/third-party/`, and the provenance is recorded in
`DEPENDENCIES.md`.

Run the tests with an environment that has the declared dependencies:

```sh
python3 -m unittest discover -s tests
```
