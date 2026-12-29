#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export COMRADE_BACKEND="$ROOT/backend"
export COMRADE_PYTHON="${COMRADE_PYTHON:-$ROOT/backend/.venv/bin/python}"
export COMRADE_WORKSPACE="${COMRADE_WORKSPACE:-$ROOT}"
test -x "$COMRADE_PYTHON" || { echo "Run scripts/setup.sh first."; exit 1; }
cd "$ROOT/frontend"
npm run tauri -- dev
