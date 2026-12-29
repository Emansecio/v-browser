#!/bin/sh
# Build, ad-hoc sign, verify, and install agent-browser natively on macOS (Apple Silicon).
# Usage:
#   ./scripts/install-macos.sh [--prefix ~/.local] [--pgo] [--plain] [--register-mcp]
set -eu

prefix="${PREFIX:-$HOME/.local}"
register_mcp=0
build_mode="thinlto"
while test $# -gt 0; do
    case "$1" in
        --prefix) shift; prefix="$1" ;;
        --pgo) build_mode="pgo" ;;
        --plain) build_mode="plain" ;;
        --register-mcp) register_mcp=1 ;;
        -h|--help)
            echo "Usage: $0 [--prefix DIR] [--pgo] [--plain] [--register-mcp]"
            exit 0 ;;
        *) echo "Unknown flag: $1" >&2; exit 2 ;;
    esac
    shift
done

os=$(uname -s)
arch=$(uname -m)
if test "$os" != "Darwin" || test "$arch" != "arm64"; then
    echo "Warning: This script targets macOS Apple Silicon (Darwin arm64); detected $os $arch." >&2
fi

cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"

echo "[1/5] Checking prerequisites..."
./install.sh doctor || true

echo "[2/5] Installing pinned Blood 0.0.21 toolchain and fetching verified packages..."
./install.sh toolchain

echo "[3/5] Building optimized release binary (agent-browser, mode=$build_mode)..."
mkdir -p out "$prefix/bin"
export BLOOD_CPU="${BLOOD_CPU:-native}"
if test "$build_mode" = "pgo"; then
    ./bench/pgo/build.sh out/agent-browser
elif test "$build_mode" = "thinlto"; then
    BLOOD_LTO=thin BLOOD_DIRECT_LD=0 BLOOD_CC="$PWD/tools/order/clang" BLOOD_QUERY_V2_COLD=1 \
        blood build pkg/app --release --opt 3 -o out/agent-browser
else
    blood build pkg/app --release --opt 3 -o out/agent-browser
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
echo "  Full mode (29 tools):    $prefix/bin/agent-browser mcp"
echo "  Compact mode (11 tools): $prefix/bin/agent-browser mcp --compact"
echo "  HTTP MCP (127.0.0.1):    $prefix/bin/agent-browser serve --mcp --port 9222"

if test "$register_mcp" = 1; then
    if command -v claude >/dev/null 2>&1; then
        claude mcp add agent-browser -- "$prefix/bin/agent-browser" mcp || true
    fi
    if command -v codex >/dev/null 2>&1; then
        codex mcp add agent-browser -- "$prefix/bin/agent-browser" mcp || true
    fi
fi
