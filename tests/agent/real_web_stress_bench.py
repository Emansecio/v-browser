#!/usr/bin/env python3
"""
Real-World Web Diversity & Modern Archetype Stress Suite for v-browser.

Tests v-browser across:
  Part A: 10 deterministic modern web archetypes (React-style controlled inputs,
          IntersectionObserver infinite scroll, <dialog>+inert, multi-step CSRF/302/cookie,
          chunked streaming + fetch hydration, CSS Grid/vars/sticky + screenshot,
          rich form controls + contenteditable + details, Unicode/PT-BR/CJK/RTL/Emoji,
          MutationObserver DOM churn, and --block-trackers real impact).
  Part B: 16 diverse live public websites (news, PT-BR media, encyclopedias, W3C massive specs,
          React/Next.js SSR, SPAs, package registries, GitHub, e-commerce, search, gzip/JSON)
          measuring load time, markdown/snapshot quality, interactive ref count, JS errors,
          and RSS stability inside a single long-lived MCP session.

Usage:
  python3 tests/agent/real_web_stress_bench.py ./out/agent-browser [--local-only] [--live-only]
"""

import gzip
import json
import os
import statistics
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BIN = sys.argv[1] if len(sys.argv) > 1 else "./out/agent-browser"
LOCAL_ONLY = "--local-only" in sys.argv
LIVE_ONLY = "--live-only" in sys.argv

# ---------------------------------------------------------------------------
# Part A: Deterministic Modern Web Archetype Server (10 distinct quirks)
# ---------------------------------------------------------------------------

ARCH_PAGES = {
    "/react-controlled": b"""<!doctype html><html><head><title>React Controlled</title></head><body>
<h1>Controlled Form</h1>
<form id="f">
  <label for="email">Work Email</label>
  <input id="email" name="email" type="email" value="" autocomplete="off">
  <label for="role">Role</label>
  <select id="role"><optgroup label="Eng"><option value="be">Backend</option><option value="fe">Frontend</option></optgroup><optgroup label="Ops"><option value="sre">SRE</option></optgroup></select>
  <button id="go" type="submit" disabled>Create Account</button>
</form>
<div id="state">empty</div>
<script>
const email = document.getElementById('email');
const role = document.getElementById('role');
const btn = document.getElementById('go');
const st = document.getElementById('state');
let model = { email: '', role: 'be' };
function sync() {
  btn.disabled = !(model.email.includes('@') && model.email.includes('.'));
  st.textContent = 'draft:' + model.email + ':' + model.role;
}
email.addEventListener('input', e => { model.email = e.target.value.trim(); sync(); });
role.addEventListener('change', e => { model.role = e.target.value; sync(); });
document.getElementById('f').addEventListener('submit', e => {
  e.preventDefault();
  st.textContent = 'submitted:' + model.email + ':' + model.role;
});
</script></body></html>""",

    "/infinite-scroll": b"""<!doctype html><html><head><title>Infinite Feed</title>
<style>
header { position: sticky; top: 0; height: 64px; background: #111; color: #fff; z-index: 99; }
.card { height: 220px; margin: 12px; padding: 16px; border: 1px solid #ccc; }
</style></head><body>
<header>Sticky Nav</header>
<main id="feed"></main>
<div id="sentinel">Loading more...</div>
<div id="count">0</div>
<script>
const feed = document.getElementById('feed');
const cnt = document.getElementById('count');
let n = 0;
function appendBatch(k) {
  for (let i = 0; i < k; i++) {
    n++;
    const d = document.createElement('div');
    d.className = 'card';
    d.innerHTML = '<h3>Item #' + n + '</h3><button class="pick" data-id="' + n + '">Pick #' + n + '</button>';
    feed.appendChild(d);
  }
  cnt.textContent = String(n);
}
appendBatch(8);
feed.addEventListener('click', e => {
  if (e.target.matches('button.pick')) document.getElementById('sentinel').textContent = 'picked:' + e.target.dataset.id;
});
const io = new IntersectionObserver(entries => {
  if (entries.some(e => e.isIntersecting) && n < 24) appendBatch(8);
});
io.observe(document.getElementById('sentinel'));
window.addEventListener('scroll', () => {
  if (window.scrollY + window.innerHeight >= document.body.scrollHeight - 250 && n < 24) appendBatch(8);
});
</script></body></html>""",

    "/dialog-inert": b"""<!doctype html><html><head><title>Dialog Inert</title>
<style>dialog::backdrop { background: rgba(0,0,0,0.6); }</style></head><body>
<div id="bg">
  <h1>Main Content</h1>
  <button id="open-dlg">Open Settings</button>
  <button id="bg-btn">Background Action</button>
</div>
<dialog id="dlg">
  <h2>Confirm Action</h2>
  <input id="reason" placeholder="Reason">
  <button id="confirm">Confirm Now</button>
  <button id="cancel">Cancel</button>
</dialog>
<div id="out">idle</div>
<script>
const dlg = document.getElementById('dlg');
const bg = document.getElementById('bg');
const out = document.getElementById('out');
document.getElementById('open-dlg').onclick = () => { bg.inert = true; dlg.showModal(); };
document.getElementById('bg-btn').onclick = () => { out.textContent = 'bg-clicked'; };
document.getElementById('confirm').onclick = () => {
  out.textContent = 'confirmed:' + document.getElementById('reason').value;
  dlg.close(); bg.inert = false;
};
document.getElementById('cancel').onclick = () => { dlg.close(); bg.inert = false; out.textContent = 'cancelled'; };
</script></body></html>""",

    "/grid-css-vars": b"""<!doctype html><html><head><title>CSS Grid & Vars</title>
<style>
:root { --accent: #2563eb; --gap: 14px; --card-bg: #f8fafc; }
body { margin: 0; font-family: sans-serif; background: #0f172a; color: #e2e8f0; }
.grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--gap); padding: calc(var(--gap) * 2); }
.tile { background: var(--card-bg); color: #0f172a; padding: 16px; border-radius: 8px; border-left: 4px solid var(--accent); }
.tile:nth-child(even) { --accent: #10b981; }
</style></head><body>
<section class="grid">
  <article class="tile"><h2>Alpha</h2><p>Metric 98.4%</p></article>
  <article class="tile"><h2>Beta</h2><p>Metric 42.1ms</p></article>
  <article class="tile"><h2>Gamma</h2><p>Metric 26.7MB</p></article>
  <article class="tile"><h2>Delta</h2><p>Metric 100%</p></article>
  <article class="tile"><h2>Epsilon</h2><p>Metric 0 err</p></article>
  <article class="tile"><h2>Zeta</h2><p>Metric OK</p></article>
</section>
</body></html>""",

    "/rich-controls": b"""<!doctype html><html><head><title>Rich Controls</title></head><body>
<details id="det"><summary>Advanced Options</summary>
  <label><input id="chk" type="checkbox"> Enable Turbo</label>
  <label><input id="rad2" type="radio" name="tier" value="pro"> Pro Tier</label>
  <div id="ce" contenteditable="true">initial</div>
</details>
<button id="read">Read Controls</button>
<div id="res">none</div>
<script>
document.getElementById('read').onclick = () => {
  const c = document.getElementById('chk').checked;
  const r = document.getElementById('rad2').checked;
  const t = document.getElementById('ce').textContent.trim();
  document.getElementById('res').textContent = c + '|' + r + '|' + t;
};
</script></body></html>""",

    "/unicode-i18n": """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Ação & 日本語 & العربية 🚀</title></head><body>
<h1>Relatório de Desempenho — São Paulo 🇧🇷</h1>
<p lang="ja">高速ブラウザエンジン性能テスト</p>
<p dir="rtl" lang="ar">اختبار المتصفح السريع للوكلاء</p>
<input id="note" placeholder="Comentário">
<button id="save">Salvar Ação</button>
<div id="echo"></div>
<script>
document.getElementById('save').onclick = () => {
  document.getElementById('echo').textContent = 'ok:' + document.getElementById('note').value;
};
</script></body></html>""".encode("utf-8"),

    "/dom-churn": b"""<!doctype html><html><head><title>DOM Churn</title></head><body>
<h1>Live Ticker</h1>
<div id="tick">0</div>
<div id="log"></div>
<button id="buy">Execute Order</button>
<div id="order">pending</div>
<script>
let n = 0;
const tick = document.getElementById('tick');
const log = document.getElementById('log');
const mo = new MutationObserver(() => {
  if (log.children.length > 6) log.removeChild(log.firstChild);
});
mo.observe(log, { childList: true });
const iv = setInterval(() => {
  n++;
  tick.textContent = String(n);
  const s = document.createElement('span');
  s.textContent = '#' + n + ' ';
  log.appendChild(s);
  if (n >= 20) clearInterval(iv);
}, 25);
document.getElementById('buy').onclick = () => {
  clearInterval(iv);
  document.getElementById('order').textContent = 'filled@' + n;
};
</script></body></html>""",

    "/tracker-heavy": b"""<!doctype html><html><head><title>Tracker Heavy Page</title></head><body>
<h1>Clean Article Content</h1>
<p id="body">Main editorial story stays intact even when trackers are blocked.</p>
<div id="status">running</div>
<script>
const trackers = [
  'https://www.google-analytics.com/g/collect?v=2',
  'https://connect.facebook.net/en_US/fbevents.js',
  'https://stats.g.doubleclick.net/r/collect',
  'https://cdn.segment.com/analytics.js/v1/x/analytics.min.js',
  'https://static.hotjar.com/c/hotjar-1.js',
];
Promise.all(trackers.map(u => fetch(u).then(() => 'ok').catch(() => 'blocked'))).then(res => {
  const blocked = res.filter(x => x === 'blocked').length;
  document.getElementById('status').textContent = 'blocked=' + blocked + '/' + trackers.length;
});
</script></body></html>""",

    "/radix-covered": b"""<!doctype html><html><head><title>Radix Pointerdown</title></head><body>
<div style="position:relative;height:60px">
  <button id="radix-trigger" type="button">Open Menu</button>
  <div id="sticky-overlay" style="position:absolute;inset:0;background:rgba(0,0,0,0.01)"></div>
</div>
<div id="menu" hidden>Menu Open</div>
<div id="evs"></div>
<script>
const evs = [];
const t = document.getElementById('radix-trigger');
for (const k of ['pointerdown','mousedown','pointerup','mouseup','click']) {
  t.addEventListener(k, () => {
    evs.push(k);
    if (k === 'pointerdown') document.getElementById('menu').hidden = false;
    document.getElementById('evs').textContent = evs.join(',');
  });
}
</script></body></html>""",

    "/lazy-change": b"""<!doctype html><html><head><title>Lazy Change Form</title></head><body>
<input id="lazy" type="text" placeholder="Amount">
<div id="committed">unset</div>
<script>
document.getElementById('lazy').addEventListener('change', e => {
  document.getElementById('committed').textContent = 'changed:' + e.target.value;
});
</script></body></html>""",

    "/challenge-interstitial": b"""<!doctype html><html><head><title>Just a moment...</title></head><body>
<div id="challenge-running">Checking if the site connection is secure</div>
<div class="cf-turnstile"></div>
</body></html>""",

    "/csr-spa-shell": b"""<!doctype html><html><head><title>CSR SPA App</title></head><body>
<noscript>You must enable JavaScript to run this application.</noscript>
<app-root></app-root>
<script>
// Simulate SvelteKit / Angular CSR hydration: load fires on empty shell, then async fetch populates DOM
setTimeout(() => {
  fetch('/api/items-gz').then(r => r.json()).then(d => {
    const root = document.querySelector('app-root');
    root.innerHTML = '<h1>Hydrated SPA Dashboard</h1><p>Loaded ' + d.items.length + ' items including ' + d.items[2].name + ' cleanly after load.</p><button id="spa-cta">Inspect Item</button>';
  });
}, 80);
</script></body></html>""",

    "/tracker-expanded": b"""<!doctype html><html><head><title>Expanded Tracker Check</title></head><body>
<h1>Editorial Content Preserved</h1>
<div id="status">running</div>
<script>
const trackers = [
  'https://static.chartbeat.com/js/chartbeat.js',
  'https://tm.jsuol.com.br/uoltm.js',
  'https://cdn.tinypass.com/api/tinypass.min.js',
  'https://fundingchoicesmessages.google.com/i/pub-1',
  'https://abc.edge.permutive.app/v1/p.js',
];
Promise.all(trackers.map(u => fetch(u).then(() => 'ok').catch(() => 'blocked'))).then(res => {
  const blocked = res.filter(x => x === 'blocked').length;
  document.getElementById('status').textContent = 'blocked=' + blocked + '/' + trackers.length;
});
</script></body></html>""",
}


class ArchHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/auth-start":
            body = b"""<!doctype html><html><head><title>Login Step 1</title></head><body>
<form method="POST" action="/auth-submit">
  <input type="hidden" name="csrf" value="tok_98765">
  <input id="user" name="user" placeholder="Username">
  <button id="login" type="submit">Sign In</button>
</form></body></html>"""
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Set-Cookie", "csrf_cookie=tok_98765; Path=/; HttpOnly; SameSite=Lax")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/auth-dashboard":
            cookie = self.headers.get("Cookie", "")
            ok = "session_id=ok_alice" in cookie
            body = f'<!doctype html><html><head><title>Dashboard</title></head><body><div id="dash">{"AUTH_OK" if ok else "AUTH_FAIL:" + cookie}</div></body></html>'.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/stream-hydrate":
            # Chunked HTML + gzipped JSON fetch endpoint
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            chunks = [
                b"<!doctype html><html><head><title>Stream Hydrate</title></head><body>",
                b'<h1>Hydrating App</h1><div id="app">loading...</div>',
                b"""<script>fetch('/api/items-gz').then(r=>r.json()).then(d=>{
                    document.getElementById('app').textContent = 'hydrated:' + d.items.length + ':' + d.items[2].name;
                });</script></body></html>""",
            ]
            for c in chunks:
                self.wfile.write(f"{len(c):x}\r\n".encode() + c + b"\r\n")
                self.wfile.flush()
                time.sleep(0.03)
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
            return

        if path == "/api/items-gz":
            raw = json.dumps({"items": [{"id": 1, "name": "a"}, {"id": 2, "name": "b"}, {"id": 3, "name": "gamma"}]}).encode()
            comp = gzip.compress(raw)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(comp)))
            self.end_headers()
            self.wfile.write(comp)
            return

        body = ARCH_PAGES.get(path, b"<html><body>404</body></html>")
        self.send_response(200 if path in ARCH_PAGES else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path == "/auth-submit":
            clen = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(clen).decode("utf-8", "replace")
            form = parse_qs(raw)
            cookie = self.headers.get("Cookie", "")
            user = form.get("user", [""])[0]
            csrf = form.get("csrf", [""])[0]
            if csrf == "tok_98765" and "csrf_cookie=tok_98765" in cookie and user:
                self.send_response(302)
                self.send_header("Location", "/auth-dashboard")
                self.send_header("Set-Cookie", f"session_id=ok_{user}; Path=/; HttpOnly; SameSite=Lax")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            body = f"CSRF_ERR user={user} csrf={csrf} cookie={cookie}".encode()
            self.send_response(403)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()


# ---------------------------------------------------------------------------
# MCP Client Helper
# ---------------------------------------------------------------------------

def tree_rss_mb(root_pid: int) -> float:
    children, rss_kb = {}, {}
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        pid = int(entry)
        try:
            with open(f"/proc/{pid}/status", "r") as f:
                ppid, rss = 0, 0
                for line in f:
                    if line.startswith("PPid:"):
                        ppid = int(line.split()[1])
                    elif line.startswith("VmRSS:"):
                        rss = int(line.split()[1])
                children.setdefault(ppid, []).append(pid)
                rss_kb[pid] = rss
        except OSError:
            continue
    seen, stack, total = set(), [root_pid], 0
    while stack:
        p = stack.pop()
        if p in seen:
            continue
        seen.add(p)
        total += rss_kb.get(p, 0)
        stack.extend(children.get(p, ()))
    return round(total / 1024.0, 1)


class Mcp:
    def __init__(self, extra=()):
        self.p = subprocess.Popen(
            [BIN, "mcp", *extra],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.id = 0
        self.rpc("initialize", {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "stress", "version": "1"},
        })

    def rpc(self, method, params):
        self.id += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.id, "method": method, "params": params}) + "\n")
        self.p.stdin.flush()
        line = self.p.stdout.readline()
        if not line:
            raise RuntimeError(f"MCP EOF stderr={self.p.stderr.read()[:300]}")
        return json.loads(line)

    def call(self, name, args):
        t0 = time.perf_counter()
        r = self.rpc("tools/call", {"name": name, "arguments": args})
        ms = round((time.perf_counter() - t0) * 1000.0, 1)
        res = r.get("result", {})
        is_err = res.get("isError", False) or ("error" in r)
        txt = ""
        for c in res.get("content", []):
            if c.get("type") == "text":
                txt += c.get("text", "")
            elif c.get("type") == "image":
                txt += f"[image:{len(c.get('data', ''))}b64]"
        return (not is_err), txt, ms

    def close(self):
        try:
            self.p.stdin.close()
        except Exception:
            pass
        try:
            self.p.wait(timeout=3)
        except Exception:
            self.p.kill()


# ---------------------------------------------------------------------------
# Part B: Diverse Live Public Websites (16 sites spanning real-world stacks)
# ---------------------------------------------------------------------------

LIVE_SITES = [
    # (name, url, expected_substring_case_insensitive, min_text_len, expect_interactive_refs)
    ("HackerNews",       "https://news.ycombinator.com/",                        "hacker news",   500,  True),
    ("Lobsters",         "https://lobste.rs/",                                   "lobsters",      500,  True),
    ("Wikipedia_EN",     "https://en.wikipedia.org/wiki/Web_browser",            "web browser",  2000,  True),
    ("Wikipedia_PT",     "https://pt.wikipedia.org/wiki/Navegador_web",          "navegador",    1500,  True),
    ("MDN_ShadowRoot",   "https://developer.mozilla.org/en-US/docs/Web/API/ShadowRoot", "shadowroot", 800, True),
    ("Python_Docs",      "https://docs.python.org/3/library/asyncio.html",       "asyncio",      1500,  True),
    ("Rust_Lang",        "https://www.rust-lang.org/",                           "rust",          500,  True),
    ("GitHub_vBrowser",  "https://github.com/Emansecio/v-browser",               "v-browser",     800,  True),
    ("PyPI_Requests",    "https://pypi.org/project/requests/",                   "requests",      600,  True),
    ("BooksToScrape",    "https://books.toscrape.com/",                          "books",         500,  True),
    ("W3C_CSS_Grid_2",   "https://www.w3.org/TR/css-grid-2/",                    "grid",         3000,  True),
    ("React_Dev_Learn",  "https://react.dev/learn",                              "react",         600,  True),
    ("G1_Globo_PTBR",    "https://g1.globo.com/",                                "g1",            500,  True),
    ("BBC_News",         "https://www.bbc.com/news",                             "bbc",           500,  True),
    ("Httpbin_Gzip",     "https://httpbin.org/gzip",                             "gzipped",        50, False),
    ("Example_Minimal",  "https://example.com/",                                 "example domain", 80,  True),
    ("Crates_IO_SPA",    "https://crates.io/crates/serde",                       "serde",         400,  True),
    ("BCB_GovBR_SPA",    "https://www.bcb.gov.br/",                              "banco central", 400,  True),
    ("TabNews_PTBR",     "https://www.tabnews.com.br/",                          "tabnews",       400,  True),
    ("UOL_PTBR",         "https://www.uol.com.br/",                              "uol",           500,  True),
    ("Svelte_Dev",       "https://svelte.dev/",                                  "svelte",        400,  True),
    ("VueJS_Org",        "https://vuejs.org/",                                   "vue",           400,  True),
    ("Cloudflare_Docs",  "https://developers.cloudflare.com/",                   "cloudflare",    400,  True),
    ("OWASP_Security",   "https://owasp.org/",                                   "owasp",         400,  True),
]


def run_local_archetypes():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), ArchHandler)
    port = srv.server_address[1]
    base = f"http://127.0.0.1:{port}"
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    print("=== PART A: 15 MODERN WEB ARCHETYPES (LOCAL DETERMINISTIC STRESS) ===")
    passed, total = 0, 0

    def rec(name, ok, detail):
        nonlocal passed, total
        total += 1
        if ok:
            passed += 1
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:30s} {detail}")

    m = Mcp(("--allow-private-networks",))
    try:
        # 1. React-style controlled form (disabled button unlocks after input + optgroup select + submit)
        m.call("goto", {"url": f"{base}/react-controlled"})
        ok1, _, t1 = m.call("fill", {"selector": "#email", "value": "dev@vbrowser.io"})
        ok2, _, _ = m.call("select", {"selector": "#role", "label": "SRE"})
        ok3, _, _ = m.call("click", {"selector": "#go"})
        _, st, _ = m.call("evaluate", {"expression": "document.getElementById('state').textContent"})
        rec("A1_react_controlled_form", ok1 and ok2 and ok3 and "submitted:dev@vbrowser.io:sre" in st, f"ms={t1} state={st.strip()}")

        # 2. Infinite scroll + IntersectionObserver + sticky header
        m.call("goto", {"url": f"{base}/infinite-scroll"})
        m.call("scroll", {"direction": "down", "amount": 2200})
        m.call("wait", {"selector": "#count", "text": "16", "timeoutMs": 2000})
        _, cnt1, _ = m.call("evaluate", {"expression": "document.getElementById('count').textContent"})
        ok_p, _, _ = m.call("click", {"selector": "button[data-id='12']"})
        _, sent, _ = m.call("evaluate", {"expression": "document.getElementById('sentinel').textContent"})
        rec("A2_infinite_scroll_sticky", ok_p and int(json.loads(cnt1)) >= 16 and "picked:12" in sent, f"loaded={cnt1.strip()} sent={sent.strip()}")

        # 3. <dialog showModal()> + inert background
        m.call("goto", {"url": f"{base}/dialog-inert"})
        m.call("click", {"selector": "#open-dlg"})
        m.call("fill", {"selector": "#reason", "value": "ship-v2"})
        m.call("click", {"selector": "#confirm"})
        _, dout, _ = m.call("evaluate", {"expression": "document.getElementById('out').textContent"})
        rec("A3_dialog_showModal_inert", "confirmed:ship-v2" in dout, f"out={dout.strip()}")

        # 4. Multi-step Auth + CSRF + 302 Redirect + HttpOnly Cookie
        m.call("goto", {"url": f"{base}/auth-start"})
        m.call("fill", {"selector": "#user", "value": "alice"})
        m.call("click", {"selector": "#login"})
        m.call("wait", {"selector": "#dash", "timeoutMs": 2000})
        _, dash, _ = m.call("evaluate", {"expression": "document.getElementById('dash').textContent"})
        rec("A4_csrf_302_httponly_auth", "AUTH_OK" in dash, f"dash={dash.strip()}")

        # 5. Chunked streaming HTML + Gzipped JSON fetch hydration
        m.call("goto", {"url": f"{base}/stream-hydrate"})
        m.call("wait", {"selector": "#app", "text": "hydrated:", "timeoutMs": 3000})
        _, hyd, _ = m.call("evaluate", {"expression": "document.getElementById('app').textContent"})
        rec("A5_chunked_gzip_hydration", "hydrated:3:gamma" in hyd, f"app={hyd.strip()}")

        # 6. CSS Grid + Custom Props + calc() + Screenshot raster
        ok_g, _, tg = m.call("goto", {"url": f"{base}/grid-css-vars"})
        ok_s, shot, ts = m.call("screenshot", {})
        rec("A6_css_grid_vars_screenshot", ok_g and ok_s and "[image:" in shot, f"goto={tg}ms shot={ts}ms {shot}")

        # 7. Rich controls (<details>, checkbox, radio, contenteditable)
        m.call("goto", {"url": f"{base}/rich-controls"})
        m.call("click", {"selector": "summary"})
        m.call("click", {"selector": "#chk"})
        m.call("click", {"selector": "#rad2"})
        m.call("fill", {"selector": "#ce", "value": "edited-ce"})
        m.call("click", {"selector": "#read"})
        _, rres, _ = m.call("evaluate", {"expression": "document.getElementById('res').textContent"})
        rec("A7_details_radio_contentedit", "true|true|edited-ce" in rres, f"res={rres.strip()}")

        # 8. Unicode / PT-BR / CJK / Arabic RTL / Emoji
        m.call("goto", {"url": f"{base}/unicode-i18n"})
        _, snap_u, _ = m.call("snapshot", {})
        m.call("fill", {"selector": "#note", "value": "Ótimo 🚀 日本語"})
        m.call("click", {"selector": "#save"})
        _, echo, _ = m.call("evaluate", {"expression": "document.getElementById('echo').textContent"})
        rec("A8_unicode_ptbr_cjk_rtl", "São Paulo" in snap_u and "ok:Ótimo 🚀 日本語" in echo, f"echo={echo.strip()}")

        # 9. MutationObserver high-frequency DOM churn + interactive click
        m.call("goto", {"url": f"{base}/dom-churn"})
        time.sleep(0.15)
        ok_b, _, tb = m.call("click", {"selector": "#buy"})
        _, ord_st, _ = m.call("evaluate", {"expression": "document.getElementById('order').textContent"})
        rec("A9_mutation_observer_churn", ok_b and "filled@" in ord_st, f"click={tb}ms order={ord_st.strip()}")

        # 11. Radix/React Aria covered click dispatches full pointerdown->mousedown->pointerup->mouseup->click lifecycle
        m.call("goto", {"url": f"{base}/radix-covered"})
        ok_rx, _, _ = m.call("click", {"selector": "#radix-trigger"})
        _, evs_rx, _ = m.call("evaluate", {"expression": "document.getElementById('evs').textContent + '|open=' + (!document.getElementById('menu').hidden)"})
        rec("A11_radix_pointerdown_covered", ok_rx and "pointerdown,mousedown,pointerup,mouseup,click|open=true" in evs_rx, f"evs={evs_rx.strip()}")

        # 12. fill fires bubbling change event for Vue v-model.lazy / Angular blur / HTMX forms
        m.call("goto", {"url": f"{base}/lazy-change"})
        ok_lz, _, _ = m.call("fill", {"selector": "#lazy", "value": "9950"})
        _, cmt_lz, _ = m.call("evaluate", {"expression": "document.getElementById('committed').textContent"})
        rec("A12_fill_fires_change_lazy", ok_lz and "changed:9950" in cmt_lz, f"committed={cmt_lz.strip()}")

        # 13. Honest human-verification / bot-protection interstitial alert on goto & snapshot
        _, ch_goto, _ = m.call("goto", {"url": f"{base}/challenge-interstitial"})
        _, ch_snap, _ = m.call("snapshot", {})
        rec("A13_interstitial_alert", "Human-verification" in ch_goto and "Challenge:" in ch_snap, f"goto_alert={'Human-verification' in ch_goto} snap_alert={'Challenge:' in ch_snap}")

        # 14. CSR SPA auto-hydration on default goto without explicit wait()
        ok_spa, _, t_spa = m.call("goto", {"url": f"{base}/csr-spa-shell"})
        _, spa_snap, _ = m.call("snapshot", {})
        rec("A14_csr_spa_auto_hydration", ok_spa and "Hydrated SPA Dashboard" in spa_snap and "Inspect Item" in spa_snap, f"goto={t_spa}ms hydrated={'Hydrated SPA Dashboard' in spa_snap}")

        rss_a = tree_rss_mb(m.p.pid)
    finally:
        m.close()

    # 10 & 15. --block-trackers blocks both core and expanded global/BR trackers with zero content breakage
    mt = Mcp(("--allow-private-networks", "--block-trackers"))
    try:
        mt.call("goto", {"url": f"{base}/tracker-heavy"})
        mt.call("wait", {"selector": "#status", "text": "blocked=", "timeoutMs": 3000})
        _, tst, _ = mt.call("evaluate", {"expression": "document.getElementById('status').textContent"})
        _, btxt, _ = mt.call("evaluate", {"expression": "document.getElementById('body').textContent"})
        rec("A10_block_trackers_5of5", "blocked=5/5" in tst and "stays intact" in btxt, f"status={tst.strip()} rss_sessionA={rss_a}MB")

        mt.call("goto", {"url": f"{base}/tracker-expanded"})
        mt.call("wait", {"selector": "#status", "text": "blocked=", "timeoutMs": 3000})
        _, tst2, _ = mt.call("evaluate", {"expression": "document.getElementById('status').textContent"})
        rec("A15_block_trackers_expanded", "blocked=5/5" in tst2, f"status={tst2.strip()}")
    finally:
        mt.close()

    srv.shutdown()
    print(f"PART A SCORE: {passed}/{total}\n")
    return passed, total


def run_live_sites():
    print(f"=== PART B: {len(LIVE_SITES)} DIVERSE LIVE PUBLIC WEBSITES (SINGLE LONG-LIVED MCP SESSION) ===")
    m = Mcp(("--block-trackers",))
    passed, total = 0, 0
    latencies = []
    details = []
    rss_start = tree_rss_mb(m.p.pid)
    try:
        for name, url, expect, min_len, need_refs in LIVE_SITES:
            total += 1
            ok_g, gtxt, ms_g = m.call("goto", {"url": url, "timeoutMs": 12000})
            if not ok_g and ("ERR_CONNECTION_REFUSED" in gtxt or "Timed out" in gtxt):
                # One transparent retry for transient external internet blips
                ok_g, gtxt, ms_g = m.call("goto", {"url": url, "timeoutMs": 12000})
            ok_s, snap, ms_s = m.call("snapshot", {})
            ok_c, con, _ = m.call("console", {"level": "error"})
            # Count interactive refs (format: "   e1 link ...") and rough text length
            import re
            refs = len(re.findall(r"^\s+e\d+\b", snap, re.M))
            snap_len = len(snap)
            has_expect = (expect.lower() in snap.lower()) or (expect.lower() in gtxt.lower())
            # For JSON endpoints (no interactive refs), inspect page text via evaluate if snapshot is compact
            if not has_expect and not need_refs:
                _, body_txt, _ = m.call("evaluate", {"expression": "document.body ? document.body.innerText : ''"})
                has_expect = expect.lower() in body_txt.lower()
                snap_len = max(snap_len, len(body_txt))
            ok = ok_g and ok_s and has_expect and snap_len >= min_len and (not need_refs or refs >= 1)
            if ok:
                passed += 1
            latencies.append(ms_g)
            err_lines = [ln for ln in con.splitlines() if ln.strip() and "No console" not in ln and "0 messages" not in ln]
            err_cnt = len(err_lines)
            status = "PASS" if ok else "FAIL"
            note = f"goto={ms_g:6.1f}ms snap={ms_s:5.1f}ms len={snap_len:6d}B refs={refs:3d} js_err={err_cnt}"
            if not ok:
                note += f" | g_ok={ok_g} has='{expect}'={has_expect} head={gtxt[:70]!r}"
            print(f"  [{status}] {name:18s} {note}")
            details.append((name, ok, ms_g, ms_s, snap_len, refs, err_cnt))
        rss_end = tree_rss_mb(m.p.pid)
    finally:
        m.close()

    med_ms = round(statistics.median(latencies), 1) if latencies else 0.0
    p90_ms = round(sorted(latencies)[int(0.9 * (len(latencies) - 1))], 1) if latencies else 0.0
    print(f"PART B SCORE: {passed}/{total} | median_goto={med_ms}ms p90={p90_ms}ms | RSS start={rss_start}MB -> end={rss_end}MB\n")
    return passed, total


def main():
    p_tot, t_tot = 0, 0
    if not LIVE_ONLY:
        p, t = run_local_archetypes()
        p_tot += p
        t_tot += t
    if not LOCAL_ONLY:
        p, t = run_live_sites()
        p_tot += p
        t_tot += t
    print(f"OVERALL REAL-WEB & ARCHETYPE STRESS SCORE: {p_tot}/{t_tot}")
    sys.exit(0 if p_tot == t_tot else 1)


if __name__ == "__main__":
    main()
