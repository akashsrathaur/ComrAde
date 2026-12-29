#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
app="$PWD/.local/installer/ComrAde.app"
res="$app/Contents/Resources"
mkdir -p "$res/.local" "$res/backend" "$res/python/bin" "$res/python/lib" "$app/Contents/MacOS"
cp .local/ComrAde.app/Contents/MacOS/comrade "$app/Contents/MacOS/"
cp .local/ComrAde.app/Contents/Info.plist "$app/Contents/"
cp scripts/{bundled.sh,offline.sb,assets.py,qwen.json,speech.json} "$res/"
cp -R configs "$res/"
rsync -a --exclude __pycache__ backend/comrade "$res/backend/"
base=$(backend/.venv/bin/python -c 'import sys; print(sys.base_prefix)')
cp "$base/bin/python3.12" "$res/python/bin/"
rsync -a --exclude __pycache__ --exclude site-packages "$base/lib/python3.12" "$res/python/lib/"
rsync -a --exclude __pycache__ --exclude '__editable__*' --exclude 'comrade-*.dist-info' backend/.venv/lib/python3.12/site-packages "$res/python/lib/python3.12/"
for dir in bin; do
  if [[ ! -d "$res/.local/$dir" ]]; then cp -cR ".local/$dir" "$res/.local/"; fi
done
swiftc -module-cache-path "$PWD/.local/swift-cache" native/Desktop.swift -o "$res/.local/bin/desktop"
swiftc -module-cache-path "$PWD/.local/swift-cache" native/Communications.swift -o "$res/.local/bin/communications"
cp native/Mail.js "$res/.local/bin/"
plutil -insert NSContactsUsageDescription -string "Look up a requested recipient in Contacts for a draft you can review." "$app/Contents/Info.plist"
plutil -insert NSAppleEventsUsageDescription -string "Read requested email in Apple Mail and submit messages only after your approval." "$app/Contents/Info.plist"
cp .local/bin/{textedit,ScreenGuide} "$res/.local/bin/"
swiftc -module-cache-path "$PWD/.local/swift-cache" native/Permissions.swift -o "$res/permissions"
swiftc -module-cache-path "$PWD/.local/swift-cache" native/Download.swift -o "$res/download"
swift -module-cache-path "$PWD/.local/swift-cache" native/Icon.swift
[[ -f .local/ComrAde.icns ]] || iconutil -c icns .local/ComrAde.iconset -o .local/ComrAde.icns
if [[ -f .local/ComrAde.icns ]]; then
 cp .local/ComrAde.icns "$res/"
 plutil -insert CFBundleIconFile -string ComrAde.icns "$app/Contents/Info.plist"
fi
plutil -insert CFBundleVersion -string 1 "$app/Contents/Info.plist"
plutil -insert CFBundleShortVersionString -string 1.0 "$app/Contents/Info.plist"
codesign --force --sign - "$app"
codesign --verify "$app"
du -sh "$app"
