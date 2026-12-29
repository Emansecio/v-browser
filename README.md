<p align="center">
  <img src="docs/assets/hero.svg" alt="v-browser — A 26.7 MB native browser engine built for AI agents" width="100%" />
</p>

<p align="center">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <a href="#quickstart"><img alt="Platforms: macOS Apple Silicon & Linux" src="https://img.shields.io/badge/platform-macOS%20Apple%20Silicon%20%7C%20Linux-black.svg"></a>
  <a href="#benchmarks"><img alt="Agentic Assertiveness 12/12" src="https://img.shields.io/badge/agentic%20suite-12%2F12%20(100%25)-brightgreen.svg"></a>
  <a href="#verification--audit"><img alt="End-to-End Verification 125/125" src="https://img.shields.io/badge/e2e%20verified-125%2F125-success.svg"></a>
</p>

<p align="center">
  <a href="#quickstart">Quickstart</a> ·
  <a href="#why-v-browser">Why v-browser</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#mcp-flags--usage">MCP &amp; Flags</a> ·
  <a href="#cli-reference">CLI</a> ·
  <a href="#verification--audit">Audit</a>
</p>

---

**`v-browser`** is a fast, self-contained native browser engine for AI agents, built in [Blood](https://blood-lang.org) on top of [`blood-browser`](https://github.com/context-dot-dev/blood-browser). It ships as a single **26.9 MB** executable with a native **MCP server**, first-class **macOS Apple Silicon** support, **encrypted profiles**, **MITM proxy & custom CA support**, **Playwright-compatible `storage_state`**, **5 ms single-shot JSON inspection**, and **zero media-blocking shortcuts**.

## Quickstart

### macOS (Apple Silicon)

```sh
git clone https://github.com/Emansecio/v-browser.git
cd v-browser

# Fast ThinLTO release build + register with Claude Code / Codex
./scripts/install-macos.sh --register-mcp

# Or maximum performance (ThinLTO + PGO)
./scripts/install-macos.sh --pgo --register-mcp
```

Installs the signed native binary to `~/.local/bin/agent-browser`.

### Linux (`x86_64` / `arm64`)

```sh
git clone https://github.com/Emansecio/v-browser.git
cd v-browser

./install.sh toolchain
export PATH="$HOME/.blood/bin:$PATH"

# ThinLTO build
BLOOD_CPU=native BLOOD_LTO=thin BLOOD_DIRECT_LD=0 BLOOD_CC="$PWD/tools/order/clang" BLOOD_QUERY_V2_COLD=1 \
  blood build pkg/app --release --opt 3 -o out/agent-browser

# Or ThinLTO + PGO build
./bench/pgo/build.sh out/agent-browser
```

### Connect to AI Agents (MCP)

**Claude Code**
```sh
# Recommended daily driver (encrypted Keychain profile + tracker filter)
claude mcp add v-browser -- ~/.local/bin/agent-browser mcp \
  --profile ~/.v-browser-profile --profile-encrypt --block-trackers

# Compact mode for small/local LLMs (11 tools, 2.6 KB schema, ~31 MB RAM)
claude mcp add v-browser -- ~/.local/bin/agent-browser mcp --compact --no-spare
```

**Codex**
```sh
codex mcp add v-browser -- ~/.local/bin/agent-browser mcp
```

**Cursor / VS Code (`mcp.json`)**
```json
{
  "mcpServers": {
    "v-browser": {
      "command": "/Users/YOU/.local/bin/agent-browser",
      "args": ["mcp", "--profile", "/Users/YOU/.v-browser-profile", "--profile-encrypt", "--block-trackers"]
    }
  }
}
```

---

## Why `v-browser`?

Headless Chromium/Playwright costs ~458 MB on disk and ~850 MB of RAM per page, while minimal headless engines often get AI agents trapped on SPAs, covered buttons, Shadow DOM, `beforeunload` prompts, or redirect loops.

`v-browser` targets both speed and agent reliability without cutting corners:

- **Genuine core-engine optimizations**: Single-pass CSS parsing with flat selector buckets and subject Bloom filters; ASCII fast-path JS VM with cached shapes and inline caches; symmetric-LUT rounded shadows, SIMD alpha blits, and zero-copy PNG encoding; warm `FontDb` and keep-alive reuse.
- **Built for low-token, zero-loop agent workflows**:
  - `snapshot` returns URL, title, scroll bounds, interactive `e1..eN` refs, iframes, open modals, alerts, and clean Markdown in a single call.
  - `snapshot({ delta: true })` sends only what changed (**−91.9% wire bytes**).
  - `act` runs up to 32 steps (`fill`, `click`, `select`, `press`, `wait`, `snapshot`) in **one RPC**.
  - Built-in anti-loop guards: cooperative auto-wait, `beforeunload` auto-dismissal, sliding-window redirect loop breaker, dead-click warnings, popup tab announcements, and honest Cloudflare/CAPTCHA interstitial detection.
- **Modern web & UI framework fidelity**: Native `>>>` piercing across open and closed Shadow DOM (`mode: "closed"`, `<template shadowrootmode="closed">`, nested roots while keeping `el.shadowRoot === null` for page JS), dynamic iframes, full W3C `pointerdown`→`mousedown`→`pointerup`→`mouseup`→`click` fallback for Radix UI / React Aria / MUI, and bubbling `change` events on `fill`.
- **Security, privacy & isolation (v2.1)**:
  - **Encrypted profiles at rest (`VBP2`)**: ChaCha20-Poly1305 AEAD with OS CSPRNG nonces, AAD file binding, and automatic macOS Keychain integration (or `VBROWSER_PROFILE_KEY`).
  - **Isolated JS execution**: `evaluate({ expression, isolated: true })` (or `--isolated-eval`) runs in the engine's isolated world, immune to page prototype pollution without leaking globals into `window`.
  - **OS worker sandbox**: Native macOS Seatbelt (`sandbox_init`) deny-default profile blocking `$HOME` reads, disk writes (except `/dev/null`), and `process-exec`/`process-fork`.
  - **Privacy & consistent identity**: O(1) FNV-1a `--block-trackers`, top-site `--partition-storage`, `--referer-policy`, HTTP ↔ JS aligned `--user-agent` / `--locale` (BCP-47 `navigator.languages`) / `--timezone`, and opt-in `--no-webdriver`.

---

## Benchmarks

All 6 browsers were tested on the same machine against identical local fixtures, the same 6 live public sites (with default CSS, JS, and media enabled), and the same 12-scenario MCP agentic suite. Raw data is checked in at [`bench/results/competitor_6browsers.json`](bench/results/competitor_6browsers.json).

<p align="center">
  <img src="docs/assets/bench-speed.svg" alt="6-browser speed benchmarks: live web and JS+CSSOM+DOM engine" width="100%" />
</p>

<p align="center">
  <img src="docs/assets/bench-agentic.svg" alt="Agentic assertiveness score (12/12) and binary footprint (26.7 MB)" width="100%" />
</p>

### 6-Browser Summary

| Browser | Engine / Stack | Binary Size | Agentic Suite | 6 Live Sites (Total) | JS + DOM (`check=42313`) | MCP Catalog | MCP Session RAM |
| --- | --- | ---: | :---: | ---: | ---: | ---: | ---: |
| **`v-browser`** | **Blood (ThinLTO + PGO)** | **26.7 MB** | **12 / 12** | **1,787.7 ms** | **40.1 ms** *(33.0 ms solo)* | **13.4 KB** *(2.6 KB `--compact`)* | **30.8 MB** (`--no-spare`) · 58.1 MB |
| **Blood Browser** `v0.1.1` | Blood (stock) | 26.3 MB | 1 / 12 | 1,893.4 ms | 81.7 ms | 19.6 KB | 40.7 MB |
| **Crowser** `v0.3.0` | Rust + Boa JS | 65.2 MB | 4 / 12 | 9,088.8 ms | 117.5 ms | 19.6 KB | 55.5 MB |
| **Obscura** `v0.3.0` | Rust + V8 | 151.2 MB | 7 / 12 | 6,421.2 ms | 75.0 ms | 13.3 KB *(3.2 KB `--slim`)* | 73.2 MB |
| **Lightpanda** `v1.0.11` | Zig + V8 | 74.5 MB | 5 / 12 | 1,786.0 ms* | 108.4 ms | 48.9 KB | 29.6 MB |
| **Chrome** `158` | Chromium / Blink + V8 | 458.3 MB | — | 5,976.8 ms | 836.6 ms | — | ~850 MB / page |

> **Transparent trade-offs:**
> - **Lightpanda (`*`):** In dump/markdown mode, Lightpanda skips images, fonts, and full visual layout, which speeds up media-heavy dumps (Wikipedia/MDN), but it failed `spa_hydration` and `tab_churn`, took 19.8 ms on screenshots, and scored 5/12 on agentic traps.
> - **MCP RAM (`default` vs `--no-spare`):** By default, `v-browser` parks 1 warm spare worker (~58 MB total) for fast tab churn (1.77 ms). Pass `--no-spare` to drop session RAM to ~31 MB.

<details>
<summary><strong>Detailed Breakdowns: Live Sites, Local Engine, MCP Latency &amp; 12 Agentic Traps</strong></summary>

#### Live Public Websites (Interleaved Median, 3 Rounds)

| Site | `v-browser` | Blood Stock | Crowser | Obscura | Lightpanda* | Chrome 158 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `example.com` | **86.3 ms** / 18.5 MB | 78.4 ms / 20.1 MB | 184.9 ms / 35.0 MB | 99.9 ms / 35.2 MB | 158.2 ms / 24.8 MB | 804.2 ms / 861.7 MB |
| `news.ycombinator.com` | **272.0 ms** / 19.6 MB | 270.8 ms / 23.2 MB | 948.0 ms / 48.4 MB | 483.2 ms / 43.1 MB | 341.1 ms / 24.5 MB | 963.2 ms / 868.8 MB |
| `www.rust-lang.org` | **125.7 ms** / 25.8 MB | 124.7 ms / 27.7 MB | 480.3 ms / 63.0 MB | 313.7 ms / 63.4 MB | 196.3 ms / 25.7 MB | 942.3 ms / 882.6 MB |
| `en.wikipedia.org/.../Web_browser` | **536.7 ms** / 106.9 MB | 570.6 ms / 108.7 MB | 2,452.6 ms / 158.1 MB | 2,738.6 ms / 169.5 MB | 320.6 ms* / 38.0 MB | 1,044.0 ms / 922.9 MB |
| `developer.mozilla.org/.../JavaScript` | **349.5 ms** / 50.7 MB | 372.7 ms / 51.6 MB | 1,905.0 ms / 100.4 MB | 1,379.0 ms / 103.5 MB | 228.7 ms* / 50.8 MB | 984.3 ms / 910.3 MB |
| `react.dev` | **417.5 ms** / 95.7 MB | 476.2 ms / 96.5 MB | 3,118.0 ms / 140.5 MB | 1,406.8 ms / 144.5 MB | 541.1 ms* / 61.1 MB | 1,238.8 ms / 931.8 MB |
| **Total (6 sites)** | **1,787.7 ms** | **1,893.4 ms** | **9,088.8 ms** | **6,421.2 ms** | **1,786.0 ms*** | **5,976.8 ms** |

#### MCP Session Latency

| Operation | `v-browser` | Blood Stock | Crowser | Obscura | Lightpanda |
| --- | ---: | ---: | ---: | ---: | ---: |
| `cold_goto` | **3.60 ms** | 8.05 ms | 37.71 ms | 26.70 ms | 5.78 ms |
| `warm_goto` | **1.15 ms** | 1.47 ms | 4.39 ms | 9.58 ms | 4.58 ms |
| `eval` | **0.09 ms** | 0.18 ms | 0.33 ms | 0.85 ms | 0.19 ms |
| `click` | **0.14 ms** | — | — | — | — |
| `screenshot` (1280×800 PNG) | **1.69 ms** | 3.99 ms | 18.43 ms | 9.87 ms | 19.79 ms |
| `tab_churn` (open + goto + close) | **1.77 ms** | 7.87 ms | 10.06 ms | 19.99 ms | FAIL |
| `snapshot({ delta: true })` | **−91.9% bytes** | — | — | — | — |

#### 12-Scenario Agentic Assertiveness Matrix

| # | Scenario | `v-browser` | Obscura | Lightpanda | Crowser | Blood Stock |
| :-: | --- | :---: | :---: | :---: | :---: | :---: |
| 1 | Async SPA auto-wait | ✅ | ❌ | ❌ | ❌ | ❌ |
| 2 | Skip disabled / 0×0 duplicates | ✅ | ❌ | ❌ | ❌ | ❌ |
| 3 | Climb `<svg>` child to parent button | ✅ | ✅ | ✅ | ✅ | ✅ |
| 4 | Escape `beforeunload` trap | ✅ | ✅ | ✅ | ✅ | ❌ |
| 5 | Release hanging tracker/subresource | ✅ | ✅ | ✅ | ✅ | ❌ |
| 6 | Break JS / `<meta>` redirect loops | ✅ | ❌ | ❌ | ✅ | ❌ |
| 7 | Announce `target="_blank"` / popups | ✅ | ❌ | ✅ | ❌ | ❌ |
| 8 | Detect repeated dead clicks | ✅ | ❌ | ❌ | ❌ | ❌ |
| 9 | Scroll bounds & bottom alerts | ✅ | ✅ | ❌ | ❌ | ❌ |
| 10 | Single-call `snapshot` orientation | ✅ | ✅ | ✅ | ❌ | ❌ |
| 11 | Console + HTTP 500 diagnostics | ✅ | ✅ | ❌ | ❌ | ❌ |
| 12 | Atomic multi-step `act` batch | ✅ | ✅ | ❌ | ❌ | ❌ |
| | **Score** | **12 / 12** | **7 / 12** | **5 / 12** | **4 / 12** | **1 / 12** |

</details>

---

## MCP Flags & Usage

### Server Flags (`agent-browser mcp ...`)

| Flag | Description |
| --- | --- |
| `--compact` | Shrinks MCP tool catalog from 30 tools (14.0 KB) to 11 core tools (2.7 KB) |
| `--profile DIR` | Persists cookies and `localStorage` across sessions |
| `--profile-encrypt` | Encrypts profile at rest (`VBP2` ChaCha20-Poly1305 + macOS Keychain or `VBROWSER_PROFILE_KEY`) |
| `--proxy-server URL` | Routes traffic through HTTP/HTTPS/SOCKS5 proxy (works alongside `--strict-security` for loopback proxies) |
| `--proxy-bypass LIST` | Proxy bypass rules (pass `<-loopback>` to proxy `localhost`/`127.0.0.1` traffic) |
| `--ca-cert PATH` | Trusts a custom PEM CA certificate (also respects `SSL_CERT_FILE` and `NODE_EXTRA_CA_CERTS`) |
| `--ignore-certificate-errors` | Opt-in TLS certificate bypass for local testing / MITM proxies |
| `--block-origin PATTERN` | Blocks matching hosts/origins (repeatable or `;`-separated, e.g. `169.254.169.254;localhost`) |
| `--init-script PATH` | Injects a JS preload script in main world before page scripts on every document/frame (repeatable) |
| `--timeout-navigation MS` / `--timeout-action MS` | Sets default per-session navigation and action timeouts (`1..300000` ms) |
| `--block-trackers` | O(1) FNV-1a host filter for 42 common analytics/ad trackers (0 ns when off) |
| `--partition-storage` | Partitions cross-site cookies and cross-origin iframe `localStorage` by top-level site |
| `--referer-policy POL` | Caps outgoing `Referer` header (`no-referrer`, `strict-origin`, etc.) |
| `--timezone` / `--locale` / `--user-agent` | Aligns HTTP headers and JS APIs (`Intl`, BCP-47 `navigator.languages`, `navigator.userAgent`) |
| `--isolated-eval` | Runs `evaluate` in an isolated JS world by default (also available per call via `isolated: true`) |
| `--no-webdriver` | Sets `navigator.webdriver = false` in MCP mode (`serve --webdriver` stays W3C `true`) |
| `--sandbox` / `--no-sandbox` | Enables macOS Seatbelt deny-default worker sandbox (auto-enabled under `--strict-security`) |
| `--no-spare` | Disables the warm spare worker (~31 MB RAM for parallel/low-memory workloads) |
| `--fast` | *Explicit opt-in*: skips images, fonts, and media for text-only scraping |
| `--strict-security` | Blocks `localhost`, private networks (post-DNS), and `file://`; enables `--sandbox` on macOS |

### Example MCP Tool Calls

```json
// 1-call orientation, then -91.9% delta diff on subsequent turns
{ "name": "snapshot", "arguments": {} }
{ "name": "snapshot", "arguments": { "delta": true } }

// Atomic multi-step workflow in a single RPC
{
  "name": "act",
  "arguments": {
    "steps": [
      { "action": "fill", "selector": "#email", "value": "you@example.com" },
      { "action": "select", "selector": "#role", "label": "SRE" },
      { "action": "click", "selector": "button[type=submit]" },
      { "action": "wait", "selector": ".dashboard" }
    ],
    "snapshot": true
  }
}

// Pierce open or closed Shadow DOM (>>>) and dynamic iframes
{ "name": "click", "arguments": { "selector": "#outer >>> #inner >>> button.go" } }
{ "name": "fill", "arguments": { "frame": 1, "selector": "#code", "value": "123456" } }

// Hydrate HttpOnly cookies + localStorage BEFORE goto (Playwright storageState format)
{ "name": "cookies", "arguments": { "action": "set", "cookies": [{ "name": "sid", "value": "tok", "url": "https://app.example", "httpOnly": true }] } }
{ "name": "storage_state", "arguments": { "action": "set", "path": "./auth-state.json" } }
{ "name": "storage_state", "arguments": { "action": "get" } }

// Run JS in an isolated world (immune to page prototype pollution)
{ "name": "evaluate", "arguments": { "isolated": true, "expression": "document.title" } }
```

---

## CLI Reference

| Task | Command |
| --- | --- |
| Single-shot JSON telemetry (~5 ms) | `agent-browser inspect https://example.com --no-private --init-script hook.js --script 'document.title'` |
| Fetch page as Markdown | `agent-browser markdown https://example.com` |
| Render HTML after JS | `agent-browser html https://example.com` |
| Capture PNG screenshot | `agent-browser screenshot https://example.com -o page.png` |
| Export PDF | `agent-browser pdf https://example.com -o page.pdf` |
| Evaluate JS expression | `agent-browser eval https://example.com --script 'document.title'` |
| Extract structured JSON | `agent-browser extract https://example.com --spec '{"title":"h1","links":"a"}'` |
| HTTP MCP server | `agent-browser serve --mcp --port 9222` |
| CDP (Playwright / Puppeteer) | `agent-browser serve --cdp --port 9222` |
| WebDriver / BiDi (Selenium) | `agent-browser serve --webdriver --port 4444` |

---

## Verification & Audit

No media-blocking defaults or settle shortcuts were added to inflate numbers. Every claim above is directly auditable:

```sh
# 1. Verify ZERO lines changed in page loading / settle logic (vs upstream base 5be02c6)
git diff --stat 5be02c6..HEAD -- \
  pkg/engine/web/page.blood \
  pkg/engine/web/page_settle.blood \
  pkg/engine/web/page_tasks.blood

# 2. Full end-to-end verification gate (125 / 125 PASS)
node tests/smoke/smoke.mjs ./out/agent-browser --js                                      # 50/50
python3 tests/agent/hunt_capabilities_bench.py ./out/agent-browser                       # 8/8  (MITM CA, preload, storage_state, inspect)
python3 tests/agent/features_bench.py ./out/agent-browser                                # 11/11
python3 tests/agent/real_web_stress_bench.py ./out/agent-browser                         # 29/29 (13 archetypes + 16 live sites)
python3 tests/agent/reliability_bench.py ~/.local/bin/blood-browser ./out/agent-browser  # 13/13
python3 tests/agent/agentic_resilience_bench.py ./out/agent-browser                      # 14/14

# 3. Package unit tests
blood test pkg/net pkg/netio pkg/css pkg/fonts pkg/paint pkg/engine/js pkg/app

# 4. Reproduce the 6-browser benchmark
python3 tests/agent/competitor_benchmark.py --out bench/results/competitor_6browsers.json
```

See [`AGENT_BROWSER.md`](AGENT_BROWSER.md) for the detailed per-package engineering changelog, and [`docs/`](docs/) for upstream CDP, WebDriver, HTTP API, and CLI reference docs.

## Credits & License

`v-browser` is built on top of the open-source [`blood-browser`](https://github.com/context-dot-dev/blood-browser) engine by [Context.dev](https://context.dev), written in [Blood](https://blood-lang.org).

Licensed under the [MIT License](LICENSE).
