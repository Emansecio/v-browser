#!/bin/sh
# Build (or download), ad-hoc sign, verify, and install agent-browser natively on macOS / Linux.
# Usage:
#   ./scripts/install-macos.sh [--prefix ~/.local] [--download | --fast-build | --dev | --pgo | --pgo-retrain | --plain] [--recheck] [--register-mcp]
set -eu

prefix="${PREFIX:-$HOME/.local}"
repo="${VBROWSER_REPO:-Emansecio/v-browser}"
register_mcp=0
recheck=0
use_daemon=0
pgo_retrain=0
build_mode="thinlto"
while test $# -gt 0; do
    case "$1" in
        --prefix) shift; prefix="$1" ;;
        --download) build_mode="download" ;;
        --fast-build|--fast) build_mode="fast" ;;
        --dev) build_mode="dev" ;;
        --pgo) build_mode="pgo" ;;
        --pgo-retrain) build_mode="pgo"; pgo_retrain=1 ;;
        --plain) build_mode="plain" ;;
        --daemon) use_daemon=1 ;;
        --recheck) recheck=1 ;;
        --register-mcp) register_mcp=1 ;;
        -h|--help)
            cat <<'EOF'
Usage: ./scripts/install-macos.sh [OPTIONS]
  --download      Download latest prebuilt release binary (~3s, falls back to fast local build if none published)
  --fast-build    Fast release build (--release --opt 2, no LTO, direct lld/ld64 + isolated obj cache)
  --dev           Fastest dev build (--dev --opt 0 via blood daemon + isolated obj cache)
  --pgo           Maximum speed ThinLTO + PGO build (<0.15s no-op, 1-pass reuse, or fast 2-pass)
  --pgo-retrain   Force fresh PGO profile retraining (zero-Blood IR-replay when tree IR is already captured)
  --plain         Standard --release --opt 3 build with direct lld/ld64 (no ThinLTO + isolated obj cache)
  --daemon        Keep blood daemon warm for release builds (bounded by BLOOD_DAEMON_MAX_MB)
  --recheck       Force re-running ./install.sh doctor and toolchain verification
  --prefix DIR    Install destination prefix (default: ~/.local)
  --register-mcp  Register v-browser in Claude Code / Codex MCP config
Default mode: ThinLTO with symbol ordering, isolated obj cache & persistent ThinLTO cache.
EOF
            exit 0 ;;
        *) echo "Unknown flag: $1" >&2; exit 2 ;;
    esac
    shift
done

os=$(uname -s)
arch=$(uname -m)
cpus=$(command -v nproc >/dev/null 2>&1 && nproc || sysctl -n hw.ncpu 2>/dev/null || echo 4)
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
mkdir -p out "$prefix/bin"

try_download() {
    case "$os/$arch" in
        Darwin/arm64) asset="v-browser-darwin-arm64.tar.gz" ;;
        Linux/x86_64) asset="v-browser-linux-x86_64.tar.gz" ;;
        *) echo "No prebuilt release asset for $os/$arch; falling back to local build." >&2; return 1 ;;
    esac
    url="https://github.com/$repo/releases/latest/download/$asset"
    sums_url="https://github.com/$repo/releases/latest/download/SHA256SUMS.txt"
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    echo "[1/3] Downloading prebuilt $asset from GitHub Releases..."
    if ! curl -fsSL "$url" -o "$tmp/$asset"; then
        echo "No prebuilt release found at $url; falling back to local fast build." >&2
        rm -rf "$tmp"
        trap - EXIT
        return 1
    fi
    if curl -fsSL "$sums_url" -o "$tmp/SHA256SUMS.txt" 2>/dev/null; then
        expected=$(awk -v f="$asset" '$2 == f || $2 == "*"f { print $1; exit }' "$tmp/SHA256SUMS.txt")
        if test -n "$expected"; then
            if command -v shasum >/dev/null 2>&1; then
                actual=$(shasum -a 256 "$tmp/$asset" | awk '{print $1}')
            else
                actual=$(sha256sum "$tmp/$asset" | awk '{print $1}')
            fi
            if test "$actual" != "$expected"; then
                echo "SHA256 mismatch for $asset (expected $expected, got $actual)" >&2
                exit 1
            fi
        fi
    fi
    tar -xzf "$tmp/$asset" -C "$tmp"
    cp -f "$tmp/agent-browser" out/agent-browser
    chmod 755 out/agent-browser
    rm -rf "$tmp"
    trap - EXIT
    return 0
}

downloaded=0
if test "$build_mode" = "download"; then
    if try_download; then
        downloaded=1
    else
        build_mode="fast"
    fi
fi

if test "$downloaded" = 0; then
    need_setup=0
    if test "$recheck" = 1 || ! command -v blood >/dev/null 2>&1 || test ! -d .blood/pkgs; then
        need_setup=1
    fi
    if test "$need_setup" = 1; then
        echo "[1/5] Checking prerequisites..."
        ./install.sh doctor || true
        echo "[2/5] Installing pinned Blood 0.0.21 toolchain and fetching verified packages..."
        ./install.sh toolchain
    else
        echo "[1-2/5] Blood toolchain & packages already verified (use --recheck to re-verify)."
    fi

    mem_gb=0
    if test "$os" = "Linux" && test -r /proc/meminfo; then
        mem_gb=$(awk '/^MemTotal:/ { printf "%d", ($2 + 524288) / 1048576 }' /proc/meminfo 2>/dev/null || echo 0)
    elif test "$os" = "Darwin"; then
        mem_bytes=$(sysctl -n hw.memsize 2>/dev/null || echo 0)
        mem_gb=$(( (mem_bytes + 536870912) / 1073741824 ))
    fi
    if test "$mem_gb" -gt 0 && test "$mem_gb" -le 18; then
        safe_jobs=6
        safe_lto_jobs=4
        default_daemon_mb=4096
    elif test "$mem_gb" -gt 0 && test "$mem_gb" -le 26; then
        safe_jobs=8
        safe_lto_jobs=6
        default_daemon_mb=8192
    else
        safe_jobs=$cpus
        safe_lto_jobs=$cpus
        default_daemon_mb=16384
    fi
    if test "$safe_jobs" -gt "$cpus"; then safe_jobs=$cpus; fi
    if test "$safe_jobs" -lt 1; then safe_jobs=1; fi
    if test "$safe_lto_jobs" -gt "$cpus"; then safe_lto_jobs=$cpus; fi
    if test "$safe_lto_jobs" -lt 1; then safe_lto_jobs=1; fi

    export BLOOD_THREADS="${BLOOD_THREADS:-$cpus}"
    export BLOOD_JOBS="${BLOOD_JOBS:-$safe_jobs}"
    export THINLTO_JOBS="${THINLTO_JOBS:-$safe_lto_jobs}"
    export BLOOD_QUERY_CACHE_MB="${BLOOD_QUERY_CACHE_MB:-256}"
    echo "[3/5] Building binary (agent-browser / v-browser, mode=$build_mode, cpus=$cpus, jobs=$BLOOD_JOBS, lto_jobs=$THINLTO_JOBS)..."

    if test "$build_mode" = "dev" || test "$use_daemon" = 1; then
        export BLOOD_DAEMON_MAX_MB="${BLOOD_DAEMON_MAX_MB:-$default_daemon_mb}"
        if ! blood daemon status >/dev/null 2>&1; then
            blood daemon start >/dev/null 2>&1 || true
            sleep 1
        fi
    fi

    # Preserve existing warm .blood/store-main whenever present (cold mode discards it and re-typechecks
    # from zero). Only default to cold on a brand-new checkout on 8+ CPU / <= 18 GB hosts.
    use_cold=0
    if test "$build_mode" != "dev" && test "$use_daemon" = 0 && test "${BLOOD_COLD:-auto}" = "auto"; then
        if test ! -d .blood/store-main/k2-objects && test "$cpus" -ge 8 && test "$mem_gb" -gt 0 && test "$mem_gb" -le 18; then
            use_cold=1
        fi
    elif test "${BLOOD_COLD:-0}" = "1"; then
        use_cold=1
    fi

    if test "$build_mode" = "pgo"; then
        export BLOOD_CPU="${BLOOD_CPU:-native}"
        if test "$pgo_retrain" = 1; then export PGO_RETRAIN=1; fi
        ./bench/pgo/build.sh out/agent-browser
    elif test "$build_mode" = "thinlto"; then
        export BLOOD_CPU="${BLOOD_CPU:-native}"
        release_lto_cache="${THINLTO_CACHE_DIR:-$PWD/.blood/thinlto-cache/release}"
        release_obj_cache="${BLOOD_OBJ_CACHE:-$PWD/.blood/thinlto-objs}"
        mkdir -p "$release_lto_cache" "$release_obj_cache"
        if test "$use_cold" = 1; then
            cold_db=$(mktemp -d "${TMPDIR:-/tmp}/vbrowser-db.XXXXXX")
            trap 'rm -rf "$cold_db"' EXIT
            BLOOD_QUERY_V2_COLD=1 BLOOD_DB="$cold_db" BLOOD_LTO=thin BLOOD_DIRECT_LD=0 \
                BLOOD_CC="$PWD/tools/order/clang" BLOOD_OBJ_CACHE="$release_obj_cache" \
                THINLTO_CACHE_DIR="$release_lto_cache" \
                blood build pkg/app --release --opt 3 -o out/agent-browser
            rm -rf "$cold_db"
            trap - EXIT
        else
            BLOOD_LTO=thin BLOOD_DIRECT_LD=0 BLOOD_CC="$PWD/tools/order/clang" \
                BLOOD_OBJ_CACHE="$release_obj_cache" THINLTO_CACHE_DIR="$release_lto_cache" \
                blood --store-branch main build pkg/app --release --opt 3 -o out/agent-browser
        fi
    elif test "$build_mode" = "fast"; then
        export BLOOD_CPU="${BLOOD_CPU:-native}"
        fast_obj_cache="${BLOOD_OBJ_CACHE:-$PWD/.blood/fast-objs}"
        mkdir -p "$fast_obj_cache"
        BLOOD_LTO=off BLOOD_DIRECT_LD=1 BLOOD_OBJ_CACHE="$fast_obj_cache" \
            blood --store-branch main build pkg/app --release --opt 2 -o out/agent-browser
    elif test "$build_mode" = "dev"; then
        # Omit BLOOD_CPU=native in --dev so Blood uses its fast dev backend instead of LLVM.
        dev_obj_cache="${BLOOD_OBJ_CACHE:-$PWD/.blood/dev-objs}"
        mkdir -p "$dev_obj_cache"
        BLOOD_LTO=off BLOOD_DIRECT_LD=1 BLOOD_OBJ_CACHE="$dev_obj_cache" \
            blood --store-branch main build pkg/app --dev --opt 0 -o out/agent-browser
    else
        export BLOOD_CPU="${BLOOD_CPU:-native}"
        plain_obj_cache="${BLOOD_OBJ_CACHE:-$PWD/.blood/plain-objs}"
        mkdir -p "$plain_obj_cache"
        BLOOD_LTO=off BLOOD_DIRECT_LD=1 BLOOD_OBJ_CACHE="$plain_obj_cache" \
            blood --store-branch main build pkg/app --release --opt 3 -o out/agent-browser
    fi
fi

# bench/pgo/build.sh already ad-hoc signs out/agent-browser and seals its .build-stamp; avoid double signing.
if test "$os" = "Darwin" && test "$build_mode" != "pgo"; then
    echo "[4/5] Ad-hoc codesigning for Apple Silicon..."
    codesign --force --sign - --identifier dev.agent-browser out/agent-browser
    codesign --verify --strict --verbose=2 out/agent-browser
fi

if ! cmp -s out/agent-browser "$prefix/bin/agent-browser" 2>/dev/null; then
    cp -f out/agent-browser "$prefix/bin/agent-browser"
    chmod 755 "$prefix/bin/agent-browser"
fi
ln -sf agent-browser "$prefix/bin/v-browser"

echo "[5/5] Verifying installed binary..."
"$prefix/bin/v-browser" version
"$prefix/bin/v-browser" doctor

echo ""
echo "Installed binaries:"
echo "  $prefix/bin/v-browser -> agent-browser"
echo "  $prefix/bin/agent-browser"
echo "Quick MCP commands:"
echo "  Full mode (30 tools):    $prefix/bin/v-browser mcp"
echo "  Compact mode (11 tools): $prefix/bin/v-browser mcp --compact --no-spare"
echo "  HTTP MCP (127.0.0.1):    $prefix/bin/v-browser serve --mcp --port 9222"

if test "$register_mcp" = 1; then
    if command -v claude >/dev/null 2>&1; then
        claude mcp add v-browser -- "$prefix/bin/v-browser" mcp || true
    fi
    if command -v codex >/dev/null 2>&1; then
        codex mcp add v-browser -- "$prefix/bin/v-browser" mcp || true
    fi
fi
