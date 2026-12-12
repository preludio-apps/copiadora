# Copiadora — Third-party dependencies and licence register

Statuses: **Reference** (studied only) · **Under evaluation** · **Approved** ·
**Rejected** · **Incorporated**.

> At the time of writing, **no third-party code, weights or datasets are
> incorporated**. This register is deliberately conservative: being listed is
> not clearance to distribute.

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
- Use: study of established OMR methods.

## Models

### Copista family (`copista-2m`, `copista-28m`, evidence model)
- Publisher: KobiMusic
- Licence: Apache-2.0 (per project/model documentation)
- Status: **Under evaluation**
- Verify before use: exact files/versions, provenance, attribution, runtime
  compatibility, accuracy on Copiadora's benchmark.

### Copista ONNX conversions
- Repository: https://huggingface.co/pauldubois98/musicocr-models
- Licence: Apache-2.0; converted copies of KobiMusic's weights, with `NOTICE`.
- Status: **Approved for development**. NOT approved for the final DMG until
  notices and bundling terms have been rechecked.
- Files in use: `copista-2m-trunk.onnx` (6.4 MB), `copista-2m-verifier.onnx`
  (1.0 MB), `copista-evidence.onnx` (7.8 MB), `copista-meta.json`.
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
| ONNX Runtime | MIT | **Approved for development** — notices required if bundled |
| Apple Core ML | Apple framework | Under evaluation |
| NumPy | BSD-3-Clause | **Approved for development** — notices required if bundled |
| Pillow | HPND | **Approved for development** — notices required if bundled |
| pypdfium2 | Apache-2.0 / BSD components | **Approved for development** — notices required if bundled |
| pdfminer.six | MIT | **Approved** — reads vector glyphs and lines from digital PDFs; pulls in `cryptography` (Apache-2.0 / BSD) and `charset-normalizer` (MIT), which add size to the bundle |
| OpenCV | Apache-2.0 (4.5+) | **Approved for development** — notices required if bundled |
| RapidOCR | Apache-2.0 | Under evaluation |
| Tesseract | Apache-2.0 | Under evaluation |

The first three are used by document import and staff-line detection only.
"Approved for development" does not mean cleared for the final DMG: licence
texts and notices must ship with the bundle.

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
