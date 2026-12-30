#!/bin/bash
# The fastest release build: ThinLTO + PGO + symbol ordering (tools/order).
#   bench/pgo/build.sh OUT [PROFILE]
#     - Reuses existing OUT.profdata or shared .blood/pgo/*.profdata automatically unless PGO_RETRAIN=1 is set.
#     - On 2-pass PGO builds, captures Blood's emitted LLVM IR in Pass 1 and replays Pass 2 directly through
#       Clang + ThinLTO + symbol ordering, eliminating the entire second 14-21 GB Blood compiler invocation.
#     - On <= 22 GB RAM hosts (e.g. 16 GB Apple Silicon Macs), defaults to disposable Blood query mode
#       (BLOOD_QUERY_V2_COLD=1) to prevent multi-GB swap thrashing during close/rebase.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$HOME/.blood/bin:$PATH"
abs_path() {
  python3 -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$1"
}
out=$(abs_path "$1"); profile=${2:-}
mkdir -p "$(dirname "$out")"
cpus=$(command -v nproc >/dev/null 2>&1 && nproc || sysctl -n hw.ncpu 2>/dev/null || echo 4)
os=$(uname -s)
arch=$(uname -m)
mem_gb=0
if [[ "$os" == Linux ]] && [[ -r /proc/meminfo ]]; then
  mem_gb=$(awk '/^MemTotal:/ { printf "%d", ($2 + 524288) / 1048576 }' /proc/meminfo 2>/dev/null || echo 0)
elif [[ "$os" == Darwin ]]; then
  mem_bytes=$(sysctl -n hw.memsize 2>/dev/null || echo 0)
  mem_gb=$(( (mem_bytes + 536870912) / 1073741824 ))
fi

# Blood reaches its memory peak BEFORE spawning external `clang -c -flto=thin` children (~110 MB RSS each)
# and sleeps after release_for_emit. Using up to 6 Clang bitcode workers and 4 ThinLTO threads on 16 GB Macs
# keeps peak memory below the pre-emit peak while utilizing Apple Silicon performance cores.
if (( mem_gb > 0 && mem_gb <= 18 )); then
  safe_jobs=6
  safe_lto_jobs=4
  replay_lto_jobs=6
elif (( mem_gb > 0 && mem_gb <= 26 )); then
  safe_jobs=8
  safe_lto_jobs=6
  replay_lto_jobs=8
else
  safe_jobs=$cpus
  safe_lto_jobs=$cpus
  replay_lto_jobs=$cpus
fi
if (( safe_jobs > cpus )); then safe_jobs=$cpus; fi
if (( safe_jobs < 1 )); then safe_jobs=1; fi
if (( safe_lto_jobs > cpus )); then safe_lto_jobs=$cpus; fi
if (( safe_lto_jobs < 1 )); then safe_lto_jobs=1; fi
if (( replay_lto_jobs > cpus )); then replay_lto_jobs=$cpus; fi
if (( replay_lto_jobs < 1 )); then replay_lto_jobs=1; fi

# Resolve real Clang when BLOOD_CC wasn't already pointing to a real compiler.
real_clang=${ORDER_CLANG:-${BLOOD_CC:-clang}}
if [[ "$real_clang" == "$PWD/tools/order/clang" ]] || [[ "$real_clang" == "tools/order/clang" ]]; then
  real_clang=clang
fi
if ! command -v "$real_clang" >/dev/null 2>&1; then
  for cand in clang clang-22 clang-21 clang-20 clang-19 clang-18 clang-17 clang-16; do
    if command -v "$cand" >/dev/null 2>&1; then real_clang=$cand; break; fi
  done
fi

export ORDER_CLANG="$real_clang"
export BLOOD_CC="$PWD/tools/order/clang"
export BLOOD_DIRECT_LD=0
export BLOOD_LTO=thin
export BLOOD_CPU="${BLOOD_CPU:-native}"
export BLOOD_THREADS="${BLOOD_THREADS:-$cpus}"
export BLOOD_JOBS="${BLOOD_JOBS:-$safe_jobs}"

thinlto_root="${THINLTO_CACHE_DIR:-$PWD/.blood/thinlto-cache}"
thinlto_gen="$thinlto_root/pgo-gen"
thinlto_use="$thinlto_root/pgo-use"
pgo_dir="${PGO_CACHE_DIR:-$PWD/.blood/pgo}"
ir_store="$pgo_dir/ir-store"
link_cap="$pgo_dir/link-cap"
gen_objs="$pgo_dir/gen-objs"
use_objs="$pgo_dir/use-objs"
gen_profdir="$pgo_dir/gen-profdir"
mkdir -p "$thinlto_gen" "$thinlto_use" "$ir_store" "$link_cap/extra" "$gen_objs" "$use_objs" "$gen_profdir"

clang_maj=$("$ORDER_CLANG" -dumpversion 2>/dev/null | cut -d. -f1 || echo "0")
shared_profile="$pgo_dir/v-browser-${os}-${arch}-clang${clang_maj}.profdata"

find_profdata() {
  if [[ -n "${LLVM_PROFDATA:-}" ]]; then echo "$LLVM_PROFDATA"; return; fi
  if [[ -n "$clang_maj" ]] && command -v "llvm-profdata-$clang_maj" >/dev/null 2>&1; then command -v "llvm-profdata-$clang_maj"; return; fi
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

compute_tree_hash() {
  python3 - "$ORDER_CLANG" "$BLOOD_CPU" <<'PY'
import hashlib, os, pathlib, subprocess, sys
cc, cpu = sys.argv[1], sys.argv[2]
h = hashlib.sha256()
h.update(f"tree-v1\0{cpu}\0".encode())
for cmd in (["blood", "--version"], [cc, "--version"]):
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=5)
    except Exception:
        out = b"unknown"
    h.update(out + b"\0")
ws = pathlib.Path("workspace.blood")
if ws.is_file():
    h.update(b"workspace.blood\0" + ws.read_bytes() + b"\0")
pkgs = pathlib.Path(".blood/pkgs")
if pkgs.is_dir():
    h.update(b"pkgs:" + ",".join(sorted(os.listdir(pkgs))).encode() + b"\0")
pkg_root = pathlib.Path("pkg")
if pkg_root.is_dir():
    for dirpath, dirnames, filenames in os.walk(pkg_root):
        dirnames.sort()
        for fn in sorted(filenames):
            fp = os.path.join(dirpath, fn)
            try:
                h.update(fp.encode() + b"\0" + pathlib.Path(fp).read_bytes() + b"\0")
            except OSError:
                pass
print(h.hexdigest())
PY
}

seal_ir_capture_if_complete() {
  local expected_hash=$1
  python3 - "$ir_store" "$link_cap" "$expected_hash" <<'PY'
import os, pathlib, sys
ir_store, link_cap, digest = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
rsp = link_cap / "link.rsp"
args0 = link_cap / "link.args0"
if not rsp.is_file() or not args0.is_file():
    raise SystemExit(0)
items = [l.strip() for l in rsp.read_text().splitlines() if l.strip()]
if not items:
    raise SystemExit(0)
keep_bases = set()
for idx, item in enumerate(items, 1):
    b = os.path.basename(item)
    keep_bases.add(b)
    has_ir = (ir_store / f"{b}.args0").is_file()
    has_extra = (link_cap / "extra" / f"{idx}-{b}").is_file()
    if not has_ir and not has_extra:
        raise SystemExit(0)
    if not has_ir and b.startswith("o") and b.endswith(".o") and len(b) == 67 and ".rosetta." not in b:
        raise SystemExit(0)
(link_cap / "tree.sha256").write_text(digest + "\n")
# Prune unreferenced old IR shards if ir_store grows past ~550 shards
all_args0 = [p for p in ir_store.glob("*.args0") if p.is_file()]
if len(all_args0) > 550:
    stale = [p for p in all_args0 if p.name[:-6] not in keep_bases]
    stale.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for old in stale[120:]:
        stem = old.name[:-6]
        for cand in ir_store.glob(f"{stem}*"):
            try:
                cand.unlink()
            except OSError:
                pass
PY
}

# Default to disposable query mode on <= 22 GB RAM machines (prevents +12 GB close/rebase swap storms)
# or when no warm store exists yet. Set BLOOD_COLD=0 to force incremental store publication on 32+ GB hosts.
if [[ -z "${BLOOD_COLD+x}" ]]; then
  if (( mem_gb > 0 && mem_gb <= 22 )) || [[ ! -d .blood/store-main/k2-objects ]]; then
    BLOOD_COLD=1
  else
    BLOOD_COLD=0
  fi
fi

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

run_blood_pass() {
  local mode=$1 target_out=$2 branch=$3 lto_dir=$4 obj_dir=$5
  if [[ "$BLOOD_COLD" == "1" ]]; then
    local cold_db
    cold_db=$(mktemp -d "$tmp/db.XXXXXX")
    BLOOD_QUERY_V2_COLD=1 BLOOD_DB="$cold_db" THINLTO_CACHE_DIR="$lto_dir" THINLTO_JOBS="${THINLTO_JOBS:-$safe_lto_jobs}" \
      run_timed "${BUILD_LIMIT:-1800}" blood build pkg/app --release --opt 3 -o "$target_out"
  else
    BLOOD_OBJ_CACHE="$obj_dir" THINLTO_CACHE_DIR="$lto_dir" THINLTO_JOBS="${THINLTO_JOBS:-$safe_lto_jobs}" \
      run_timed "${BUILD_LIMIT:-1800}" blood --store-branch "$branch" build pkg/app --release --opt 3 -o "$target_out"
  fi
}

# Reuse existing OUT.profdata or shared .blood/pgo profile automatically unless PGO_RETRAIN=1 is set.
retrained=0
if [[ -z "$profile" ]] && [[ "${PGO_RETRAIN:-0}" != "1" ]]; then
  if [[ -s "$out.profdata" ]]; then
    profile="$out.profdata"
    if [[ ! -s "$shared_profile" ]]; then cp -f "$profile" "$shared_profile" 2>/dev/null || true; fi
  elif [[ -s "$shared_profile" ]]; then
    cp -f "$shared_profile" "$out.profdata" 2>/dev/null || true
    profile="$shared_profile"
  fi
fi

tree_hash=$(compute_tree_hash)
captured_hash=""
if [[ -f "$link_cap/tree.sha256" ]]; then
  captured_hash=$(tr -d '[:space:]' <"$link_cap/tree.sha256" || true)
fi

if [[ -z "$profile" ]]; then
  retrained=1
  mkdir -p "$tmp/raw"
  # Keep gen_objs strictly paired with ir_store so cached Pass-1 objects always have captured .ll shards.
  if [[ ! -f "$ir_store/.gen_objs_paired" ]]; then
    rm -rf "$gen_objs"
    mkdir -p "$gen_objs"
    touch "$ir_store/.gen_objs_paired"
  fi
  stage_cap="$tmp/link-cap-gen"
  mkdir -p "$stage_cap/extra"

  ORDER_SKIP=1 \
  BLOOD_PGO_GENERATE="$gen_profdir" \
  PGO_IR_STORE="$ir_store" \
  PGO_LINK_CAPTURE="$stage_cap" \
    run_blood_pass gen "$tmp/instrumented" pgo-gen "$thinlto_gen" "$gen_objs"

  rm -rf "$link_cap"
  mv "$stage_cap" "$link_cap"
  seal_ir_capture_if_complete "$tree_hash"
  if [[ -f "$link_cap/tree.sha256" ]]; then
    captured_hash="$tree_hash"
  fi

  if [[ "$os" == Darwin ]]; then
    codesign --force --sign - --identifier dev.agent-browser.pgo "$tmp/instrumented" >/dev/null 2>&1 || true
  fi
  pgo_rounds=${PGO_ROUNDS:-1}
  train_jobs=${PGO_TRAIN_JOBS:-$cpus}
  for (( _r = 0; _r < pgo_rounds; _r++ )); do
    LLVM_PROFILE_FILE="$tmp/raw/%4m.profraw" run_timed 600 node bench/pgo/train.mjs "$tmp/instrumented" --jobs "$train_jobs"
  done
  "$merge" merge -o "$shared_profile.tmp.$$" "$tmp/raw"
  mv -f "$shared_profile.tmp.$$" "$shared_profile"
  cp -f "$shared_profile" "$out.profdata"
  profile="$out.profdata"
fi

prof_abs=$(abs_path "$profile")
# Refresh symbol map on fresh PGO retraining (or if no cached symbol-order exists yet); use fast 1-pass link otherwise.
default_refresh=0
if [[ "$retrained" == "1" ]]; then default_refresh=1; fi
order_refresh="${ORDER_REFRESH:-$default_refresh}"

replayed=0
if [[ -n "$captured_hash" ]] && [[ "$captured_hash" == "$tree_hash" ]] && [[ "${PGO_NO_REPLAY:-0}" != "1" ]]; then
  set +e
  python3 bench/pgo/replay_pass2.py \
    --ir-store "$ir_store" \
    --link-capture "$link_cap" \
    --profdata "$prof_abs" \
    --out "$out" \
    --real-cc "$ORDER_CLANG" \
    --linker-wrapper "$PWD/tools/order/clang" \
    --thinlto-cache "$thinlto_use" \
    --obj-cache "$use_objs" \
    --jobs "${PGO_PASS2_JOBS:-$cpus}" \
    --lto-jobs "${THINLTO_JOBS:-$replay_lto_jobs}" \
    --order-refresh "$order_refresh"
  replay_rc=$?
  set -e
  if [[ "$replay_rc" == "0" ]]; then
    replayed=1
  elif [[ "$replay_rc" != "10" ]]; then
    exit "$replay_rc"
  fi
fi

if [[ "$replayed" == "0" ]]; then
  stage_cap="$tmp/link-cap-use"
  mkdir -p "$stage_cap/extra"
  ORDER_REFRESH="$order_refresh" \
  BLOOD_PGO_USE="$prof_abs" \
  PGO_IR_STORE="$ir_store" \
  PGO_LINK_CAPTURE="$stage_cap" \
    run_blood_pass use "$out" main "$thinlto_use" "${BLOOD_OBJ_CACHE:-$HOME/.cache/blood/objs}"
  rm -rf "$link_cap"
  mv "$stage_cap" "$link_cap"
  seal_ir_capture_if_complete "$tree_hash"
fi

if [[ "$os" == Darwin ]]; then
  codesign --force --sign - --identifier dev.agent-browser "$out"
fi
