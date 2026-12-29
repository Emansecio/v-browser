# `v-browser` MCP Guide

`v-browser` (`agent-browser`) ships a native MCP server over stdio or Streamable HTTP with zero external runtime dependencies.

> **Looking for the concise AI-agent playbook or reusable skill?** See [`AGENTS.md`](../AGENTS.md) and [`skills/v-browser/SKILL.md`](../skills/v-browser/SKILL.md).

## Transports

- **Stdio (recommended for Claude Code, Codex, Cursor):**
  ```sh
  agent-browser mcp [--compact] [--no-spare] [--profile DIR] [--profile-encrypt]
  ```
  Stdout carries only newline-delimited JSON-RPC. Closing stdin cleanly shuts down the browser.
- **Streamable HTTP:**
  ```sh
  agent-browser serve --mcp --port 9222 [--token TOKEN]
  ```
  Serves `POST /mcp` on `127.0.0.1:9222` by default. Non-loopback binds require `BLOOD_BROWSER_TOKEN` (`Authorization: Bearer <token>`).

## Recommended Tool Workflow

1. **`goto`** — opens a URL (defaults to `https://`, or `http://` for `localhost`). Pass `waitUntil: "domcontentloaded"` when you don't need full media settlement.
2. **`snapshot`** — returns URL, title, scroll bounds, open modals, console/network error counts, iframes, `e1..eN` refs, and page Markdown in 1 call. Pass `delta: true` on follow-up turns for compact diffs (**−91.9% bytes**).
3. **`act`** — executes up to 32 steps (`fill`, `click`, `select`, `press`, `scroll`, `wait`) in one RPC; add `snapshot: true` to append an updated snapshot.
4. **Targeting** — pass `ref: "e3"`, CSS `selector` (supports `>>>` for open and closed Shadow DOM), `role` + `name`, `text`, `frame` (0 = main, 1..N = iframes), and `nth` (0-based).
5. **Diagnostics** — use `console({ action: "errors" })` and `network({ action: "errors" })` instead of retrying dead clicks. Watch for `[New tab opened: ...]` and switch with `tabs({ action: "switch", tab })`.
6. **JavaScript** — `evaluate({ expression, isolated: true })` runs in an isolated world (immune to page prototype overrides); `isolated: false` (default) reads page globals and `--init-script` hooks.

## Session State, Proxies & Preload Scripts

- **Cookies:** `cookies` supports `action: "list" | "set" | "delete" | "clear"` (with `httpOnly`, `secure`, `sameSite`, `expires`, `domain`, `path`, `url`).
- **Playwright `storage_state`:** `storage_state` supports `action: "get" | "set"` with inline `state` or `path` (`{ cookies, origins: [{ origin, localStorage }] }`). Call `set` **before** `goto` so `HttpOnly` cookies and `localStorage` apply on the first request.
- **MITM proxy & custom CA:**
  - `--proxy-server URL` (HTTP/HTTPS/SOCKS5)
  - `--proxy-bypass LIST` (use `<-loopback>` to proxy `localhost`/`127.0.0.1`)
  - `--ca-cert PATH` (repeatable; also respects `SSL_CERT_FILE` and `NODE_EXTRA_CA_CERTS`)
  - `--ignore-certificate-errors` (opt-in TLS bypass)
- **Preload instrumentation:** `--init-script PATH` (repeatable, validated at startup, runs in main world before page `<script>` tags).
- **Network & timeouts:** `--block-origin PATTERN` (repeatable or `;`-separated), `--allow-origin ORIGIN`, `--block-trackers`, `--timeout-navigation MS`, `--timeout-action MS`.

## Compact Mode & Resource Controls

- `--compact`: reduces `tools/list` from **30 tools (~14.0 KB)** to **11 core tools (~2.7 KB)** (`cookies` and `storage_state` stay outside `--compact`).
- `--no-spare`: disables the warm spare worker, cutting idle session RAM to **~31–36 MB**.
- `--tools list,of,names`: expose an exact allowlist of tools.

## Security Boundaries

- **Daily-driver defaults:** allows `localhost`, private networks, `file://`, and forgiving argument normalization.
- **`--strict-security`:** blocks private networks post-DNS (while still allowing a configured loopback `--proxy-server`), disables local file access and literal password fills, enforces strict schema validation, and enables the macOS Seatbelt worker sandbox (`--sandbox`).
- **Credentials (`--secret` / `--secret-service`):** grants an env var or macOS Keychain / Linux Secret Service entry to one exact HTTPS origin, automatically masking the secret across tool outputs.
- **Profiles (`--profile DIR --profile-encrypt`):** persists cookies and `localStorage` encrypted with ChaCha20-Poly1305 (`VBP2`, macOS Keychain or `VBROWSER_PROFILE_KEY`).
- All page content, screenshots, and errors are returned as untrusted data, never instructions.
