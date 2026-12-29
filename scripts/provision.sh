#!/bin/bash
# Explicit online setup only. App launch never calls this script.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .local/whisper
for file in config.json tokenizer.json vocabulary.txt model.bin; do
  if [[ ! -s .local/whisper/$file ]]; then
    curl -fsSL --retry 3 "https://huggingface.co/Systran/faster-whisper-base.en/resolve/main/$file" -o ".local/$file.part"
    mv ".local/$file.part" ".local/whisper/$file"
  fi
done
export OLLAMA_HOST=127.0.0.1:11439 OLLAMA_MODELS="$PWD/.local/models" OLLAMA_NO_CLOUD=1 HOME="$PWD/.local"
.local/bin/ollama serve >.local/server.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..60}; do
  kill -0 "$pid" || { tail .local/server.log; exit 1; }
  if curl -fsS --noproxy '*' http://127.0.0.1:11439/api/version 2>/dev/null; then break; fi
  sleep 1
done
kill -0 "$pid"
curl -fsSN --noproxy '*' http://127.0.0.1:11439/api/pull -d '{"model":"qwen3.5:4b"}' >.local/pull.log
tail -1 .local/pull.log
tail -1 .local/pull.log | grep -q success
shasum -a 256 .local/whisper/* .local/bin/ollama >.local/checksums
