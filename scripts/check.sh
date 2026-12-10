#!/bin/bash
# Prepare benchmark assets and verify minimum recognition accuracy.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENGINE="$HERE/../engine"
PY="${PYTHON:-$HOME/Library/Application Support/PDFtoScore/engines/homr-venv/bin/python}"
[ -x "$PY" ] || PY=python3

cd "$ENGINE"
"$PY" -m copiadora.cli prepare-control
"$PY" -m copiadora.cli benchmark --check --out "$HERE/../docs/BENCHMARK_RESULTS.json"
