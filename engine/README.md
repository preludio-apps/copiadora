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

The benchmark scorer exists and is tested. No recognition stage is implemented
yet: import, preprocessing, staff detection and symbol recognition arrive next.
Do not add speculative modules before the Recorder passage works end to end.
