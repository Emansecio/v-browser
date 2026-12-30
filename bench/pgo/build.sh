#!/bin/bash
# The fastest release build: ThinLTO + PGO, reusing the workspace incremental store, blood daemon & ThinLTO cache.
#   bench/pgo/build.sh OUT [PROFILE]
#     - Reuses existing OUT.profdata automatically unless PGO_RETRAIN=1 is set.
#     - Shares the workspace store & blood daemon for fast incremental rebuilds (set BLOOD_COLD=1 for a clean cold rebuild).
set -euo pipefail
cd "$(dirname "$0")/../.."
abs_path() {
  python3 -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$1"
}
out=$(abs_path "$1"); profile=${2:-}
cpus=$(command -v nproc >/dev/null 2>&1 && nproc || sysctl -n hw.ncpu 2>/dev/null || echo 4)
os=$(uname -s)
mem_gb=0
if [[ "$os" == Linux ]] && [[ -r /proc/meminfo ]]; then
  mem_gb=$(awk '/^MemTotal:/ { printf "%d", ($2 + 524288) / 1048576 }' /proc/meminfo 2>/dev/null || echo 0)
elif [[ "$os" == Darwin ]]; then
  mem_bytes=$(sysctl -n hw.memsize 2>/dev/null || echo 0)
  mem_gb=$(( (mem_bytes + 536870912) / 1073741824 ))
fi
if (( mem_gb > 0 && mem_gb <= 18 )); then safe_jobs=2
elif (( mem_gb > 0 && mem_gb <= 26 )); then safe_jobs=3
else safe_jobs=$cpus; fi
if (( safe_jobs > cpus )); then safe_jobs=$cpus; fi
if (( safe_jobs < 1 )); then safe_jobs=1; fi
# The wrapper puts the functions that ordinary use calls next to each other (tools/order)
# while persisting the ThinLTO cache in .blood/thinlto-cache across rebuilds.
export ORDER_CLANG=${BLOOD_CC:-clang} BLOOD_CC=$PWD/tools/order/clang BLOOD_DIRECT_LD=0 BLOOD_LTO=thin
export THINLTO_CACHE_DIR="${THINLTO_CACHE_DIR:-$PWD/.blood/thinlto-cache}"
export BLOOD_CPU=${BLOOD_CPU:-native}
export BLOOD_THREADS=${BLOOD_THREADS:-$cpus} BLOOD_JOBS=${BLOOD_JOBS:-$safe_jobs} THINLTO_JOBS=${THINLTO_JOBS:-$safe_jobs}
find_profdata() {
  if [[ -n "${LLVM_PROFDATA:-}" ]]; then echo "$LLVM_PROFDATA"; return; fi
  local maj
  maj=$("$ORDER_CLANG" -dumpversion 2>/dev/null | cut -d. -f1 || true)
  if [[ -n "$maj" ]] && command -v "llvm-profdata-$maj" >/dev/null 2>&1; then command -v "llvm-profdata-$maj"; return; fi
  if command -v llvm-profdata >/dev/null 2>&1; then command -v llvm-profdata; return; fi
  if command -v xcrun >/dev/null 2>&1; then xcrun -f llvm-profdata 2>/dev/null && return; fi
  echo "error: llvm-profdata not found (install Xcode Command Line Tools or LLVM)" >&2; exit 1
}
merge=$(find_profdata)
run_timed() {
  local secs=$1; shift
  if command -v timeout >/dev/null 2>&1; then timeout "$secs" "$@"
  elif command -v gtimeout >/dev/null 2>&1; then gtimeout "$secs" "$@"
  else "$@"; fi
}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir -p "$THINLTO_CACHE_DIR"
if [[ "${BLOOD_COLD:-0}" == "1" ]]; then
  export BLOOD_QUERY_V2_COLD=1
  cold_db=$(mktemp -d "$tmp/db.XXXXXX")
  build() {
    BLOOD_DB="$cold_db" run_timed "${BUILD_LIMIT:-1800}" blood build pkg/app --release --opt 3 -o "$1"
  }
else
  # Share the workspace incremental store & persistent ThinLTO cache without holding a 13 GB daemon resident.
  build() {
    run_timed "${BUILD_LIMIT:-1800}" blood build pkg/app --release --opt 3 -o "$1"
  }
fi
if [[ -z $profile ]] && [[ "${PGO_RETRAIN:-0}" != "1" ]] && [[ -s "$out.profdata" ]]; then
  profile="$out.profdata"
fi
if [[ -z $profile ]]; then
  mkdir -p "$tmp/raw"
  ORDER_SKIP=1 BLOOD_PGO_GENERATE=$tmp/raw build "$tmp/instrumented"
  if [[ "$os" == Darwin ]]; then
    codesign --force --sign - --identifier dev.agent-browser.pgo "$tmp/instrumented" >/dev/null 2>&1 || true
  fi
  pgo_rounds=${PGO_ROUNDS:-1}
  train_jobs=${PGO_TRAIN_JOBS:-$cpus}
  for (( _r = 0; _r < pgo_rounds; _r++ )); do
    LLVM_PROFILE_FILE=$tmp/raw/%8m.profraw run_timed 600 node bench/pgo/train.mjs "$tmp/instrumented" --jobs "$train_jobs"
  done
  profile=$out.profdata
  "$merge" merge -o "$profile" "$tmp/raw"
fi
ORDER_REFRESH=1 BLOOD_PGO_USE=$(abs_path "$profile") build "$out"
if [[ "$os" == Darwin ]]; then
  codesign --force --sign - --identifier dev.agent-browser "$out"
fi
