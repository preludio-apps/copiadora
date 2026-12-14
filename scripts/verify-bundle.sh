#!/bin/bash
# Verify a built Copiadora DMG without the developer venv or system Python:
# mount it, check the private runtime, reject AGPL development packages, and
# run a real conversion with a fake HOME.
#
#   scripts/verify-bundle.sh Copiadora.dmg
#   COPIADORA_SMOKE_APP=1 scripts/verify-bundle.sh Copiadora.dmg
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."
DMG="${1:-}"
PDF="${2:-$ROOT/tests/source-pdfs/gen_digital.pdf}"
if [ ! -f "$DMG" ]; then
  echo "usage: $0 Copiadora.dmg [test.pdf]" >&2
  exit 2
fi

MOUNT="$(mktemp -d "${TMPDIR:-/tmp}/copiadora-verify.XXXXXX")"
FAKE_HOME="$(mktemp -d "${TMPDIR:-/tmp}/copiadora-home.XXXXXX")"
OUT="$(mktemp "${TMPDIR:-/tmp}/copiadora-verify.XXXXXX.musicxml")"
APP_PID=""
cleanup() {
  if [ -n "$APP_PID" ]; then
    kill "$APP_PID" 2>/dev/null || true
    wait "$APP_PID" 2>/dev/null || true
  fi
  hdiutil detach "$MOUNT" -quiet 2>/dev/null ||
    hdiutil detach "$MOUNT" -force -quiet 2>/dev/null || true
  rmdir "$MOUNT" 2>/dev/null || true
  rm -rf "$FAKE_HOME" "$OUT"
}
trap cleanup EXIT

hdiutil attach "$DMG" -mountpoint "$MOUNT" -nobrowse -quiet
CONTENTS="$MOUNT/Copiadora.app/Contents"
RESOURCES="$CONTENTS/Resources"
PYTHON="$RESOURCES/runtime/venv/bin/python"
SITE="$RESOURCES/runtime/venv/lib"
[ -x "$CONTENTS/MacOS/Copiadora" ] || { echo "missing app executable" >&2; exit 1; }
[ -x "$PYTHON" ] || { echo "missing bundled Python" >&2; exit 1; }
[ -s "$RESOURCES/docs/third-party/BUNDLED-DEPENDENCIES.md" ] || {
  echo "missing bundled-dependency inventory" >&2
  exit 1
}
for forbidden in homr rapidocr; do
  if find "$SITE" -maxdepth 4 -name "$forbidden" -print -quit | grep -q .; then
    echo "ERROR: $forbidden must not be bundled" >&2
    exit 1
  fi
done
NOTICES="$RESOURCES/docs/third-party"
for required in \
  BUNDLED-DEPENDENCIES.md \
  copista-ONNX-LICENSE.txt \
  copista-ONNX-NOTICE.txt \
  python-runtime-PSF-LICENSE.txt \
  python-build-standalone-MPL-2.0.txt \
  onnxruntime/LICENSE; do
  [ -s "$NOTICES/$required" ] || {
    echo "ERROR: missing bundled notice $required" >&2
    exit 1
  }
done
ls "$NOTICES"/pillow-*/licenses/LICENSE >/dev/null 2>&1 || {
  echo "ERROR: missing Pillow licence" >&2
  exit 1
}

run_python() {
  env -i HOME="$FAKE_HOME" PATH=/usr/bin:/bin "$PYTHON" "$@"
}

run_python -c 'import numpy, cv2, onnxruntime, pypdfium2, pdfminer, PIL' \
  || { echo "bundled runtime imports failed" >&2; exit 1; }

env -i HOME="$FAKE_HOME" PATH=/usr/bin:/bin \
  PYTHONPATH="$RESOURCES/engine" "$PYTHON" -m copiadora.cli \
  convert "$PDF" --out "$OUT" >/dev/null
[ -s "$OUT" ] || { echo "bundled engine produced no MusicXML" >&2; exit 1; }

if [ "${COPIADORA_SMOKE_APP:-0}" = "1" ]; then
  env -i HOME="$FAKE_HOME" PATH=/usr/bin:/bin \
    "$CONTENTS/MacOS/Copiadora" "$PDF" >/dev/null 2>&1 &
  APP_PID=$!
  for _ in $(seq 1 90); do
    [ -f "/tmp/copiadora-$APP_PID-score.musicxml" ] && break
    sleep 1
  done
  [ -f "/tmp/copiadora-$APP_PID-score.musicxml" ] || {
    echo "app smoke test produced no MusicXML" >&2
    exit 1
  }
  echo "app smoke test OK"
fi

echo "bundle OK: private runtime, engine conversion, no HOMR/RapidOCR"
