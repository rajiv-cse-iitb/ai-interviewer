#!/usr/bin/env bash
# Register the local LFM3 GGUF files as Ollama models.
# Usage: scripts/register_lfm3_ollama.sh [fast|quality|omni|audio|all]   (default: all)
#
# Note: registration only copies the GGUF into Ollama. Running the model also
# needs an Ollama build whose bundled llama.cpp knows the `lfm3` architecture.
# Ollama 0.35.0 fails at run time with "unknown model architecture: 'lfm3'";
# the verified runtime on the original machine is llama-server from a recent
# llama.cpp build (see scripts/run_llama_server.sh).
set -euo pipefail

cd "$(dirname "$0")/.."
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

if ! command -v ollama >/dev/null 2>&1; then
  echo "ollama not found on PATH." >&2
  exit 1
fi
if ! ollama list >/dev/null 2>&1; then
  echo "Ollama server is not reachable. Start it first:  ollama serve" >&2
  exit 1
fi

HUB="${HF_HUB_DIR:-${HF_HOME:-$HOME/.cache/huggingface}/hub}"
WHICH="${1:-all}"

register_one() {
  local name="$1" model="$2"
  if [ -z "$model" ] || [ ! -f "$model" ]; then
    echo "SKIP $name: model file not found: ${model:-<empty>}" >&2
    return 0
  fi
  local tmpdir
  tmpdir="$(mktemp -d)"
  {
    echo "FROM $model"
    echo "PARAMETER temperature 0.3"
  } > "$tmpdir/Modelfile"
  echo "Registering $name from $model"
  ollama create "$name" -f "$tmpdir/Modelfile"
  rm -rf "$tmpdir"
}

AUDIO_MODEL="${LFM3_AUDIO_MODEL_PATH:-}"
if [ -z "$AUDIO_MODEL" ]; then
  AUDIO_MODEL="$(ls "$HUB"/LFM3-Audio-2B*.gguf 2>/dev/null | head -n 1 || true)"
fi

case "$WHICH" in
  fast)
    register_one "${FAST_LLM_MODEL:-lfm3-1.7b}" "${LFM3_FAST_MODEL_PATH:-$HUB/LFM3-1.7B-Q4_K_M.gguf}"
    ;;
  quality|omni)
    register_one "${QUALITY_LLM_MODEL:-lfm3-omni-2b}" "${LFM3_QUALITY_MODEL_PATH:-$HUB/LFM3-Omni-2B-Q4_K_M.gguf}"
    ;;
  audio)
    register_one "${AUDIO_LLM_MODEL:-lfm3-audio-2b}" "$AUDIO_MODEL"
    ;;
  all)
    register_one "${FAST_LLM_MODEL:-lfm3-1.7b}" "${LFM3_FAST_MODEL_PATH:-$HUB/LFM3-1.7B-Q4_K_M.gguf}"
    register_one "${QUALITY_LLM_MODEL:-lfm3-omni-2b}" "${LFM3_QUALITY_MODEL_PATH:-$HUB/LFM3-Omni-2B-Q4_K_M.gguf}"
    register_one "${AUDIO_LLM_MODEL:-lfm3-audio-2b}" "$AUDIO_MODEL"
    ;;
  *)
    echo "Usage: $0 [fast|quality|omni|audio|all]" >&2
    exit 2
    ;;
esac
