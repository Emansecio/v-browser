<p align="center">
  <img src="docs/images/logo.png" width="88" height="88" alt="v-browser Logo" />
</p>

<h1 align="center">v-browser</h1>

<p align="center">
  Minimalist, ultra-fast 27 MB native browser built for AI agents, with MCP, delta snapshots, and full Shadow DOM support.
</p>

<p align="center">
  <strong>English</strong> &nbsp;·&nbsp; <a href="README.pt-BR.md">Ler em Português (BR)</a>
</p>

---

## Download v-browser

[macOS 15+ (Apple Silicon)](https://github.com/Emansecio/v-browser/releases/latest/download/v-browser-darwin-arm64.tar.gz) · [Linux x86-64 (v3, glibc 2.28+)](https://github.com/Emansecio/v-browser/releases/latest/download/v-browser-linux-x86_64.tar.gz) · [SHA-256](https://github.com/Emansecio/v-browser/releases/latest/download/SHA256SUMS.txt) · [Source (ZIP)](https://github.com/Emansecio/v-browser/archive/refs/heads/main.zip)

Extract the archive and run `./v-browser inspect https://example.com/`.

## Why v-browser

Most AI agents are forced into a bad trade-off: **Chrome / Playwright** consumes **458 MB on disk and ~897 MB of RAM per page**, while minimal headless browsers break as soon as a real site uses SPAs, Shadow DOM, modals, popups, or redirect loops.

**v-browser** solves both. It is a single **27 MB** native executable written in **[Blood](https://github.com/anomalyco/blood)** on top of [`blood-browser`](https://github.com/context-dot-dev/blood-browser) that renders real websites **3.3–5.1× faster** than Chrome, Obscura, and Crowser while scoring **12/12** on real-world agent traps, with zero media-blocking shortcuts.

<p align="center">
  <img src="docs/images/command-pill.png" width="210" alt="v-browser MCP command pill" />
</p>

## How It Works

<p align="center">
  <img src="docs/images/architecture-flow.png" width="760" alt="v-browser 5-stage native agent browsing architecture" />
</p>

- **AI Agent:** Connects natively over **MCP** (stdio or Streamable HTTP), **CLI**, **CDP** (Playwright / Puppeteer), or **WebDriver / BiDi**.
- **Snapshot & Act:** `snapshot` returns URL, title, scroll bounds, modals, errors, iframes, `e1..eN` refs, and page Markdown in 1 call; `delta: true` cuts follow-up payloads by **91.9%**, and `act` batches up to 32 steps per turn.
- **Native Engine:** Single 27 MB ThinLTO + PGO + symbol-ordered native binary with persistent warm workers and automatic RSS reclamation.
- **Real Web DOM:** Handles CSR SPA hydration, open & closed Shadow DOM (`>>>`), dynamic iframes, `beforeunload` prompts, decoy buttons, and redirect loops automatically.
- **Clean Output:** Emits clean Markdown, structured JSON telemetry (`inspect` in **5.3 ms**), PNG screenshots, or PDFs with zero orphan processes.

## Performance & Footprint

<p align="center">
  <img src="docs/images/performance-metrics.png" width="680" alt="v-browser measured live web speed, memory footprint, and agent reliability" />
</p>

- **3.3–5.1× faster live browsing:** **298 ms** average across 6 live public sites with CSS, JS, images, and fonts enabled (vs 996 ms Chrome, 1,070 ms Obscura, 1,515 ms Crowser).
- **17× smaller disk & ~23× lighter RAM:** **26.9 MB** binary and **35 MB** median RAM with `--no-spare` (vs 458 MB disk / 897 MB RAM on Chrome), enabling dozens of parallel agents on one machine.
- **12/12 real-world agent traps:** Automatic loop warnings, popup tab announcements, scroll boundary detection, and atomic batch actions without media-blocking tricks.
- **Sub-millisecond MCP & 5.3 ms CLI inspect:** **0.17 ms** MCP `evaluate`, **0.71 ms** `click`, **2.7 KB** `--compact` tool schema, and **5.3 ms** single-shot JSON `inspect`.

| Browser | Disk | Live Web | RAM | JS + DOM | Traps |
|---|---:|---:|---:|---:|---:|
| **v-browser** | **26.9 MB** | **298 ms** | **38.2 MB** | **40.1 ms** | **12 / 12** |
| blood-browser | 26.3 MB | 316 ms | 39.6 MB | 81.7 ms | 1 / 12 |
| Lightpanda | 74.5 MB | 298 ms | 31.9 MB | 108.4 ms | 5 / 12 |
| Obscura | 151.2 MB | 1,070 ms | 83.5 MB | 75.0 ms | 7 / 12 |
| Crowser | 65.2 MB | 1,515 ms | 81.7 MB | 117.5 ms | 4 / 12 |
| Chrome | 458.3 MB | 996 ms | 896.5 MB | 836.6 ms | — |

> Raw benchmark results live in [`bench/results/competitor_6browsers.json`](bench/results/competitor_6browsers.json), with per-site breakdowns in [`AGENT_BROWSER.md`](AGENT_BROWSER.md).

## Capabilities

Designed for both everyday coding agents and hardened security / scraping pipelines, with zero external browser runtimes to install.

<p align="center">
  <img src="docs/images/card-mcp.png" width="46%" alt="v-browser Agent Loop and MCP capabilities" />
  &nbsp;
  <img src="docs/images/card-security.png" width="46%" alt="v-browser Proxy, Auth and Isolation capabilities" />
</p>

```bash
# 5.3 ms one-shot JSON telemetry (dialogs, console, network, eval, SSRF guard)
v-browser inspect https://example.com --no-private --init-script hook.js --script 'document.title'

# MCP behind a local MITM proxy with custom CA & preload instrumentation
v-browser mcp --proxy-server http://127.0.0.1:8799 --ca-cert ./mitm-ca.pem --init-script ./hook.js

# One-shot Markdown, PNG screenshot, or PDF
v-browser markdown https://example.com
v-browser screenshot https://example.com -o page.png
v-browser pdf https://example.com -o page.pdf

# Protocol servers: Streamable HTTP MCP, CDP (Playwright/Puppeteer), WebDriver/BiDi
v-browser serve --mcp --port 9222
v-browser serve --cdp --port 9222
v-browser serve --webdriver --port 4444
```

<details>
<summary><strong>Connect to Claude Code, Codex, Cursor, or VS Code</strong></summary>

```bash
# Claude Code — daily driver (encrypted Keychain profile + 72-host tracker filter)
claude mcp add v-browser -- ~/.local/bin/v-browser mcp \
  --profile ~/.v-browser-profile --profile-encrypt --block-trackers

# Claude Code — ultra-light mode for small/local LLMs (11 tools, 2.7 KB, ~35 MB RAM)
claude mcp add v-browser -- ~/.local/bin/v-browser mcp --compact --no-spare

# Codex
codex mcp add v-browser -- ~/.local/bin/v-browser mcp

# Optional: install the built-in agent skill
cp -r skills/v-browser ~/.claude/skills/v-browser   # or ~/.codex/skills/v-browser
```

Cursor / VS Code (`mcp.json`):

```json
{
  "mcpServers": {
    "v-browser": {
      "command": "/Users/YOU/.local/bin/v-browser",
      "args": ["mcp", "--profile", "/Users/YOU/.v-browser-profile", "--profile-encrypt", "--block-trackers"]
    }
  }
}
```

</details>

<details>
<summary><strong>Example MCP Tool Calls (<code>snapshot</code>, <code>act</code>, Shadow DOM, <code>storage_state</code>, isolated <code>evaluate</code>)</strong></summary>

```json
// 1-call orientation, then -91.9% delta diff on follow-up turns
{ "name": "snapshot", "arguments": {} }
{ "name": "snapshot", "arguments": { "delta": true } }

// Run multiple steps in 1 RPC
{
  "name": "act",
  "arguments": {
    "steps": [
      { "action": "fill", "selector": "#email", "value": "you@example.com" },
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
{ "name": "storage_state", "arguments": { "action": "set", "path": "./auth-state.json" } }
{ "name": "storage_state", "arguments": { "action": "get" } }

// Run JS in an isolated world (untouched by page overrides)
{ "name": "evaluate", "arguments": { "isolated": true, "expression": "document.title" } }
```

</details>

> Agent operating manual: [`AGENTS.md`](AGENTS.md) · [`skills/v-browser/SKILL.md`](skills/v-browser/SKILL.md) · [`docs/MCP.md`](docs/MCP.md)

## Code Structure

- `pkg/app/`: CLI entrypoint, MCP stdio & Streamable HTTP server, CDP/WebDriver bridges, `snapshot`/`act`/`inspect` tools, and persistent worker pool.
- `pkg/engine/`: Native HTML/CSS/layout/JS engine, Shadow DOM, iframes, and rendering pipeline written in Blood.
- `pkg/net/` & `pkg/netio/`: Async HTTP/TLS networking, dual-stack DNS, custom CA & MITM proxy support, SSRF guard, and tracker blocking.
- `bench/pgo/` & `tools/order/`: Single-frontend IR-replay PGO + ThinLTO + symbol-ordering build pipeline (12×–310× faster Pass 1, zero-Blood same-tree retrain, ~1s no-op stamp).
- `skills/v-browser/`: Ready-to-install agent skill teaching LLMs delta snapshots, batch actions, and Shadow DOM targeting.
- `tests/`: End-to-end smoke, MCP protocol, warm service, live web stress, and agentic resilience suites.

## Build & Install (macOS & Linux)

Requires Apple Silicon macOS 15+ or Linux (`x86_64` / `arm64`) with Clang 16+ (plus `lld` on Linux). The installer sets up the pinned Blood toolchain automatically on first run.

```bash
git clone https://github.com/Emansecio/v-browser.git
cd v-browser

# Prebuilt release binary (~3s; auto-falls back to fast local build)
./scripts/install-macos.sh --download --register-mcp

# Maximum speed ThinLTO + PGO (~1s no-op, 1-pass cached reuse, or fast 2-pass)
./scripts/install-macos.sh --pgo --register-mcp

# Force fresh PGO retraining (zero-Blood IR-replay when tree IR is captured)
./scripts/install-macos.sh --pgo-retrain --register-mcp

# Fast local release (--opt 2, no LTO) or incremental dev loop (--opt 1)
./scripts/install-macos.sh --fast-build
./scripts/install-macos.sh --dev
```

## Audit & Verification

No hidden media blocking, no settle shortcuts, and zero lines altered in upstream page-loading logic (`pkg/engine/web/page*.blood`). Every claim can be verified locally:

```bash
# 1. Confirm zero lines changed in page loading / settle logic (vs upstream 5be02c6)
git diff --stat 5be02c6..HEAD -- \
  pkg/engine/web/page.blood \
  pkg/engine/web/page_settle.blood \
  pkg/engine/web/page_tasks.blood

# 2. Run the full 135 / 135 end-to-end verification gate
node tests/smoke/smoke.mjs ./out/agent-browser --js                  # 50/50
python3 tests/agent/hunt_capabilities_bench.py ./out/agent-browser   #  8/8
python3 tests/agent/features_bench.py ./out/agent-browser            # 11/11
python3 tests/agent/real_web_stress_bench.py ./out/agent-browser     # 39/39
python3 tests/agent/agentic_resilience_bench.py ./out/agent-browser  # 14/14
python3 tests/agent/reliability_bench.py ~/.local/bin/blood-browser ./out/agent-browser  # 13/13
```

Detailed engineering notes live in [`AGENT_BROWSER.md`](AGENT_BROWSER.md), design tokens in [`DESIGN.md`](DESIGN.md), and protocol references in [`docs/`](docs/).

## License

MIT, see [LICENSE](LICENSE). Built on top of [`blood-browser`](https://github.com/context-dot-dev/blood-browser) by [Context.dev](https://context.dev).
