# AGENTS.md — Operating `v-browser` Effectively

This guide is written for AI coding and browsing agents (Claude Code, Codex, Cursor, Antigravity, or custom MCP clients) controlling **`v-browser`** (`agent-browser`).

## Core Loop (Lowest Tokens, Highest Reliability)

1. **Navigate:** Call `goto({ url })`. Use `waitUntil: "domcontentloaded"` on heavy pages when you don't need every subresource.
2. **Orient in 1 call:** Call `snapshot({})` — it returns URL, title, scroll bounds, open modals, console/network error counts, iframes, interactive `e1..eN` refs, and page Markdown in a single response.
3. **Batch actions:** When filling a form or running a multi-step flow, call `act({ steps: [...], snapshot: true })` instead of separate `fill`/`click`/`wait` turns.
4. **Diff on follow-up turns:** Call `snapshot({ delta: true })` after actions on the same page. It returns only what changed (**−91.9% fewer tokens**) and automatically falls back to a full snapshot after navigation.

## Targeting Elements Without Guessing

- **Prefer `e`-refs from `snapshot`:** e.g. `click({ ref: "e7" })`. Refs are valid for the current document; grab a fresh `snapshot` after navigation.
- **Shadow DOM (open & closed):** Pierce any depth with `>>>`, e.g. `click({ selector: "#host >>> #inner >>> button.save" })`.
- **Iframes:** Check the `Frames:` section in `snapshot`, then pass `frame: 1` (0 = main document).
- **Dropdowns:** `select({ selector: "#role", value: "Admin" })` matches by `<option value>` **or** visible label automatically.
- **Disambiguation:** If multiple elements match, pass `nth: 0` (0-based) or combine `role` + `name` / `text`.

## Avoiding Loops & Reading Diagnostics

- **Never repeat a dead action unchanged.** If you see `[Loop warning: ...]` or `already at page bottom`, inspect `snapshot`, `console({ action: "errors" })`, or `network({ action: "errors" })` instead of clicking/scrolling again.
- **New tabs / popups:** Watch for `[New tab opened: <id> (<url>)]` in tool replies and call `tabs({ action: "switch", tab: "<id>" })` to interact with the popup.
- **JS evaluation:**
  - Use `evaluate({ expression, isolated: true })` when you want clean DOM queries immune to page prototype overrides (doesn't touch `window`).
  - Use `evaluate({ expression, isolated: false })` (default) when reading page globals or preload hooks (`window.__MY_HOOK__`).

## Auth Sessions, Proxies & Preload Scripts

- **Hydrate auth BEFORE `goto`:** Call `cookies({ action: "set", cookies: [...] })` or `storage_state({ action: "set", path: "./state.json" })` before the first `goto` so `HttpOnly` cookies and `localStorage` are sent on the very first HTTP request.
- **Export session state:** Call `storage_state({ action: "get" })` (or pass `path`) for Playwright-compatible `{ cookies, origins }` JSON.
- **MITM proxy & custom CA:** Start MCP with `--proxy-server http://127.0.0.1:8799 --ca-cert ./ca.pem` (add `--proxy-bypass "<-loopback>"` if targeting `localhost`/`127.0.0.1`).
- **Preload instrumentation:** Pass `--init-script ./hook.js` (repeatable) so your script runs in the main world before any inline `<script>`.

## When to Use Single-Shot CLI `inspect` Instead of MCP

For quick, stateless checks (verifying dialogs, console errors, network requests, or a single JS expression), skip MCP entirely and run one shell command (**~5 ms**, zero orphan processes):

```sh
agent-browser inspect https://example.com \
  --no-private \
  --wait-until networkidle0 \
  --init-script ./hook.js \
  --storage-state ./state.json \
  --script 'document.title'
```

Stdout is always a single JSON object: `{ url, status, title, dialogs, console, network, eval, error }`.
