#!/bin/bash
# The fastest release build: ThinLTO + PGO + symbol ordering (tools/order).
#   bench/pgo/build.sh OUT [PROFILE]
#     - Instant no-op (<0.15s) when OUT already matches (tree_hash, profdata, symbol-order, flags);
#       override with FORCE_REBUILD=1 or PGO_RETRAIN=1.
#     - Reuses existing OUT.profdata or shared .blood/pgo/*.profdata in 1 pass unless PGO_RETRAIN=1.
#     - On 2-pass PGO builds:
#         * Linux Pass 1 uses ThinLTO with --lto-O0 --lto-CGO0 (12x faster link, 100% identical CFG hashes).
#         * macOS Pass 1 uses -O3 no-LTO (0.5s link, 100% identical CFG hashes) and upgrades Pass 2 to ThinLTO.
#         * If the current tree's IR is already captured, BOTH Pass 1 and Pass 2 run via IR-replay (ZERO Blood calls).
#         * Otherwise, Blood runs ONCE in Pass 1 and Pass 2 replays directly from captured IR shards.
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

# During Blood emit, Blood holds its heap before release_for_emit; during IR-replay Blood has already
# exited (0 MB RAM), so ThinLTO replay safely uses up to 8 threads even on 16 GB Apple Silicon Macs.
if (( mem_gb > 0 && mem_gb <= 18 )); then
  safe_jobs=6
  safe_lto_jobs=4
  replay_lto_jobs=8
elif (( mem_gb > 0 && mem_gb <= 26 )); then
  safe_jobs=8
  safe_lto_jobs=6
  replay_lto_jobs=10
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
export BLOOD_QUERY_CACHE_MB="${BLOOD_QUERY_CACHE_MB:-256}"

# Pass-1 LTO strategy: Linux lld supports --lto-O0 --lto-CGO0 (12x faster ThinLTO link with 100%
# identical PGO hashes); macOS ld64 lacks it, so no-LTO -O3 (0.5s link, 100% identical hashes) wins.
if [[ -z "${PGO_GEN_LTO:-}" ]]; then
  if [[ "$os" == Darwin ]]; then
    pgo_gen_lto="off"
  else
    pgo_gen_lto="thin"
  fi
else
  pgo_gen_lto="$PGO_GEN_LTO"
fi

thinlto_root="${THINLTO_CACHE_DIR:-$PWD/.blood/thinlto-cache}"
thinlto_gen="$thinlto_root/pgo-gen"
thinlto_use="$thinlto_root/pgo-use"
pgo_dir="${PGO_CACHE_DIR:-$PWD/.blood/pgo}"
ir_store="$pgo_dir/ir-store"
link_cap="$pgo_dir/link-cap"
gen_objs="$pgo_dir/gen-objs"
gen_replay_objs="$pgo_dir/gen-replay-objs"
use_objs="$pgo_dir/use-objs"
blood_use_objs="$pgo_dir/blood-use-objs"
gen_profdir="$pgo_dir/gen-profdir"
mkdir -p "$thinlto_gen" "$thinlto_use" "$ir_store" "$link_cap/extra" \
  "$gen_objs" "$gen_replay_objs" "$use_objs" "$blood_use_objs" "$gen_profdir"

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

compute_build_fingerprint() {
  local t_hash=$1 prof_path=$2
  python3 - "$t_hash" "$prof_path" "${ORDER_LIST:-$PWD/tools/order/functions.txt}" "$BLOOD_CPU" "$ORDER_CLANG" <<'PY'
import hashlib, pathlib, sys
t_hash, prof_p, order_p, cpu, cc = sys.argv[1:6]
h = hashlib.sha256()
h.update(f"pgo-out-v1\0{t_hash}\0{cpu}\0{cc}\0".encode())
for p_str in (prof_p, order_p):
    p = pathlib.Path(p_str)
    if p.is_file():
        with p.open("rb") as f:
            while True:
                c = f.read(1 << 20)
                if not c: break
                h.update(c)
    h.update(b"\0")
print(h.hexdigest())
PY
}

stamp_matches_out() {
  local bin_path=$1 fp=$2
  local stamp_file="$bin_path.build-stamp"
  [[ -x "$bin_path" ]] && [[ -s "$bin_path" ]] && [[ -f "$stamp_file" ]] || return 1
  python3 - "$bin_path" "$stamp_file" "$fp" <<'PY'
import os, pathlib, sys
bin_p, stamp_p, fp = sys.argv[1:4]
st = os.stat(bin_p)
expected = f"{fp}\t{st.st_size}\t{st.st_mtime_ns}"
actual = pathlib.Path(stamp_p).read_text(encoding="utf-8").strip()
raise SystemExit(0 if actual == expected else 1)
PY
}

write_build_stamp() {
  local bin_path=$1 fp=$2
  local stamp_file="$bin_path.build-stamp"
  python3 - "$bin_path" "$stamp_file" "$fp" <<'PY'
import os, pathlib, sys
bin_p, stamp_p, fp = sys.argv[1:4]
st = os.stat(bin_p)
pathlib.Path(stamp_p).write_text(f"{fp}\t{st.st_size}\t{st.st_mtime_ns}\n", encoding="utf-8")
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

# Preserve existing warm .blood/store-main whenever present (cold mode discards it and re-typechecks
# everything from zero, which is 5-13 min slower). Default to BLOOD_COLD=1 only on a brand-new checkout
# without a warm store on 8+ CPU / <= 18 GB hosts, or when BLOOD_COLD=1 is explicitly set.
if [[ -z "${BLOOD_COLD+x}" ]]; then
  if [[ ! -d .blood/store-main/k2-objects ]] && (( cpus >= 8 )) && (( mem_gb > 0 && mem_gb <= 18 )); then
    BLOOD_COLD=1
  else
    BLOOD_COLD=0
  fi
fi

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

run_blood_pass() {
  local mode=$1 target_out=$2 lto_mode=$3 lto_dir=$4 obj_dir=$5
  if [[ "$BLOOD_COLD" == "1" ]]; then
    local cold_db
    cold_db=$(mktemp -d "$tmp/db.XXXXXX")
    BLOOD_QUERY_V2_COLD=1 BLOOD_DB="$cold_db" BLOOD_LTO="$lto_mode" \
      BLOOD_OBJ_CACHE="$obj_dir" THINLTO_CACHE_DIR="$lto_dir" THINLTO_JOBS="${THINLTO_JOBS:-$safe_lto_jobs}" \
      run_timed "${BUILD_LIMIT:-1800}" blood build pkg/app --release --opt 3 -o "$target_out"
  else
    BLOOD_LTO="$lto_mode" BLOOD_OBJ_CACHE="$obj_dir" \
      THINLTO_CACHE_DIR="$lto_dir" THINLTO_JOBS="${THINLTO_JOBS:-$safe_lto_jobs}" \
      run_timed "${BUILD_LIMIT:-1800}" blood --store-branch main build pkg/app --release --opt 3 -o "$target_out"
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

# Instant no-op fast-path (<0.15s) when OUT already matches tree + profdata + symbol-order + flags.
if [[ -n "$profile" ]] && [[ "${FORCE_REBUILD:-0}" != "1" ]] && [[ "${ORDER_REFRESH:-0}" != "1" ]]; then
  prof_abs=$(abs_path "$profile")
  build_fp=$(compute_build_fingerprint "$tree_hash" "$prof_abs")
  if stamp_matches_out "$out" "$build_fp"; then
    echo "[pgo] up to date ($out matches tree + profdata; set FORCE_REBUILD=1 to rebuild)" >&2
    exit 0
  fi
fi

if [[ -z "$profile" ]]; then
  retrained=1
  mkdir -p "$tmp/raw"

  pass1_replayed=0
  if [[ -n "$captured_hash" ]] && [[ "$captured_hash" == "$tree_hash" ]] && [[ "${PGO_NO_REPLAY:-0}" != "1" ]]; then
    set +e
    python3 bench/pgo/replay_pass2.py \
      --mode gen \
      --ir-store "$ir_store" \
      --link-capture "$link_cap" \
      --gen-profdir "$gen_profdir" \
      --gen-lto "$pgo_gen_lto" \
      --out "$tmp/instrumented" \
      --real-cc "$ORDER_CLANG" \
      --linker-wrapper "$PWD/tools/order/clang" \
      --thinlto-cache "$thinlto_gen" \
      --obj-cache "$gen_replay_objs" \
      --jobs "${PGO_PASS1_JOBS:-$cpus}" \
      --lto-jobs "${THINLTO_JOBS:-$replay_lto_jobs}"
    p1_rc=$?
    set -e
    if [[ "$p1_rc" == "0" ]]; then
      pass1_replayed=1
    elif [[ "$p1_rc" != "10" ]]; then
      exit "$p1_rc"
    fi
  fi

  if [[ "$pass1_replayed" == "0" ]]; then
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
      run_blood_pass gen "$tmp/instrumented" "$pgo_gen_lto" "$thinlto_gen" "$gen_objs"

    rm -rf "$link_cap"
    mv "$stage_cap" "$link_cap"
    seal_ir_capture_if_complete "$tree_hash"
    if [[ -f "$link_cap/tree.sha256" ]]; then
      captured_hash="$tree_hash"
    fi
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
    --mode use \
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
    run_blood_pass use "$out" thin "$thinlto_use" "${BLOOD_OBJ_CACHE:-$blood_use_objs}"
  rm -rf "$link_cap"
  mv "$stage_cap" "$link_cap"
  seal_ir_capture_if_complete "$tree_hash"
fi

if [[ "$os" == Darwin ]] && [[ "${SKIP_CODESIGN:-0}" != "1" ]]; then
  codesign --force --sign - --identifier dev.agent-browser "$out"
fi

build_fp=$(compute_build_fingerprint "$tree_hash" "$prof_abs")
write_build_stamp "$out" "$build_fp"
