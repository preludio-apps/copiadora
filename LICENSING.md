# Copiadora — Licensing policy

Copiadora is distributed under **GPL-3.0-only** (see `LICENSE`). This applies to
original Copiadora code and contributions, subject to the rights of incorporated
third-party components.

## Why GPL-3.0

It keeps the project and its derivatives open. Users may use, study, modify and
redistribute it, and distributors of covered derivative works must meet the
GPL's source and licensing conditions.

**Commercial use is allowed.** GPL-3.0 does not forbid others from selling
Copiadora or building services on it, provided they comply. If the goal were to
prevent any commercial use, GPL would be the wrong licence — and that would also
leave the standard open-source definition.

## Third-party components

Each component is reviewed individually before use. The project preserves
copyright notices, licence texts, attribution, NOTICE files, modification
notices and source-availability obligations.

A repository being "open source" does **not** mean every file, model, dataset
or dependency shares its licence.

### Apache-2.0

Generally compatible with GPL-3.0. May be incorporated with Apache's notice,
licence-text and modification-marking requirements, and recorded in
`DEPENDENCIES.md`. Copisteria code and Copista weights fall here.

### LGPL-3.0

Usable only after reviewing linking, replacement/relinking, notice and source
obligations for the specific version and distribution method (e.g. Verovio,
proxymusic).

### AGPL-3.0

Not incorporated without explicit review and approval. Audiveris is a research
reference only.

## Models and training data

A model's licence is not inferred from the code that loads it. For each model,
record: name and version, author/publisher, licence, source URL, training-data
provenance, conversion/modification history, attribution and distribution
conditions.

Permission to use weights does not grant permission to redistribute training
data.

## Fonts and assets

Fonts, icons, logos and documentation images need documented provenance and
licence (e.g. SIL OFL for notation fonts). Original Copiadora branding is kept
distinct from third-party material.

## Runtime and distribution

The macOS app may bundle runtimes and libraries for offline use. Every bundled
component is recorded and reviewed for redistribution. Required licence texts
and notices ship with the app. Being unsigned or non-notarised changes none of
this.

## Contributions

Contributors must have the right to submit what they contribute. Unless a
separate agreement is adopted, contributions are distributed under
GPL-3.0-only, retaining applicable third-party rights and notices, and
contributors must identify third-party material they include.

## Compliance record

Before incorporating or distributing a component, record: name and version,
source, copyright holder, licence, modifications, redistribution permission,
notices/source obligations, and whether legal review is needed, in
`DEPENDENCIES.md`.

## Limitation

This is project policy, not legal advice. Specific components — especially model
weights, datasets, runtimes and libraries with linking or redistribution
conditions — must be reviewed before distribution.
