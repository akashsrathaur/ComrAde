#!/bin/bash
set -eu
cd "$(dirname "$0")"
export COMRADE_OLLAMA_HOST=http://127.0.0.1:11438
if ! curl --noproxy '*' -fsS "$COMRADE_OLLAMA_HOST/api/version" >/dev/null 2>&1; then
  open -g "$PWD/.local/ComrAde.app"
  for i in {1..30}; do
    curl --noproxy '*' -fsS "$COMRADE_OLLAMA_HOST/api/version" >/dev/null 2>&1 && break
    sleep 1
  done
fi
exec sandbox-exec -f "$PWD/scripts/offline.sb" "$PWD/.local/bin/ScreenGuide" "$PWD/backend/.venv/bin/python"
