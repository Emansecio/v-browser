#!/bin/sh
# Shared POSIX build environment helper for bench/pgo/build.sh, scripts/install-macos.sh,
# install.sh, and CI workflows. Keeps CPU/RAM sizing, Clang resolution, cold/warm selection,
# and bloated memo.pack self-healing in one permanent place.

vb_detect_host() {
    os=$(uname -s)
    arch=$(uname -m)
    cpus=$(command -v nproc >/dev/null 2>&1 && nproc || sysctl -n hw.ncpu 2>/dev/null || echo 4)
    mem_gb=0
    if test "$os" = "Linux" && test -r /proc/meminfo; then
        mem_gb=$(awk '/^MemTotal:/ { printf "%d", ($2 + 524288) / 1048576 }' /proc/meminfo 2>/dev/null || echo 0)
    elif test "$os" = "Darwin"; then
        mem_bytes=$(sysctl -n hw.memsize 2>/dev/null || echo 0)
        mem_gb=$(( (mem_bytes + 536870912) / 1073741824 ))
    fi

    # Keep BLOOD_JOBS aligned with available CPUs (capped at 6 on <=18 GB):
    # lowering BLOOD_JOBS to 2 did not reduce Blood's bake->emit RAM peak (14.8 vs 14.6 GiB)
    # while slowing frontend/emit by 43-60%.
    if test "$mem_gb" -gt 0 && test "$mem_gb" -le 18; then
        safe_jobs=6
        safe_lto_jobs=4
        replay_lto_jobs=8
        default_daemon_mb=4096
    elif test "$mem_gb" -gt 0 && test "$mem_gb" -le 26; then
        safe_jobs=8
        safe_lto_jobs=6
        replay_lto_jobs=10
        default_daemon_mb=8192
    else
        safe_jobs=$cpus
        safe_lto_jobs=$cpus
        replay_lto_jobs=$cpus
        default_daemon_mb=16384
    fi
    if test "$safe_jobs" -gt "$cpus"; then safe_jobs=$cpus; fi
    if test "$safe_jobs" -lt 1; then safe_jobs=1; fi
    if test "$safe_lto_jobs" -gt "$cpus"; then safe_lto_jobs=$cpus; fi
    if test "$safe_lto_jobs" -lt 1; then safe_lto_jobs=1; fi
    if test "$replay_lto_jobs" -gt "$cpus"; then replay_lto_jobs=$cpus; fi
    if test "$replay_lto_jobs" -lt 1; then replay_lto_jobs=1; fi
}

vb_resolve_clang() {
    vb_cc=${ORDER_CLANG:-${BLOOD_CC:-clang}}
    if test "$vb_cc" = "$PWD/tools/order/clang" || test "$vb_cc" = "tools/order/clang"; then
        vb_cc=clang
    fi
    if ! command -v "$vb_cc" >/dev/null 2>&1; then
        for cand in clang clang-22 clang-21 clang-20 clang-19 clang-18 clang-17 clang-16; do
            if command -v "$cand" >/dev/null 2>&1; then
                vb_cc=$cand
                break
            fi
        done
    fi
    printf '%s\n' "$vb_cc"
}

vb_file_mb() {
    if test -f "$1"; then
        awk 'BEGIN { printf "%d", ('"$(wc -c < "$1" 2>/dev/null || echo 0)"' + 524288) / 1048576 }'
    else
        echo 0
    fi
}

# Blood 0.0.21 can spin indefinitely on a single thread when k2-cache/build/memo.pack or memo.a
# bloats after many edits across branches (verified: 1.8 GiB memo.pack + 200 MiB memo.a hung 19m+
# even with BLOOD_QUERY_CACHE_MB=4096 and zero edits; removing memo.* immediately restored all cores).
vb_guard_memo_bloat() {
    store_dir=${1:-.blood/store-main}
    if test "${BLOOD_KEEP_MEMO:-0}" = "1"; then return 0; fi
    memo_root="$store_dir/k2-cache/build"
    test -d "$memo_root" || return 0
    if test "${mem_gb:-0}" -gt 0 && test "${mem_gb:-0}" -le 18; then
        default_max_pack=256
    else
        default_max_pack=512
    fi
    max_pack_mb=${BLOOD_MEMO_MAX_MB:-$default_max_pack}
    max_log_mb=${BLOOD_MEMO_LOG_MAX_MB:-64}
    for memo_dir in "$memo_root" "$memo_root/spare"; do
        test -d "$memo_dir" || continue
        pack_mb=$(vb_file_mb "$memo_dir/memo.pack")
        log_mb=$(vb_file_mb "$memo_dir/memo.a")
        if test "$pack_mb" -gt "$max_pack_mb" || test "$log_mb" -gt "$max_log_mb"; then
            echo "[build-env] resetting bloated Blood memo cache in $memo_dir (memo.pack=${pack_mb}M, memo.a=${log_mb}M) to avoid single-thread stall" >&2
            rm -f "$memo_dir/memo.pack" "$memo_dir/memo.a"
        fi
    done
    obj_dir="$store_dir/k2-objects"
    if test -d "$obj_dir"; then
        obj_mb=$(du -sm "$obj_dir" 2>/dev/null | awk '{print $1}' || echo 0)
        max_obj_mb=${BLOOD_OBJ_MAX_MB:-2048}
        if test "${obj_mb:-0}" -gt "$max_obj_mb"; then
            echo "[build-env] pruning bloated $obj_dir (${obj_mb}M > ${max_obj_mb}M) to keep warm builds under 16 GB RAM" >&2
            python3 - "$obj_dir" <<'PY'
import os, pathlib, sys
root = pathlib.Path(sys.argv[1])
files = []
for p in root.rglob("*"):
    if p.is_file():
        try:
            st = p.stat()
            files.append((st.st_mtime, st.st_size, p))
        except OSError:
            pass
files.sort(reverse=True)
kept = 0
cap = 900 * 1024 * 1024
for _, sz, p in files:
    if kept + sz <= cap:
        kept += sz
    else:
        try:
            p.unlink()
        except OSError:
            pass
PY
        fi
    fi
}

vb_should_cold() {
    # $1 = current BLOOD_COLD setting ("" / "auto" / "0" / "1")
    mode=${1:-auto}
    if test "$mode" = "1"; then
        echo 1
    elif test "$mode" = "0"; then
        echo 0
    elif test "$os" = "Linux" && test "$mem_gb" -gt 0 && test "$mem_gb" -le 18; then
        echo 1
    elif test ! -d .blood/store-main/k2-objects && test "$cpus" -ge 8 && test "$mem_gb" -gt 0 && test "$mem_gb" -le 18; then
        echo 1
    else
        echo 0
    fi
}
