#!/bin/bash
# Run directly from this checkout. No package manager or model pull at launch.
set -euo pipefail
cd "$(dirname "$0")/.."
base="$PWD/.local"
if [[ -z ${1:-} ]] && pgrep -fx "$base/ComrAde.app/Contents/MacOS/comrade" >/dev/null && curl -fsS --noproxy '*' http://127.0.0.1:11438/api/version >/dev/null 2>&1; then
  exec /usr/bin/open "$base/ComrAde.app"
fi
export COMRADE_BACKEND="$PWD/backend" COMRADE_PYTHON="$PWD/backend/.venv/bin/python"
export COMRADE_OLLAMA_HOST=http://127.0.0.1:11438 COMRADE_ENGINE=ollama
export COMRADE_WORKSPACE="${COMRADE_WORKSPACE:-$HOME/Library/Application Support/ComrAde/Workspace}"
mkdir -p -m 700 "$COMRADE_WORKSPACE"
case "$(cd "$COMRADE_WORKSPACE" && pwd -P)/" in
  /Volumes/*|*/Library/CloudStorage/*|*/Library/Mobile\ Documents/*|*/Dropbox/*)
    echo "Choose a local, non-synced COMRADE_WORKSPACE." >&2
    exit 1 ;;
esac
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
profile="$PWD/scripts/offline.sb"
run=(/usr/bin/sandbox-exec -f "$profile")
if [[ ${1:-} == --voice-test ]]; then exec "${run[@]}" "$COMRADE_PYTHON" scripts/smoke_voice.py; fi
if [[ ${1:-} == --ui-test ]]; then exec "${run[@]}" "$base/ComrAde.app/Contents/MacOS/comrade"; fi
if [[ ! -x $base/bin/ollama ]]; then echo "Missing .local/bin/ollama" >&2; exit 1; fi
HOME="$base" OLLAMA_MODELS="$base/models" OLLAMA_HOST=127.0.0.1:11438 OLLAMA_NO_CLOUD=1 \
  OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_CONTEXT_LENGTH=4096 \
  "${run[@]}" "$base/bin/ollama" serve >"$base/runtime.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
for i in {1..60}; do
  if ! kill -0 "$pid" 2>/dev/null; then tail "$base/runtime.log"; exit 1; fi
  if curl -fsS --noproxy '*' "$COMRADE_OLLAMA_HOST/api/version" >/dev/null 2>&1; then break; fi
  sleep 1
done
kill -0 "$pid"
"${run[@]}" "$COMRADE_PYTHON" -m comrade doctor
case "${1:-}" in
  --check) ;;
  --test)
    "${run[@]}" "$COMRADE_PYTHON" scripts/smoke_voice.py
    "${run[@]}" "$COMRADE_PYTHON" scripts/smoke_conversation.py
    "${run[@]}" "$COMRADE_PYTHON" scripts/smoke_chat.py
    "${run[@]}" "$COMRADE_PYTHON" scripts/smoke_cancel.py
    "${run[@]}" "$COMRADE_PYTHON" scripts/smoke_textedit.py
    "${run[@]}" "$COMRADE_PYTHON" scripts/smoke_memory.py ;;
  --cli) shift; "${run[@]}" "$COMRADE_PYTHON" -m comrade "$@" ;;
  "") "${run[@]}" "$base/ComrAde.app/Contents/MacOS/comrade" ;;
  *) echo "Usage: scripts/local.sh [--check|--test|--cli COMMAND]" >&2; exit 2 ;;
esac
