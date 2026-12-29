#!/usr/bin/env bash
# Install dependencies into this project's virtual environment; never overwrite existing config.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${COMRADE_PYTHON:-python3}"
"$PYTHON" -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ required (3.12 recommended)"'
for tool in node npm cargo; do
  command -v "$tool" >/dev/null || { echo "Missing $tool. Install Node.js LTS and Rust before setup."; exit 1; }
done
"$PYTHON" -m venv "$ROOT/backend/.venv"
VENV="$ROOT/backend/.venv/bin/python"
"$VENV" -m pip install --upgrade pip
"$VENV" -m pip install -e "$ROOT/backend[vision]"
COMRADE_ENGINE=ollama COMRADE_MODEL="${COMRADE_MODEL:-qwen3.5:4b}" "$VENV" -m comrade init
cd "$ROOT/frontend"
npm ci
echo "Setup complete. Start Ollama and install your chosen model, then run scripts/dev.sh."
