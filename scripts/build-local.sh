#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CARGO_HOME="$PWD/.local/cargo" RUSTUP_HOME="$PWD/.local/rustup"
export PATH="$CARGO_HOME/bin:$PATH"
node_bin="${COMRADE_NODE:-node}"
(cd frontend && "$node_bin" node_modules/typescript/bin/tsc && "$node_bin" node_modules/vite/bin/vite.js build)
cargo build --locked --offline --manifest-path frontend/src-tauri/Cargo.toml --features tauri/custom-protocol
swiftc -module-cache-path "$PWD/.local/swift-cache" native/Desktop.swift -o .local/bin/desktop
swiftc -module-cache-path "$PWD/.local/swift-cache" native/TextEdit.swift -o .local/bin/textedit
swiftc -module-cache-path "$PWD/.local/swift-cache" native/ScreenGuide.swift -o .local/bin/ScreenGuide
bundle="$PWD/.local/ComrAde.app/Contents"
mkdir -p "$bundle/MacOS"
cp frontend/src-tauri/target/debug/comrade "$bundle/MacOS/comrade.new"
mv "$bundle/MacOS/comrade.new" "$bundle/MacOS/comrade"
cat > "$bundle/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>com.akashsinghrathaur.comrade</string>
<key>CFBundleName</key><string>ComrAde</string>
<key>CFBundleExecutable</key><string>comrade</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>NSMicrophoneUsageDescription</key><string>Transcribe speech locally when you activate voice input.</string>
<key>NSCameraUsageDescription</key><string>Analyze one camera frame locally after approval.</string>
</dict></plist>
PLIST
codesign --force --sign - "$PWD/.local/ComrAde.app"
