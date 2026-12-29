#!/bin/bash
# The fastest release build: ThinLTO, optimized for what an instrumented build does on public pages.
#   bench/pgo/build.sh OUT [PROFILE]     with PROFILE, an earlier OUT.profdata, only the last step
# Two builds of 3 to 4 minutes and 12 GB each, one after the other: never two at once on 16 GB.
set -euo pipefail
cd "$(dirname "$0")/../.."
abs_path() {
  python3 -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$1"
}
out=$(abs_path "$1"); profile=${2:-}
cpus=$(command -v nproc >/dev/null 2>&1 && nproc || sysctl -n hw.ncpu 2>/dev/null || echo 4)
# The wrapper puts the functions that ordinary use calls next to each other (tools/order).
export ORDER_CLANG=${BLOOD_CC:-clang} BLOOD_CC=$PWD/tools/order/clang BLOOD_DIRECT_LD=0 BLOOD_LTO=thin BLOOD_QUERY_V2_COLD=1
export BLOOD_CPU=${BLOOD_CPU:-native}
export BLOOD_THREADS=${BLOOD_THREADS:-$cpus} BLOOD_JOBS=${BLOOD_JOBS:-$cpus}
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
build() {
  local db
  db=$(mktemp -d "$tmp/db.XXXXXX")
  BLOOD_DB="$db" run_timed "${BUILD_LIMIT:-1200}" blood build pkg/app --release --opt 3 -o "$1"
}
if [[ -z $profile ]]; then
  mkdir -p "$tmp/raw"
  BLOOD_PGO_GENERATE=$tmp/raw build "$tmp/instrumented"
  if [[ "$(uname -s)" == Darwin ]]; then
    codesign --force --sign - --identifier dev.agent-browser.pgo "$tmp/instrumented" >/dev/null 2>&1 || true
  fi
  for _ in 1 2; do LLVM_PROFILE_FILE=$tmp/raw/%8m.profraw run_timed 600 node bench/pgo/train.mjs "$tmp/instrumented"; done
  profile=$out.profdata
  "$merge" merge -o "$profile" "$tmp/raw"
fi
BLOOD_PGO_USE=$(abs_path "$profile") build "$out"
if [[ "$(uname -s)" == Darwin ]]; then
  codesign --force --sign - --identifier dev.agent-browser "$out"
fi
