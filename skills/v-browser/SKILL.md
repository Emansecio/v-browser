---
name: v-browser
description: Fast, token-efficient playbook for operating v-browser (agent-browser) via MCP or single-shot CLI inspect. Use whenever browsing web pages, filling forms, piercing open/closed Shadow DOM or iframes, hydrating Playwright storage_state/cookies, routing through a MITM proxy/CA, or capturing dialogs/console/network telemetry.
---

# Using `v-browser` (Agent Skill)

Use `v-browser` (`agent-browser`) as a fast, low-token browser engine via MCP or CLI.

## 1. Golden MCP Workflow

1. **Navigate:** `goto({ url })` (add `waitUntil: "domcontentloaded"` if full subresources aren't needed).
2. **Orient once:** `snapshot({})` — returns URL, title, scroll bounds, modals, error counts, iframes, `e1..eN` interactive refs, and Markdown in **1 tool call**.
3. **Batch multi-step UI flows:** Use `act` instead of sequential single calls:
   ```json
   {
     "steps": [
       { "action": "fill", "selector": "#email", "value": "user@example.com" },
       { "action": "select", "selector": "#role", "value": "Admin" },
       { "action": "click", "selector": "button[type=submit]" },
       { "action": "wait", "selector": ".dashboard" }
     ],
     "snapshot": true
   }
   ```
4. **Stay lean on follow-up turns:** Use `snapshot({ delta: true })` to receive only DOM/text changes (**−91.9% tokens**). It resets to a full snapshot automatically after navigation.

## 2. Reliable Selectors & Tricky Pages

- **Refs:** Prefer `ref: "eN"` from the latest `snapshot`. Refresh `snapshot` after navigation.
- **Open & closed Shadow DOM:** Chain with `>>>`: `click({ selector: "#card >>> #inner >>> button" })`.
- **Iframes:** Read `Frames:` from `snapshot`, then pass `frame: 1` (0 = top document).
- **Popups / `target="_blank"`:** When a reply includes `[New tab opened: <id> (<url>)]`, switch with `tabs({ action: "switch", tab: "<id>" })`.
- **Scroll:** `scroll({ direction: "down", amount: 600 })` or `scroll({ to: "bottom" })`. Stop scrolling if the reply says `already at page bottom`.
- **Diagnostics on failure:** Never repeat the same failing/no-op call. Inspect `snapshot({})`, `console({ action: "errors" })`, or `network({ action: "errors" })`.
- **Isolated vs Main-World JS:**
  - `evaluate({ expression, isolated: true })` → safe DOM queries immune to page prototype overrides (no access to page `window` globals).
  - `evaluate({ expression, isolated: false })` → reads page state and `--init-script` hooks.

## 3. Authenticated Sessions, Proxies & Preloads

- **Pre-`goto` session hydration:** Call `storage_state({ action: "set", path: "./state.json" })` or `cookies({ action: "set", cookies: [...] })` **before** `goto` so `HttpOnly` cookies and `localStorage` go out on the first request.
- **Save session:** `storage_state({ action: "get", path: "./state.json" })` exports Playwright-compatible `{ cookies, origins }`.
- **MITM proxy + custom CA + preload:**
  ```sh
  agent-browser mcp \
    --proxy-server http://127.0.0.1:8799 \
    --proxy-bypass "<-loopback>" \
    --ca-cert ./mitm-ca.pem \
    --init-script ./preload.js \
    --timeout-navigation 15000 \
    --timeout-action 5000
  ```

## 4. Fast 5 ms Single-Shot CLI Inspection

When you only need one page check (dialogs, console, network, or one JS eval) without keeping an MCP server running:

```sh
agent-browser inspect https://example.com \
  --no-private \
  --wait-until networkidle0 \
  --init-script ./hook.js \
  --storage-state ./state.json \
  --script 'document.title'
```

Returns deterministic JSON on stdout: `{ url, status, title, dialogs, console, network, eval, error }`.

## 5. Playwright → `v-browser` Quick Map

- `page.goto(url)` → `goto({ url, waitUntil })`
- `context.addCookies(list)` → `cookies({ action: "set", cookies: list })`
- `context.storageState({ path })` → `storage_state({ action: "get", path })`
- `browser.newContext({ storageState })` → `storage_state({ action: "set", state | path })` before `goto`
- `context.addInitScript({ path })` → `--init-script PATH`
- `proxy` / `ignoreHTTPSErrors` → `--proxy-server URL`, `--ca-cert PATH`, `--ignore-certificate-errors`
- `page.evaluate(fn)` → `evaluate({ expression, isolated: false | true })`
