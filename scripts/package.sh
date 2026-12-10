#!/bin/bash
# Build an unsigned development DMG containing a self-contained app bundle:
# private Python runtime, engine code, ONNX models and licence notices.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."
OUT="${1:-/tmp/copiadora-dev.dmg}"
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/copiadora-stage.XXXXXX")"
APP="$STAGE/Copiadora.app/Contents"
mkdir -p "$APP/MacOS" "$APP/Resources/engine" "$APP/Resources/runtime/venv" \
         "$APP/Resources/runtime/base" "$APP/Resources/docs/third-party"

cp "$ROOT/macOS/.build/debug/CopiadoraApp" "$APP/MacOS/Copiadora"
cp "$ROOT/macOS/Copiadora.icns" "$APP/Resources/Copiadora.icns"
cp "$ROOT/LICENSE" "$APP/Resources/"
cp "$ROOT/README.md" "$APP/Resources/"
cp -R "$ROOT/docs/third-party/." "$APP/Resources/docs/third-party/"
cp -R "$ROOT/engine/copiadora" "$APP/Resources/engine/"
cp -R "$ROOT/engine/models" "$APP/Resources/engine/models"

SOURCE_VENV="${COPIADORA_SOURCE_VENV:-$HOME/Library/Application Support/PDFtoScore/engines/homr-venv}"
SOURCE_BASE="${COPIADORA_SOURCE_BASE:-$HOME/Library/Application Support/PDFtoScore/engines/python/cpython-3.12.16-macos-aarch64-none}"
if [ ! -x "$SOURCE_VENV/bin/python" ] || [ ! -d "$SOURCE_BASE/bin" ]; then
  echo "Bundled runtime sources missing; set COPIADORA_SOURCE_VENV and COPIADORA_SOURCE_BASE" >&2
  exit 1
fi
cp -a "$SOURCE_VENV/." "$APP/Resources/runtime/venv/"
cp -a "$SOURCE_BASE/." "$APP/Resources/runtime/base/"

# Make the copied venv relocatable: point its interpreter and home at the
# bundled base runtime rather than the developer's absolute paths.
ln -sfh ../../base/bin/python3.12 "$APP/Resources/runtime/venv/bin/python"
ln -sfh ../../base/bin/python3.12 "$APP/Resources/runtime/venv/bin/python3"
printf 'home = ../../base/bin\nimplementation = CPython\nversion_info = 3.12\ninclude-system-site-packages = false\n' \
  > "$APP/Resources/runtime/venv/pyvenv.cfg"

cat > "$APP/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Copiadora</string>
  <key>CFBundleIdentifier</key><string>copiadora.dev</string>
  <key>CFBundleExecutable</key><string>Copiadora</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleIconFile</key><string>Copiadora.icns</string>
</dict></plist>
PLIST

cat > "$STAGE/READ ME.txt" <<'TXT'
Copiadora (unsigned development build)

Double-click Copiadora.app. macOS will likely refuse to open it because it is
not signed: right-click the app, choose Open, then confirm. If it still refuses,
open System Settings > Privacy & Security and allow the app.

The app contains its own Python runtime, engine, models and notices. It needs no
installed Python, Homebrew, Java or network connection.
TXT

hdiutil create -volname Copiadora -srcfolder "$STAGE" -ov -format UDZO "$OUT"
rm -rf "$STAGE"
echo "wrote $OUT"
