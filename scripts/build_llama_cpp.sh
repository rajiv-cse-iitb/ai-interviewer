#!/usr/bin/env bash
# Clone llama.cpp locally and compile llama-server for serving the LFM3 GGUFs.
#
# Usage: scripts/build_llama_cpp.sh [options]
#   --update        git pull the existing clone before building
#   --clean         remove the build directory first (fresh configure)
#   --portable      build without -march=native (portable binary, slower)
#   --cuda          enable CUDA backend (requires nvcc)
#   --vulkan        enable Vulkan backend
#   --jobs N        parallel build jobs (default: number of cores)
#   --ref REF       git branch/tag to clone (default: upstream HEAD)
#   -h, --help      show this help
#
# The clone goes to vendor/llama.cpp (LLAMA_CPP_DIR) inside this repo and the
# server binary ends up at vendor/llama.cpp/build/bin/llama-server. The app
# and scripts/load_model.sh auto-detect that binary first, so no LLAMA_SERVER_BIN
# setting is needed. Safe to re-run: an existing clone is reused unless --update.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

REPO_URL="${LLAMA_CPP_REPO:-https://github.com/ggml-org/llama.cpp}"
DIR="${LLAMA_CPP_DIR:-$ROOT/vendor/llama.cpp}"
REF="${LLAMA_CPP_REF:-}"
BUILD_TYPE="${CMAKE_BUILD_TYPE:-Release}"
JOBS="${LLAMA_BUILD_JOBS:-$(nproc 2>/dev/null || echo 4)}"
UPDATE=0
CLEAN=0
NATIVE=ON
EXTRA_CMAKE=()

usage() { sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; }

while [ $# -gt 0 ]; do
  case "$1" in
    --update) UPDATE=1 ;;
    --clean) CLEAN=1 ;;
    --portable) NATIVE=OFF ;;
    --cuda) EXTRA_CMAKE+=(-DGGML_CUDA=ON) ;;
    --vulkan) EXTRA_CMAKE+=(-DGGML_VULKAN=ON) ;;
    --metal) EXTRA_CMAKE+=(-DGGML_METAL=ON) ;;
    --jobs) shift; JOBS="${1:?--jobs needs a number}" ;;
    --ref) shift; REF="${1:?--ref needs a branch or tag}" ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1 (try --help)" >&2; exit 2 ;;
  esac
  shift
done

for tool in git cmake; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "error: '$tool' not found. Install it first (e.g. apt install git cmake build-essential)." >&2
    exit 1
  fi
done
if ! command -v c++ >/dev/null 2>&1 && ! command -v g++ >/dev/null 2>&1; then
  echo "error: no C++ compiler found. Install build-essential." >&2
  exit 1
fi

# --- Clone (or reuse / update) -------------------------------------------------
if [ -d "$DIR/.git" ]; then
  if [ "$UPDATE" = 1 ]; then
    echo "Updating existing llama.cpp clone in $DIR"
    git -C "$DIR" pull --ff-only
  else
    echo "Reusing existing llama.cpp clone in $DIR (use --update to pull latest)"
  fi
elif [ -e "$DIR" ] && [ -n "$(ls -A "$DIR" 2>/dev/null)" ]; then
  echo "error: $DIR exists and is not a git clone. Move it aside or set LLAMA_CPP_DIR." >&2
  exit 1
else
  echo "Cloning $REPO_URL into $DIR"
  mkdir -p "$(dirname "$DIR")"
  if [ -n "$REF" ]; then
    git clone --depth 1 --branch "$REF" "$REPO_URL" "$DIR"
  else
    git clone --depth 1 "$REPO_URL" "$DIR"
  fi
fi

# --- Configure and build llama-server ------------------------------------------
BUILD_DIR="$DIR/build"
if [ "$CLEAN" = 1 ] && [ -d "$BUILD_DIR" ]; then
  echo "Removing previous build directory $BUILD_DIR"
  rm -rf "$BUILD_DIR"
fi

echo "Configuring ($BUILD_TYPE, GGML_NATIVE=$NATIVE, jobs=$JOBS)"
cmake -S "$DIR" -B "$BUILD_DIR" \
  -DCMAKE_BUILD_TYPE="$BUILD_TYPE" \
  -DGGML_NATIVE="$NATIVE" \
  "${EXTRA_CMAKE[@]}"

echo "Building llama-server"
cmake --build "$BUILD_DIR" --parallel "$JOBS" --target llama-server

BIN="$BUILD_DIR/bin/llama-server"
if [ ! -x "$BIN" ]; then
  BIN="$(find "$BUILD_DIR" -name llama-server -type f -perm -u+x 2>/dev/null | head -n 1 || true)"
fi
if [ -z "${BIN:-}" ] || [ ! -x "$BIN" ]; then
  echo "error: build finished but llama-server binary not found under $BUILD_DIR" >&2
  exit 1
fi

echo "llama-server built: $BIN"
"$BIN" --version 2>&1 | head -n 2 || true
echo
echo "Done. The app auto-detects this binary. To serve a model directly:"
echo "  scripts/load_model.sh fast        # foreground"
echo "  scripts/load_model.sh quality --daemon"
echo "Or pin it explicitly: export LLAMA_SERVER_BIN=\"$BIN\""
