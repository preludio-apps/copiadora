#!/bin/bash
# Build an unsigned development DMG containing the engine, ONNX models,
# licence notices and the SwiftUI ink-review panel.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."
OUT="${1:-/tmp/copiadora-dev.dmg}"
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/copiadora-stage.XXXXXX")"

cp "$ROOT/LICENSE" "$STAGE/"
mkdir -p "$STAGE/docs/third-party" "$STAGE/engine" "$STAGE/macOS"
cp -R "$ROOT/docs/third-party/." "$STAGE/docs/third-party/"
cp -R "$ROOT/engine/copiadora" "$STAGE/engine/"
cp -R "$ROOT/engine/models" "$STAGE/engine/models" 2>/dev/null || true
cp "$ROOT/README.md" "$STAGE/"
for app in CopiadoraReview CopiadoraApp; do
  if [ -x "$ROOT/macOS/.build/debug/$app" ]; then
    cp "$ROOT/macOS/.build/debug/$app" "$STAGE/macOS/"
  fi
done

hdiutil create -volname Copiadora -srcfolder "$STAGE" -ov -format UDZO "$OUT"
rm -rf "$STAGE"
echo "wrote $OUT"
