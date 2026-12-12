#!/usr/bin/env bash
# Load a GGUF model with llama.cpp's llama-server (OpenAI-compatible API).
#
# Usage: scripts/load_model.sh [model] [options]
#   model            fast | quality | omni | audio | path/to/model.gguf
#                    (default: fast; LFM3_FAST_MODEL_PATH / HF hub lookup)
#   --daemon         run in background (pidfile data/llama-server.pid,
#                    log data/llama-server.log); waits for /health
#   --stop           stop the daemon started with --daemon
#   --status         show daemon + health status for the configured port
#   --list           list discoverable GGUF models and the server binary
#   --port N         port (default: $LLAMA_PORT or 18080)
#   --ctx N          context size (default: $LLAMA_CTX_SIZE or 8192)
#   --threads N      threads (default: $LLAMA_THREADS if set and not 0)
#   --bind HOST      bind address (default: 127.0.0.1)
#   -h, --help       show this help
#
# Binary resolution: $LLAMA_SERVER_BIN, then the local build from
# scripts/build_llama_cpp.sh (vendor/llama.cpp/build/bin/llama-server),
# then PATH, then ~/.unsloth/llama.cpp. Model resolution: explicit .gguf
# path, else the LFM3_*_MODEL_PATH env vars, else $HF_HOME/hub (or
# $HF_HUB_DIR). Switching models with --daemon stops the old daemon first.
#
# Note: the app can also start llama-server itself (LFM3_MANAGE_SERVER=true,
# the default) and reuses an already-healthy server on this port. Use this
# script when you want the model loaded before/without the app.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

HUB="${HF_HUB_DIR:-${HF_HOME:-$HOME/.cache/huggingface}/hub}"
PORT="${LLAMA_PORT:-18080}"
CTX="${LLAMA_CTX_SIZE:-8192}"
HOST="127.0.0.1"
THREADS=""
DAEMON=0
STOP=0
STATUS=0
LIST=0
MODEL_ARG="fast"
PIDFILE="$ROOT/data/llama-server.pid"
LOGFILE="$ROOT/data/llama-server.log"

usage() { sed -n '2,31p' "$0" | sed 's/^# \{0,1\}//'; }

while [ $# -gt 0 ]; do
  case "$1" in
    --daemon) DAEMON=1 ;;
    --stop) STOP=1 ;;
    --status) STATUS=1 ;;
    --list) LIST=1 ;;
    --port) shift; PORT="${1:?--port needs a number}" ;;
    --ctx) shift; CTX="${1:?--ctx needs a number}" ;;
    --threads) shift; THREADS="${1:?--threads needs a number}" ;;
    --bind) shift; HOST="${1:?--bind needs a host}" ;;
    -h|--help) usage; exit 0 ;;
    --*) echo "Unknown option: $1 (try --help)" >&2; exit 2 ;;
    *) MODEL_ARG="$1" ;;
  esac
  shift
done
if [ -z "$THREADS" ] && [ -n "${LLAMA_THREADS:-}" ] && [ "${LLAMA_THREADS}" != "0" ]; then
  THREADS="$LLAMA_THREADS"
fi
export NO_PROXY="${NO_PROXY:-127.0.0.1,localhost}"
export no_proxy="${no_proxy:-127.0.0.1,localhost}"

find_bin() {
  if [ -n "${LLAMA_SERVER_BIN:-}" ]; then echo "$LLAMA_SERVER_BIN"; return; fi
  local dir="${LLAMA_CPP_DIR:-$ROOT/vendor/llama.cpp}"
  for cand in "$dir/build/bin/llama-server" "$dir/llama-server" \
              "$HOME/.unsloth/llama.cpp/llama-server" \
              "$HOME/.unsloth/llama.cpp/build/bin/llama-server" \
              "$HOME/Downloads/llama.cpp/build/bin/llama-server"; do
    if [ -x "$cand" ]; then echo "$cand"; return; fi
  done
  command -v llama-server 2>/dev/null || true
}

resolve_model() {
  case "$1" in
    fast) echo "${LFM3_FAST_MODEL_PATH:-$HUB/LFM3-1.7B-Q4_K_M.gguf}" ;;
    quality|omni) echo "${LFM3_QUALITY_MODEL_PATH:-$HUB/LFM3-Omni-2B-Q4_K_M.gguf}" ;;
    audio)
      if [ -n "${LFM3_AUDIO_MODEL_PATH:-}" ]; then echo "$LFM3_AUDIO_MODEL_PATH"
      else ls "$HUB"/LFM3-Audio-2B*.gguf "$HUB"/LFM3-Audio-2B* 2>/dev/null | head -n 1 || true; fi ;;
    *) echo "$1" ;;
  esac
}

health_url() { echo "http://$HOST:$PORT/health"; }
is_healthy() { curl -fs --noproxy '*' --max-time 2 "$(health_url)" >/dev/null 2>&1; }

daemon_pid() {
  if [ -f "$PIDFILE" ]; then
    local pid
    pid="$(cat "$PIDFILE" 2>/dev/null || true)"
    # Only trust the pidfile if it still points at a llama-server process.
    if [ -n "$pid" ] && [ -r "/proc/$pid/cmdline" ] && tr '\0' ' ' < "/proc/$pid/cmdline" | grep -q llama-server; then
      echo "$pid"; return
    fi
  fi
  echo ""
}

stop_daemon() {
  local pid
  pid="$(daemon_pid)"
  if [ -z "$pid" ]; then
    rm -f "$PIDFILE"
    echo "No managed llama-server daemon is running (no pidfile process)."
    return 0
  fi
  echo "Stopping llama-server (pid $pid)"
  kill "$pid" 2>/dev/null || true
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    kill -0 "$pid" 2>/dev/null || break
    sleep 1
  done
  kill -9 "$pid" 2>/dev/null || true
  rm -f "$PIDFILE"
}

# --- Actions -------------------------------------------------------------------
if [ "$STOP" = 1 ]; then
  stop_daemon
  exit 0
fi

if [ "$LIST" = 1 ]; then
  BIN="$(find_bin)"
  echo "llama-server: ${BIN:-not found (run scripts/build_llama_cpp.sh)}"
  echo "Hub dir: $HUB"
  for variant in fast quality audio; do
    model="$(resolve_model "$variant")"
    if [ -n "$model" ] && [ -f "$model" ]; then state="found"; else state="MISSING"; fi
    echo "- $variant: $state ${model:-<none>}"
  done
  echo "Other GGUF files in hub:"
  for f in "$HUB"/*.gguf; do
    [ -f "$f" ] || continue
    case "$f" in
      "${LFM3_FAST_MODEL_PATH:-$HUB/LFM3-1.7B-Q4_K_M.gguf}"|\
      "${LFM3_QUALITY_MODEL_PATH:-$HUB/LFM3-Omni-2B-Q4_K_M.gguf}") ;;
      *) echo "- $f" ;;
    esac
  done
  exit 0
fi

if [ "$STATUS" = 1 ]; then
  pid="$(daemon_pid)"
  echo "daemon: $([ -n "$pid" ] && echo "running (pid $pid)" || echo "not running via this script")"
  if is_healthy; then
    echo "health: OK ($(health_url))"
  else
    echo "health: no server responding at $(health_url)"
  fi
  exit 0
fi

MODEL="$(resolve_model "$MODEL_ARG")"
if [ -z "$MODEL" ] || [ ! -f "$MODEL" ]; then
  echo "error: model file not found: ${MODEL:-<empty>}" >&2
  echo "Run scripts/load_model.sh --list, or set HF_HOME / LFM3_*_MODEL_PATH." >&2
  echo "GGUFs are not in this repo; download them from Hugging Face (LiquidAI/LFM3-*-GGUF, links in README.md)." >&2
  exit 1
fi

BIN="$(find_bin)"
if [ -z "$BIN" ] || [ ! -x "$BIN" ]; then
  echo "error: llama-server not found. Build it with scripts/build_llama_cpp.sh" >&2
  echo "or set LLAMA_SERVER_BIN to an existing binary." >&2
  exit 1
fi

ARGS=(-m "$MODEL" --host "$HOST" --port "$PORT" -c "$CTX" --jinja)
if [ -n "$THREADS" ]; then
  ARGS+=(-t "$THREADS")
fi

if [ "$DAEMON" = 1 ]; then
  existing="$(daemon_pid)"
  if [ -n "$existing" ]; then
    echo "Switching models: stopping previous daemon (pid $existing) first."
    stop_daemon
  fi
  mkdir -p "$(dirname "$PIDFILE")"
  echo "Starting llama-server in background: $BIN ${ARGS[*]}"
  nohup "$BIN" "${ARGS[@]}" >>"$LOGFILE" 2>&1 &
  echo $! >"$PIDFILE"
  echo "Waiting for $(health_url) ..."
  for _ in $(seq 1 60); do
    if is_healthy; then
      echo "llama-server ready: http://$HOST:$PORT/v1 (model: $MODEL, pid $(cat "$PIDFILE"))"
      echo "Log: $LOGFILE  Stop with: scripts/load_model.sh --stop"
      exit 0
    fi
    sleep 1
  done
  echo "error: llama-server did not become healthy within 60s. See log: $LOGFILE" >&2
  tail -n 15 "$LOGFILE" >&2 || true
  exit 1
fi

echo "Serving $MODEL with $BIN on http://$HOST:$PORT/v1 (Ctrl+C to stop)"
exec "$BIN" "${ARGS[@]}"
