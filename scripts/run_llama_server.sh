#!/usr/bin/env bash
# Serve one local GGUF with llama-server (OpenAI-compatible API).
# Kept for compatibility; all logic lives in scripts/load_model.sh, which
# also supports --daemon / --stop / --status / --list and finds the locally
# built binary from scripts/build_llama_cpp.sh.
# Usage: scripts/run_llama_server.sh [fast|quality|omni|audio|path/to/model.gguf]
set -euo pipefail
exec "$(dirname "$0")/load_model.sh" "${1:-fast}"
