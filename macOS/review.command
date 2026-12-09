#!/bin/bash
# Open the ink-review panel for a PDF page and its engine review report.
# Usage: review.command <pdf> <review.json> [decisions-out.json]
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HERE/.build/debug/CopiadoraReview"

if [ "$#" -lt 2 ]; then
  echo "Usage: $0 <pdf> <review.json> [decisions-out.json]" >&2
  exit 2
fi

if [ ! -x "$BIN" ]; then
  (cd "$HERE" && swift build)
fi

OUT="${3:-$HOME/Desktop/copiadora-decisions.json}"
"$BIN" "$1" "$2" "$OUT"
