# macOS/

The SwiftUI application. Phase 4/5 prototype status: **ink review panel only**.

## What exists

`Sources/CopiadoraReview` is a small SwiftUI app that opens the original PDF
page, draws a coloured box over each pencilled note from an engine review report,
and offers **include / ignore / annotate** buttons. "Save decisions" writes the
JSON map the engine consumes via `--decisions`.

It is deliberately narrow: it does not import scores, run recognition, display
notation, or edit notes. Those arrive in later phases.

## Build and run

Xcode is not required. With Apple's Command Line Tools:

```sh
cd macOS
swift build
.build/debug/CopiadoraReview <pdf> <review.json> [decisions-out.json]
```

For example, using the bundled sample report:

```sh
cd macOS
swift build
.build/debug/CopiadoraReview \
  ../tests/source-pdfs/Blue\ Danube\ Trumpet\ 2.pdf \
  sample-review.json /tmp/decisions.json
```

Then feed the saved file back to the engine:

```sh
cd engine
python3 -m copiadora.cli recognise-model PATH.pdf --page 0 --staves 2 \
  --single --beats 3 --decisions /tmp/decisions.json \
  --out /tmp/score.musicxml --review-report /tmp/review.json
```

## Produce a review report

```sh
python3 -m copiadora.cli recognise-model PATH.pdf --page 0 --staves 2 \
  --single --beats 3 --out /tmp/score.musicxml \
  --review-report review.json
```

The report carries page dimensions, note ids, source boxes, pencil scores and
current decisions, so the UI can align overlays with the original page.

## Note on SwiftUI macros

`@State` and `@StateObject` are compiler macros whose plugin ships with Xcode,
not with the Command Line Tools. The prototype uses an `ObservableObject` with
`@ObservedObject` instead, so it builds with `swift build` alone.
