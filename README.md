<p align="center">
  <img src="docs/assets/hero.svg" alt="v-browser — A fast 26.9 MB native browser built for AI agents" width="100%" />
</p>

<p align="center">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <a href="#quickstart"><img alt="Platforms: macOS Apple Silicon & Linux" src="https://img.shields.io/badge/platform-macOS%20Apple%20Silicon%20%7C%20Linux-black.svg"></a>
  <a href="#benchmarks"><img alt="Agentic Suite 12/12" src="https://img.shields.io/badge/agent%20traps-12%2F12%20(100%25)-brightgreen.svg"></a>
  <a href="#honest-by-design"><img alt="End-to-End Tests 125/125" src="https://img.shields.io/badge/e2e%20verified-125%2F125-success.svg"></a>
</p>

<p align="center">
  <a href="#why-v-browser">Why v-browser</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#quickstart">Quickstart</a> ·
  <a href="#capabilities">Capabilities</a> ·
  <a href="#honest-by-design">Audit</a>
</p>

---

Most AI agents are forced into a bad trade-off: **Chrome / Playwright** eats **~458 MB on disk and ~850 MB of RAM per page**, while lightweight headless browsers break as soon as a real site uses SPAs, Shadow DOM, modals, popups, or redirect loops.

**`v-browser` solves both.** It is a single **26.9 MB** native executable (built in [Blood](https://blood-lang.org) on [`blood-browser`](https://github.com/context-dot-dev/blood-browser)) that renders real web pages at **3.3–5.1× the speed** of Chrome/Obscura/Crowser while scoring **12/12** on real-world agent traps — with zero media-blocking shortcuts.

---

## Why `v-browser`?

<p align="center">
  <img src="docs/assets/why-vbrowser.svg" alt="Why v-browser beats Chrome, Playwright, and minimal headless engines" width="100%" />
</p>

- **Zero agent loops:** Handles async SPAs, open & closed Shadow DOM, dynamic iframes, covered buttons, `beforeunload` prompts, and redirect loops automatically.
- **Massively lighter:** **17× smaller** than Chrome on disk and **~23× lighter** in RAM (`31–36 MB` with `--no-spare`), so you can run dozens of parallel agents on one machine.
- **Cuts LLM bills & latency:** `snapshot` replaces multiple calls in one shot, `delta=true` cuts payloads by **91.9%**, `act` batches up to 32 actions in 1 turn, and `--compact` trims the MCP schema to **2.7 KB**.
- **Built for real pipelines:** Drop-in support for MITM proxies + custom CA certificates, `--init-script` preloads, Playwright `storage_state`, encrypted Keychain profiles, macOS Seatbelt sandboxing, and a **5 ms** one-shot JSON `inspect` command.

---

## Benchmarks

Every browser below ran on the **same machine**, on the **same 6 live public websites** (with CSS, JS, images, and fonts enabled), and against the **same 12 real-world agent traps**.

<p align="center">
  <img src="docs/assets/comparison-matrix.svg" alt="Head-to-head comparison of v-browser against 5 other browsers" width="100%" />
</p>

<p align="center">
  <img src="docs/assets/bench-speed.svg" alt="Live web and JS/DOM engine speed across 6 browsers" width="100%" />
</p>

<p align="center">
  <img src="docs/assets/bench-agentic.svg" alt="Agentic trap score (12/12) and binary size (26.9 MB)" width="100%" />
</p>

> Full raw benchmark data is checked in at [`bench/results/competitor_6browsers.json`](bench/results/competitor_6browsers.json), and detailed per-site / per-stage breakdowns live in [`AGENT_BROWSER.md`](AGENT_BROWSER.md).

---

## Quickstart

### macOS (Apple Silicon)

```sh
git clone https://github.com/Emansecio/v-browser.git
cd v-browser

# Fastest: download prebuilt binary (~3s; falls back to fast local build if no release yet)
./scripts/install-macos.sh --download --register-mcp

# Fast local release build (~45–90s on Apple Silicon, persistent incremental cache)
./scripts/install-macos.sh --fast-build --register-mcp

# Maximum speed ThinLTO (default) or ThinLTO + PGO (reuses persistent caches & .profdata)
./scripts/install-macos.sh --register-mcp
./scripts/install-macos.sh --pgo --register-mcp

# Developing locally? (~10–22s incremental builds via blood daemon)
./scripts/install-macos.sh --dev
```

### Linux (`x86_64` / `arm64`)

```sh
git clone https://github.com/Emansecio/v-browser.git
cd v-browser

# Prebuilt download or fast local build
./scripts/install-macos.sh --download      # Linux x86_64 prebuilt (or auto-fallback)
./scripts/install-macos.sh --fast-build    # Fast local --release --opt 2
./bench/pgo/build.sh out/agent-browser     # Full ThinLTO + PGO (persistent cache)
```

### Connect to Your AI Agent (MCP)

```sh
# Claude Code — daily driver (encrypted Keychain profile + tracker filter)
claude mcp add v-browser -- ~/.local/bin/agent-browser mcp \
  --profile ~/.v-browser-profile --profile-encrypt --block-trackers

# Claude Code — ultra-light mode for small/local LLMs (11 tools, 2.7 KB, ~31 MB RAM)
claude mcp add v-browser -- ~/.local/bin/agent-browser mcp --compact --no-spare

# Codex
codex mcp add v-browser -- ~/.local/bin/agent-browser mcp

# Optional: install the built-in agent skill so your LLM uses delta snapshots, act batches & Shadow DOM right away
cp -r skills/v-browser ~/.claude/skills/v-browser   # or ~/.codex/skills/v-browser
```

> Agent playbook & reference: [`AGENTS.md`](AGENTS.md) · [`skills/v-browser/SKILL.md`](skills/v-browser/SKILL.md) · [`docs/MCP.md`](docs/MCP.md)

<details>
<summary><strong>Cursor / VS Code (<code>mcp.json</code>)</strong></summary>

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

</details>

---

## Capabilities

<p align="center">
  <img src="docs/assets/mcp-capabilities.svg" alt="v-browser MCP flags, proxy/session tools, and privacy controls" width="100%" />
</p>

### Common Workflows

```sh
# Fast 5 ms single-shot JSON inspection (dialogs, console, network, eval, SSRF guard)
agent-browser inspect https://example.com --no-private --init-script hook.js --script 'document.title'

# MCP behind a local MITM proxy with custom CA & preload instrumentation
agent-browser mcp --proxy-server http://127.0.0.1:8799 --ca-cert ./mitm-ca.pem --init-script ./hook.js

# One-shot Markdown, HTML, PNG screenshot, or PDF
agent-browser markdown https://example.com
agent-browser screenshot https://example.com -o page.png
agent-browser pdf https://example.com -o page.pdf

# Also speaks HTTP MCP, CDP (Playwright/Puppeteer), and WebDriver/BiDi
agent-browser serve --mcp --port 9222
agent-browser serve --cdp --port 9222
agent-browser serve --webdriver --port 4444
```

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
{ "name": "cookies", "arguments": { "action": "set", "cookies": [{ "name": "sid", "value": "tok", "url": "https://app.example", "httpOnly": true }] } }
{ "name": "storage_state", "arguments": { "action": "set", "path": "./auth-state.json" } }
{ "name": "storage_state", "arguments": { "action": "get" } }

// Run JS in an isolated world (untouched by page overrides)
{ "name": "evaluate", "arguments": { "isolated": true, "expression": "document.title" } }
```

</details>

---

## Honest by Design

No media blocking by default, no hidden settle cuts, no benchmark tricks. Every number in this repository can be audited locally:

```sh
# 1. Confirm zero lines changed in page loading / settle logic (vs upstream base 5be02c6)
git diff --stat 5be02c6..HEAD -- \
  pkg/engine/web/page.blood \
  pkg/engine/web/page_settle.blood \
  pkg/engine/web/page_tasks.blood

# 2. Run the full 125 / 125 end-to-end verification gate
node tests/smoke/smoke.mjs ./out/agent-browser --js                  # 50/50
python3 tests/agent/hunt_capabilities_bench.py ./out/agent-browser   #  8/8
python3 tests/agent/features_bench.py ./out/agent-browser            # 11/11
python3 tests/agent/real_web_stress_bench.py ./out/agent-browser     # 29/29
python3 tests/agent/agentic_resilience_bench.py ./out/agent-browser  # 14/14
python3 tests/agent/reliability_bench.py ~/.local/bin/blood-browser ./out/agent-browser  # 13/13
```

Deep engineering notes and full benchmark tables are in [`AGENT_BROWSER.md`](AGENT_BROWSER.md). Upstream CLI, CDP, WebDriver, and HTTP API docs live in [`docs/`](docs/).

## License

Built on top of [`blood-browser`](https://github.com/context-dot-dev/blood-browser) by [Context.dev](https://context.dev). Licensed under the [MIT License](LICENSE).
