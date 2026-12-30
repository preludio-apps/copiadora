#!/bin/bash
# Build an unsigned development DMG containing a self-contained app bundle:
# private Python runtime, engine code, ONNX models and licence notices.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."
OUT="${1:-/tmp/copiadora-dev.dmg}"
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/copiadora-stage.XXXXXX")"
APP="$STAGE/Copiadora.app/Contents"
NOTICES="$APP/Resources/docs/third-party"
mkdir -p "$APP/MacOS" "$APP/Resources/engine/models" "$APP/Resources/runtime/venv" \
         "$APP/Resources/runtime/base" "$NOTICES"

cp "$ROOT/macOS/.build/debug/CopiadoraApp" "$APP/MacOS/Copiadora"
cp "$ROOT/macOS/Copiadora.icns" "$APP/Resources/Copiadora.icns"
cp "$ROOT/LICENSE" "$APP/Resources/"
cp "$ROOT/README.md" "$APP/Resources/"
cp -R "$ROOT/docs/third-party/." "$NOTICES/"

# The engine reads its own code and only the Copista files it actually loads.
cp -R "$ROOT/engine/copiadora" "$APP/Resources/engine/"
for model in copista-2m-trunk.onnx copista-2m-verifier.onnx copista-meta.json LICENSE NOTICE; do
  cp "$ROOT/engine/models/$model" "$APP/Resources/engine/models/"
done

SOURCE_VENV="${COPIADORA_SOURCE_VENV:-$HOME/Library/Application Support/PDFtoScore/engines/homr-venv}"
SOURCE_BASE="${COPIADORA_SOURCE_BASE:-$HOME/Library/Application Support/PDFtoScore/engines/python/cpython-3.12.16-macos-aarch64-none}"
if [ ! -x "$SOURCE_VENV/bin/python" ] || [ ! -d "$SOURCE_BASE/bin" ]; then
  echo "Bundled runtime sources missing; set COPIADORA_SOURCE_VENV and COPIADORA_SOURCE_BASE" >&2
  exit 1
fi
PYVER="$("$SOURCE_VENV/bin/python" -c 'import sys; print("python%d.%d" % sys.version_info[:2])')"
SITE="$SOURCE_VENV/lib/$PYVER/site-packages"
cp -a "$SOURCE_VENV/." "$APP/Resources/runtime/venv/"
cp -a "$SOURCE_BASE/." "$APP/Resources/runtime/base/"
cp "$SOURCE_BASE/lib/$PYVER/LICENSE.txt" "$NOTICES/python-runtime-PSF-LICENSE.txt"

# The development venv also contains HOMR (AGPL-3.0), RapidOCR and other
# packages Copiadora never imports. Ship only the engine's runtime closure so
# those licences stay separate from the GPL-3.0 application.
TARGET_SITE="$APP/Resources/runtime/venv/lib/$PYVER/site-packages"
KEEP_PACKAGES="PIL _cffi_backend.*.so cffi charset_normalizer cryptography cv2 flatbuffers google numpy onnxruntime packaging pdfminer protobuf pypdfium2 pypdfium2_cfg pypdfium2_cli pypdfium2_raw typing_extensions.py"
KEEP_DISTS="cffi charset_normalizer cryptography flatbuffers numpy onnxruntime opencv_python_headless packaging pdfminer_six pillow protobuf pypdfium2 pypdfium2_raw typing_extensions"
for entry in "$TARGET_SITE"/*; do
  [ -e "$entry" ] || continue
  name="$(basename "$entry")"
  keep=0
  for pattern in $KEEP_PACKAGES; do
    case "$name" in $pattern) keep=1 ;; esac
  done
  for prefix in $KEEP_DISTS; do
    case "$name" in "$prefix"-*) keep=1 ;; esac
  done
  if [ "$keep" -eq 0 ]; then
    rm -rf "$entry"
  fi
done

# Stale bytecode records developer paths and is regenerated on first launch.
find "$APP/Resources" -type d -name __pycache__ -prune -exec rm -rf {} +

# Make the copied venv relocatable: point its interpreter and home at the
# bundled base runtime rather than the developer's absolute paths. Development
# helper scripts in venv/bin keep absolute shebangs, so drop everything except
# the interpreter links.
find "$APP/Resources/runtime/venv/bin" -mindepth 1 -maxdepth 1 ! -name 'python*' -exec rm -rf {} +
ln -sfh ../../base/bin/$PYVER "$APP/Resources/runtime/venv/bin/python"
ln -sfh ../../base/bin/$PYVER "$APP/Resources/runtime/venv/bin/python3"
printf 'home = ../../base/bin\nimplementation = CPython\nversion_info = %s\ninclude-system-site-packages = false\n' \
  "${PYVER#python}" > "$APP/Resources/runtime/venv/pyvenv.cfg"

# Copy every bundled distribution's licence text and record its version.
for prefix in $KEEP_DISTS; do
  for dist in "$SITE"/"$prefix"-*.dist-info; do
    [ -d "$dist" ] || continue
    dname="$(basename "$dist")"
    mkdir -p "$NOTICES/$dname"
    if [ -d "$dist/licenses" ]; then
      cp -R "$dist/licenses" "$NOTICES/$dname/"
    fi
    find "$dist" \( -iname 'license*' -o -iname 'notice*' -o -iname 'copying*' -o -iname 'thirdparty*' \) -type f |
      while IFS= read -r file; do
        rel="${file#"$dist"/}"
        mkdir -p "$NOTICES/$dname/$(dirname "$rel")"
        cp "$file" "$NOTICES/$dname/$rel"
      done
  done
done
# Some wheels keep licence files beside the module rather than in dist-info.
for package in onnxruntime pypdfium2 flatbuffers cv2 numpy PIL pdfminer cryptography charset_normalizer cffi protobuf packaging; do
  [ -d "$SITE/$package" ] || continue
  find "$SITE/$package" -maxdepth 1 -type f \
    \( -iname 'license*' -o -iname 'notice*' -o -iname 'thirdparty*' \) |
    while IFS= read -r file; do
      mkdir -p "$NOTICES/$package"
      cp "$file" "$NOTICES/$package/"
    done
done
# FlatBuffers does not ship a licence file in its wheel; include the Apache-2.0
# text so the required notice is present in the bundle.
cp "$ROOT/docs/third-party/copista-ONNX-LICENSE.txt" \
   "$NOTICES/flatbuffers-25.12.19.dist-info/LICENSE.txt"
# Drop notice directories that ended up empty (nothing to ship).
find "$NOTICES" -depth -type d -empty -delete
{
  echo "# Bundled third-party components"
  echo
  echo "Copiadora is GPL-3.0-only. The components below are redistributed under"
  echo "their own licences; their licence texts are copied into this directory."
  echo
  for prefix in $KEEP_DISTS; do
    for dist in "$SITE"/"$prefix"-*.dist-info; do
      [ -d "$dist" ] || continue
      name="$(awk -F': ' '/^Name:/ { print $2; exit }' "$dist/METADATA")"
      version="$(awk -F': ' '/^Version:/ { print $2; exit }' "$dist/METADATA")"
      licence="$(awk -F': ' '/^(License-Expression|License):/ { print $2; exit }' "$dist/METADATA")"
      echo "- $name $version — ${licence:-see licence text}"
    done
  done
  echo
  echo "Copista ONNX weights: Apache-2.0; see copista-ONNX-LICENSE.txt and"
  echo "copista-ONNX-NOTICE.txt. HOMR, Audiveris and RapidOCR are not bundled."
  echo
  echo "- CPython 3.12 runtime — PSF-2.0; see python-runtime-PSF-LICENSE.txt"
  echo "- python-build-standalone — MPL-2.0; see python-build-standalone-MPL-2.0.txt"
  echo "- Leland digit templates — OFL-1.1; see LELAND-OFL.txt"
} > "$NOTICES/BUNDLED-DEPENDENCIES.md"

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
