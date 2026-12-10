#!/bin/bash
# Recognise one staff and open the pencilled-note review panel.
# Usage: review.sh <pdf> [decisions.json]
# Options via env: PAGE, STAVES, PASSAGE, BEATS, KEY, PYTHON
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."
PDF="${1:?usage: review.sh <pdf> [decisions.json]}"
DECISIONS="${2:-}"
REPORT="$(mktemp "${TMPDIR:-/tmp}/copiadora-review.XXXXXX.json")"
PY="${PYTHON:-$HOME/Library/Application Support/PDFtoScore/engines/homr-venv/bin/python}"
[ -x "$PY" ] || PY=python3

ARGS=(
  "$PDF"
  --page "${PAGE:-0}"
  --staves "${STAVES:-0}"
  --single
  --beats "${BEATS:-4}"
  --key "${KEY:-0}"
  --out "${TMPDIR:-/tmp}/copiadora-review.musicxml"
  --review-report "$REPORT"
)
if [ -n "${PASSAGE:-}" ]; then ARGS+=(--passage "$PASSAGE"); fi
if [ -n "$DECISIONS" ]; then ARGS+=(--decisions "$DECISIONS"); fi

cd "$ROOT/engine"
"$PY" -m copiadora.cli recognise-model "${ARGS[@]}"
"$ROOT/macOS/review.command" "$PDF" "$REPORT"
