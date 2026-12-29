#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
unset PYTHONHOME PYTHONPATH VIRTUAL_ENV
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
export COMRADE_BACKEND="$PWD/backend" COMRADE_PYTHON="$PWD/python/bin/python3.12"
export COMRADE_ENGINE=ollama COMRADE_OLLAMA_HOST=http://127.0.0.1:11438
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export COMRADE_BUNDLED=1
data="$HOME/Library/Application Support/ComrAde"
export COMRADE_WORKSPACE="$data/Workspace"
mkdir -p "$COMRADE_WORKSPACE" "$data/Inference"
run=(/usr/bin/sandbox-exec -f "$PWD/offline.sb")
fail(){
  echo "$1" >&2
  if [[ -z ${COMRADE_UI_TEST:-} ]]; then
    /usr/bin/osascript -e "display alert \"ComrAde\" message \"$1\" as critical" || true
  fi
  exit 1
}
export COMRADE_DATA="$data"
export COMRADE_ASSETS="$data/Inference"
if ! "$COMRADE_PYTHON" -IB assets.py check; then
  [[ -z ${COMRADE_UI_TEST:-} ]] || fail "Missing model data"
  "$PWD/download" || exit 1
  "$COMRADE_PYTHON" -IB assets.py check || fail "Model validation failed."
fi
HOME="$data/Inference" OLLAMA_MODELS="$data/Inference/models" OLLAMA_HOST=127.0.0.1:11438 OLLAMA_NO_CLOUD=1 \
  OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_CONTEXT_LENGTH=4096 \
  "${run[@]}" "$PWD/.local/bin/ollama" serve >"$data/runtime.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
for i in {1..60}; do
  kill -0 "$pid" 2>/dev/null || fail "The local model service could not start. Quit any other ComrAde copy and reopen."
  if curl --noproxy '*' -fsS --max-time 2 "$COMRADE_OLLAMA_HOST/api/tags" 2>/dev/null | grep -q 'qwen3.5:4b'; then break; fi
  sleep 1
done
kill -0 "$pid" 2>/dev/null || fail "The local model service is already in use. Quit the other copy first."
cd "$COMRADE_BACKEND"
"${run[@]}" "$COMRADE_PYTHON" -c 'import click,rich,sounddevice, kokoro_onnx, faster_whisper; from comrade.offline import whisper_path,ASSETS; whisper_path("base.en"); assert (ASSETS/"voices/kokoro.onnx").is_file(); from comrade.engine import OllamaEngine; OllamaEngine("http://127.0.0.1:11438").require_model("qwen3.5:4b")' || fail "Local components failed validation. Reinstall ComrAde."
"${run[@]}" "$PWD/../../MacOS/comrade" "$@"
