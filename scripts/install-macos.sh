#!/bin/sh
# Build (or download), ad-hoc sign, verify, and install agent-browser natively on macOS / Linux.
# Usage:
#   ./scripts/install-macos.sh [--prefix ~/.local] [--download | --fast-build | --dev | --pgo | --plain] [--register-mcp]
set -eu

prefix="${PREFIX:-$HOME/.local}"
repo="${VBROWSER_REPO:-Emansecio/v-browser}"
register_mcp=0
build_mode="thinlto"
while test $# -gt 0; do
    case "$1" in
        --prefix) shift; prefix="$1" ;;
        --download) build_mode="download" ;;
        --fast-build|--fast) build_mode="fast" ;;
        --dev) build_mode="dev" ;;
        --pgo) build_mode="pgo" ;;
        --plain) build_mode="plain" ;;
        --register-mcp) register_mcp=1 ;;
        -h|--help)
            cat <<'EOF'
Usage: ./scripts/install-macos.sh [OPTIONS]
  --download      Download latest prebuilt release binary (~3s, falls back to local build if none published)
  --fast-build    Fast local release build (--release --opt 2, no ThinLTO double-link; ~45-90s on Apple Silicon)
  --dev           Fastest local dev build (--dev --opt 0 via blood daemon; ~10-22s incremental)
  --pgo           Maximum speed ThinLTO + PGO build (reuses persistent caches & .profdata)
  --plain         Standard --release --opt 3 build without ThinLTO
  --prefix DIR    Install destination prefix (default: ~/.local)
  --register-mcp  Register v-browser in Claude Code / Codex MCP config
Default mode: incremental ThinLTO with persistent .blood cache + ThinLTO cache.
EOF
            exit 0 ;;
        *) echo "Unknown flag: $1" >&2; exit 2 ;;
    esac
    shift
done

os=$(uname -s)
arch=$(uname -m)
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
    if test "$os" != "Darwin" || test "$arch" != "arm64"; then
        echo "Note: detected $os $arch; building natively for this host." >&2
    fi
    echo "[1/5] Checking prerequisites..."
    ./install.sh doctor || true

    echo "[2/5] Installing pinned Blood 0.0.21 toolchain and fetching verified packages..."
    ./install.sh toolchain

    echo "[3/5] Building binary (agent-browser, mode=$build_mode, persistent incremental cache)..."
    export BLOOD_CPU="${BLOOD_CPU:-native}"
    export THINLTO_CACHE_DIR="${THINLTO_CACHE_DIR:-$PWD/.blood/thinlto-cache}"
    mkdir -p "$THINLTO_CACHE_DIR"
    if test "$build_mode" = "pgo"; then
        ./bench/pgo/build.sh out/agent-browser
    elif test "$build_mode" = "thinlto"; then
        BLOOD_LTO=thin BLOOD_DIRECT_LD=0 BLOOD_CC="$PWD/tools/order/clang" \
            blood build pkg/app --release --opt 3 -o out/agent-browser
    elif test "$build_mode" = "fast"; then
        blood build pkg/app --release --opt 2 -o out/agent-browser
    elif test "$build_mode" = "dev"; then
        if ! blood daemon status >/dev/null 2>&1; then
            blood daemon start >/dev/null 2>&1 || true
            sleep 1
        fi
        blood build pkg/app --dev --opt 0 -o out/agent-browser
    else
        blood build pkg/app --release --opt 3 -o out/agent-browser
    fi
fi

if test "$os" = "Darwin"; then
    echo "[4/5] Ad-hoc codesigning for Apple Silicon..."
    codesign --force --sign - --identifier dev.agent-browser out/agent-browser
    codesign --verify --strict --verbose=2 out/agent-browser
fi

cp -f out/agent-browser "$prefix/bin/agent-browser"
chmod 755 "$prefix/bin/agent-browser"

echo "[5/5] Verifying installed binary..."
"$prefix/bin/agent-browser" version
"$prefix/bin/agent-browser" doctor

echo ""
echo "Installed agent-browser to: $prefix/bin/agent-browser"
echo "Quick MCP commands:"
echo "  Full mode (30 tools):    $prefix/bin/agent-browser mcp"
echo "  Compact mode (11 tools): $prefix/bin/agent-browser mcp --compact --no-spare"
echo "  HTTP MCP (127.0.0.1):    $prefix/bin/agent-browser serve --mcp --port 9222"

if test "$register_mcp" = 1; then
    if command -v claude >/dev/null 2>&1; then
        claude mcp add v-browser -- "$prefix/bin/agent-browser" mcp || true
    fi
    if command -v codex >/dev/null 2>&1; then
        codex mcp add v-browser -- "$prefix/bin/agent-browser" mcp || true
    fi
fi
