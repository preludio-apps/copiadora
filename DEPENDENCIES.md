# Copiadora — Third-party dependencies and licence register

Statuses: **Reference** (studied only) · **Under evaluation** · **Approved** ·
**Rejected** · **Incorporated**.

> Copiadora itself is **GPL-3.0-only**. The app bundle ships the Copista 2m ONNX
> detector, a private CPython runtime and the Python libraries Copiadora
> imports. Every bundled component is listed below with its licence, and the
> build copies its notices into `Copiadora.app/Contents/Resources/docs/third-party`.
> HOMR, Audiveris and RapidOCR are **not bundled**.

## Recognition projects

### Copisteria
- Repository: https://github.com/kobimusic/copisteria
- Licence: Apache-2.0
- Status: **Reference**
- Use: architecture and pipeline reference (detector + contextual evidence
  model, notehead boxes, MusicXML output).
- If ever incorporated: preserve Apache notices, document modifications, verify
  each model and asset licence, do not assume training data is redistributable.
- Not the Copiadora codebase; not copied wholesale.

### Sheet-Music-Recognition
- Repository: https://github.com/Luckolite/Sheet-Music-Recognition
- Licence: Apache-2.0 (per repository documentation)
- Status: **Reference / Under evaluation**
- Use: secondary comparison (segmentation + separate decoder).
- Limitations: experimental accuracy, limited independent evaluation, exports
  concert-pitch scores rather than preserving written pitch/transposition.
- No code or weights approved.

### Audiveris
- Repository: https://github.com/Audiveris/audiveris
- Licence: AGPL-3.0
- Status: **Reference only — not approved for incorporation.**
- Use: study of established OMR methods. Not installed and not bundled.

### HOMR
- Repository: https://github.com/liebharc/homr
- Licence: AGPL-3.0
- Status: **Rejected for bundling.**
- The development venv happens to contain HOMR, but Copiadora does not import
  it. `scripts/package.sh` keeps only the engine's runtime closure, so HOMR,
  RapidOCR and the other development-only packages stay out of the DMG.

## Models

### Copista family (`copista-2m`, `copista-28m`, evidence model)
- Publisher: KobiMusic
- Licence: Apache-2.0 (per project/model documentation)
- Status: **Approved for bundling** for the 2m conversion; the larger 28m and
  evidence models are development-only and are not shipped.
- Verify before use: exact files/versions, provenance, attribution, runtime
  compatibility, accuracy on Copiadora's benchmark.

### Copista ONNX conversions
- Repository: https://huggingface.co/pauldubois98/musicocr-models
- Licence: Apache-2.0; converted copies of KobiMusic's weights, with `NOTICE`.
- Status: **Approved for bundling.** Licence text and NOTICE ship in
  `docs/third-party/` and are copied into the app bundle.
- Files bundled: `copista-2m-trunk.onnx` (6.4 MB),
  `copista-2m-verifier.onnx` (1.0 MB), `copista-meta.json`.
- Weights are gitignored and downloaded during development. Licence text and
  NOTICE are committed in `docs/third-party/`.
- Source: Copisteria at `c685f280914d91a694494588d9f6a376d7917eba`; ONNX export
  by pauldubois98, checked against PyTorch (max abs difference ≤ 1e-4).
- Attribution: Copyright 2026 KobiMusic; converted with
  `scripts/models/export_copista.py` from
  https://github.com/pauldubois98/OpticalMusicRecognition.
- A conversion does not remove the original licence obligations.

## Inference and processing

| Technology | Typical licence | Status |
| --- | --- | --- |
| CPython 3.12 standalone runtime | PSF-2.0 | **Bundled** — `python-runtime-PSF-LICENSE.txt` |
| python-build-standalone | MPL-2.0 | **Bundled** — `python-build-standalone-MPL-2.0.txt` |
| ONNX Runtime | MIT | **Bundled** — notice copied into the bundle |
| Apple Core ML | Apple framework | Under evaluation |
| NumPy | BSD-3-Clause | **Bundled** — notice copied into the bundle |
| Pillow | MIT-CMU | **Bundled** — notice copied into the bundle |
| pypdfium2 | Apache-2.0 / BSD components | **Bundled** — build and dependency licences copied |
| pdfminer.six | MIT | **Bundled** — reads vector glyphs and lines from digital PDFs |
| OpenCV (headless) | Apache-2.0 (4.5+) | **Bundled** — notice copied into the bundle |
| flatbuffers | Apache-2.0 | **Bundled** — ONNX Runtime dependency |
| protobuf | BSD-3-Clause | **Bundled** — ONNX Runtime dependency |
| cffi | MIT-0 | **Bundled** — cryptography dependency |
| cryptography | Apache-2.0 / BSD-3-Clause | **Bundled** — pdfminer.six dependency |
| charset-normalizer | MIT | **Bundled** — pdfminer.six dependency |
| packaging, typing_extensions | Apache-2.0/BSD, PSF-2.0 | **Bundled** — runtime dependencies |
| RapidOCR | Apache-2.0 | **Not bundled** — development venv only |
| Tesseract | Apache-2.0 | **Not bundled** |

`scripts/package.sh` copies the installed distributions, prunes everything the
engine does not import, and writes a versioned inventory plus each licence text
into the app's `docs/third-party` directory. The runtime and libraries are
private to Copiadora; nothing is installed system-wide.

Verify the exact version and distribution method before use. Bundled runtimes
and frameworks are recorded like any other dependency.

## Music notation libraries

| Component | Licence | Status |
| --- | --- | --- |
| Verovio | LGPL-3.0 | Under evaluation |
| proxymusic | LGPL-3.0 | Under evaluation |

Suitability is assessed against Copiadora's internal model and distribution
requirements.

## Fonts and visual assets

Candidates previously identified for research: Bravura, Leland, Noto Serif.
Licence, version and redistribution terms must be verified before bundling.
**No font or asset is approved.**

## Training datasets

None selected. Any future dataset must be reviewed for copyright, download and
redistribution permission, permission to train, commercial restrictions,
attribution, personal data, provenance.

## Required record for each new dependency

Name · version · source URL · copyright holder · licence · intended use ·
modification status · redistribution permission · required notices · approval
status.
