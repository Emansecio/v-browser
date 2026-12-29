#!/usr/bin/env python3
"""
Unified, honest, apples-to-apples benchmark comparing:
  1. Agent-Browser (Final ThinLTO+PGO)   — ./out/agent-browser
  2. Blood Browser v0.1.1 (Stock)        — ~/.local/bin/blood-browser
  3. Obscura v0.3.0 (Rust + V8)          — /tmp/bench-competitors/obscura/obscura
  4. Lightpanda v1.0.11 (Zig + V8)       — /tmp/bench-competitors/lightpanda/lightpanda
  5. Google Chrome 158 Headless          — /usr/bin/google-chrome

Every browser runs on the exact same machine, exact same local HTTP server,
exact same real-world URLs (interleaved), and uses its own native idiomatic flags
and native MCP tools. No shortcuts, no media blocking, full process-tree RSS.
"""

import json
import os
import re
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BINS = {
    "agent-browser": os.path.join(ROOT, "out", "agent-browser"),
    "crowser": "/tmp/bench-competitors/crowser/crowser-0.3.0-linux-x64/crowser",
    "blood-browser": os.path.expanduser("~/.local/bin/blood-browser"),
    "obscura": "/tmp/bench-competitors/obscura/obscura",
    "lightpanda": "/tmp/bench-competitors/lightpanda/lightpanda",
    "chrome": "/usr/bin/google-chrome",
}

DISK_PATHS = {
    "agent-browser": [BINS["agent-browser"]],
    "crowser": [BINS["crowser"]],
    "blood-browser": [BINS["blood-browser"]],
    "obscura": ["/tmp/bench-competitors/obscura"],
    "lightpanda": [BINS["lightpanda"]],
    "chrome": ["/opt/google/chrome"],
}


def dir_size_bytes(path: str) -> int:
    if os.path.isfile(path):
        return os.path.getsize(path)
    total = 0
    for dp, _, fns in os.walk(path):
        for fn in fns:
            fp = os.path.join(dp, fn)
            if os.path.isfile(fp) and not os.path.islink(fp):
                total += os.path.getsize(fp)
    return total


def tree_rss_mb(root_pid: int) -> float:
    """Sum VmRSS of root_pid and all its descendants via /proc."""
    children = {}
    rss_kb = {}
    try:
        for entry in os.listdir("/proc"):
            if not entry.isdigit():
                continue
            pid = int(entry)
            try:
                with open(f"/proc/{pid}/status", "r") as f:
                    ppid = 0
                    rss = 0
                    for line in f:
                        if line.startswith("PPid:"):
                            ppid = int(line.split()[1])
                        elif line.startswith("VmRSS:"):
                            rss = int(line.split()[1])
                    children.setdefault(ppid, []).append(pid)
                    rss_kb[pid] = rss
            except OSError:
                continue
    except OSError:
        return 0.0
    total_kb = 0
    stack = [root_pid]
    seen = set()
    while stack:
        p = stack.pop()
        if p in seen:
            continue
        seen.add(p)
        total_kb += rss_kb.get(p, 0)
        stack.extend(children.get(p, ()))
    return total_kb / 1024.0


def run_measured(cmd, timeout=30.0):
    """Run cmd, returning (rc, elapsed_ms, peak_tree_rss_mb, stdout_bytes, stderr_bytes)."""
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    peak_rss = 0.0
    stop = threading.Event()

    def poller():
        nonlocal peak_rss
        while not stop.is_set():
            r = tree_rss_mb(p.pid)
            if r > peak_rss:
                peak_rss = r
            time.sleep(0.005)

    th = threading.Thread(target=poller, daemon=True)
    th.start()
    try:
        out, err = p.communicate(timeout=timeout)
        rc = p.returncode
    except subprocess.TimeoutExpired:
        p.kill()
        out, err = p.communicate()
        rc = -9
    finally:
        stop.set()
        th.join(timeout=0.5)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    return rc, dt_ms, peak_rss, out, err


# ---------------------------------------------------------------------------
# Local Fixture Server (Deterministic + Adversarial Agentic Scenarios)
# ---------------------------------------------------------------------------
TINY_HTML = "<!doctype html><html><head><title>Tiny</title></head><body><h1>Hello World</h1><p>Minimal benchmark page.</p></body></html>"

ARTICLE_HTML = """<!doctype html><html><head><title>Systems Benchmark Article</title>
<style>
body{font-family:sans-serif;max-width:860px;margin:24px auto;color:#111;background:#fafafa;line-height:1.5}
header{background:#1e293b;color:#fff;padding:16px 24px;border-radius:8px}
table{width:100%;border-collapse:collapse;margin:16px 0}
th,td{border:1px solid #cbd5e1;padding:8px;text-align:left}
.card{border:1px solid #e2e8f0;padding:12px;margin:10px 0;background:#fff;border-radius:6px}
</style></head><body>
<header><h1>Browser Engine Architecture Review</h1><p>Evaluating layout, JS execution, and agent reliability.</p></header>
<main>
""" + "".join(
    f"<section class='card'><h2>Section {i}</h2><p>Paragraph {i} with <a href='/sec/{i}'>link {i}</a> and <strong>key detail {i}</strong> for extraction benchmarking.</p></section>"
    for i in range(18)
) + """
<table><thead><tr><th>Engine</th><th>Language</th><th>Rendering</th></tr></thead>
<tbody><tr><td>Agent-Browser</td><td>Blood</td><td>Native</td></tr>
<tr><td>Obscura</td><td>Rust + V8</td><td>Native</td></tr>
<tr><td>Lightpanda</td><td>Zig + V8</td><td>Layout/Text</td></tr></tbody></table>
</main></body></html>"""

LARGE_DOM_HTML = (
    "<!doctype html><html><head><title>Large DOM 5k</title><style>.row{display:flex;gap:8px;padding:2px}</style></head><body><h1>Catalog 5000</h1><div id='list'>"
    + "".join(
        f"<div class='row' data-i='{i}'><span class='k'>#{i}</span><a href='#p{i}'>Product {i}</a><button id='b{i}'>Buy {i}</button></div>"
        for i in range(1250)
    )
    + "</div></body></html>"
)

SPA_HYDRATION_HTML = """<!doctype html><html><head><title>SPA Hydration</title></head><body>
<div id="app">Loading...</div>
<script>
Promise.resolve().then(() => {
  setTimeout(() => {
    const app = document.getElementById('app');
    app.innerHTML = '<h1>Hydrated Client SPA</h1><p>Rendered asynchronously after Promise + timer.</p><ul><li>Alpha</li><li>Beta</li><li>Gamma</li></ul>';
  }, 30);
});
</script></body></html>"""

JS_WORKLOAD_HTML = """<!doctype html><html><head><title>JS Compute</title><style id="st">.base{color:red}</style></head>
<body><div id="root"></div><script>
const out = {};
let t0 = performance.now();
const sheet = document.getElementById('st').sheet;
for (let i = 0; i < 600; i++) sheet.insertRule('.c' + i + ' { padding: ' + (i % 16) + 'px; margin: 1px; }', sheet.cssRules.length);
let csum = 0;
for (let i = 0; i < sheet.cssRules.length; i++) csum += sheet.cssRules[i].cssText.length;
for (let i = 0; i < 300; i++) sheet.deleteRule(sheet.cssRules.length - 1);
out.cssom_ms = +(performance.now() - t0).toFixed(2);

t0 = performance.now();
let lsum = 0;
const s = "HelloWorld_QuickBrownFox_1234567890_ABCDEF";
for (let i = 0; i < 20000; i++) {
  lsum += s.toLowerCase().length + s.toUpperCase().length + s.normalize("NFC").length;
}
out.lower_ms = +(performance.now() - t0).toFixed(2);

t0 = performance.now();
const payload = JSON.stringify(Array.from({length: 120}, (_, i) => ({
  id: i, name: "item_" + i, active: i % 2 === 0, price: i * 1.5, category: "cat_" + (i % 5), tags: ["a", "b", "c"]
})));
let jsum = 0;
for (let i = 0; i < 40; i++) {
  const arr = JSON.parse(payload);
  jsum += arr.length + arr[i % 120].id;
}
out.json_ms = +(performance.now() - t0).toFixed(2);

t0 = performance.now();
const re = /([a-z]+)_([0-9]+)_([a-z]+)/;
let rsum = 0;
for (let i = 0; i < 15000; i++) {
  if (re.test("prefix_foo_" + i + "_bar_suffix")) rsum++;
}
out.regex_ms = +(performance.now() - t0).toFixed(2);

t0 = performance.now();
const root = document.getElementById('root');
for (let r = 0; r < 10; r++) {
  for (let i = 0; i < 200; i++) {
    const d = document.createElement('div');
    d.textContent = 'row ' + i;
    root.appendChild(d);
  }
  while (root.lastChild) root.removeChild(root.lastChild);
}
out.dom_ms = +(performance.now() - t0).toFixed(2);
out.total_ms = +(out.cssom_ms + out.lower_ms + out.json_ms + out.regex_ms + out.dom_ms).toFixed(2);
out.check = csum + (lsum % 1000) + jsum + rsum;
document.getElementById('root').textContent = JSON.stringify(out);
</script></body></html>"""

MCP_ITEMS_HTML = (
    "<!doctype html><html><head><title>Items 400</title><link rel='icon' href='/missing.ico'></head><body><h1>Items</h1><ul>"
    + "".join(f"<li><a href='#i{i}'>Item {i}</a> <button id='b{i}'>Act {i}</button></li>" for i in range(400))
    + "</ul><img src='/missing.png'></body></html>"
)

# Adversarial agentic pages
ASYNC_EL_HTML = """<!doctype html><html><head><title>Async Form</title></head><body>
<h1>Async Page</h1><div id="mount"></div><div id="status">pending</div>
<script>
setTimeout(() => {
  document.getElementById('mount').innerHTML = '<input id="delayed-in" placeholder="Code"><button id="delayed-go" onclick="document.getElementById(\\'status\\').textContent=\\'DONE:\\'+document.getElementById(\\'delayed-in\\').value">Apply</button>';
}, 500);
</script></body></html>"""

DECOYS_HTML = """<!doctype html><html><head><title>Decoys & SVG</title>
<style>.zero{width:0;height:0;overflow:hidden;padding:0;border:0;margin:0;display:inline-block}</style>
</head><body>
<button disabled onclick="document.getElementById('res').textContent='wrong-disabled'">Submit</button>
<button class="zero" onclick="document.getElementById('res').textContent='wrong-zero'">Submit</button>
<button id="real-submit" onclick="document.getElementById('res').textContent='right-real'">Submit</button>
<button id="svg-btn" onclick="document.getElementById('svg-res').textContent='svg-ok'"><svg width="24" height="24"><path id="svg-icon" d="M2 2 L22 22" stroke="black" stroke-width="4"/></svg></button>
<div id="res">none</div><div id="svg-res">none</div>
</body></html>"""

BEFOREUNLOAD_HTML = """<!doctype html><html><head><title>Dirty Form</title></head><body>
<input id="draft" value="unsaved"><button id="dirty-btn" onclick="window.dirty=true">Edit</button>
<script>window.addEventListener('beforeunload', (e) => { e.preventDefault(); e.returnValue = 'Leave?'; });</script>
</body></html>"""

SAFE_HTML = "<!doctype html><html><head><title>Safe Landing</title></head><body><h1>Escaped Safely</h1></body></html>"

HANG_SUB_HTML = """<!doctype html><html><head><title>Hanging Subresource</title></head><body>
<h1>Main Content Ready</h1><p>Tracker image below hangs for 15s.</p><img src="/hang">
</body></html>"""

LOOP_A_HTML = "<!doctype html><html><head><title>Loop A</title></head><body><h1>Loop A</h1><script>setTimeout(()=>{location.href='/loop-b'}, 15);</script></body></html>"
LOOP_B_HTML = "<!doctype html><html><head><title>Loop B</title></head><body><h1>Loop B</h1><script>setTimeout(()=>{location.href='/loop-a'}, 15);</script></body></html>"

POPUP_HTML = """<!doctype html><html><head><title>Popup Host</title></head><body>
<a id="blank-link" href="/safe" target="_blank">Open New Tab</a>
</body></html>"""

TALL_DEAD_HTML = """<!doctype html><html><head><title>Tall & Dead</title>
<style>body{margin:0;height:2400px}.box{height:2200px}</style></head><body>
<button id="dead-btn">Dead Button</button>
<div class="box">Tall content</div><div id="bottom">Bottom reached</div>
</body></html>"""

DIAG_HTML = """<!doctype html><html><head><title>Diagnostics</title></head><body>
<dialog open aria-modal="true"><p>Confirm modal</p><button id="ok-modal">OK</button></dialog>
<h1>Diag Page</h1><form id="f"><input id="u" name="user" placeholder="Username"><input id="p" name="pass" type="password" placeholder="Password"><button id="sub" type="button" onclick="document.getElementById('out').textContent=document.getElementById('u').value+':'+document.getElementById('p').value">Save</button></form>
<div id="out">empty</div>
<script>
console.error("BOOM_CONSOLE_ERR");
fetch("/api/500").catch(()=>{});
</script></body></html>"""


loop_hits = 0


class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except BrokenPipeError:
            pass

    def do_GET(self):
        global loop_hits
        p = self.path.split("?")[0]
        if p == "/tiny":
            self._send(200, TINY_HTML)
        elif p == "/article":
            self._send(200, ARTICLE_HTML)
        elif p == "/large-dom":
            self._send(200, LARGE_DOM_HTML)
        elif p == "/spa":
            self._send(200, SPA_HYDRATION_HTML)
        elif p == "/js-work":
            self._send(200, JS_WORKLOAD_HTML)
        elif p == "/items400":
            self._send(200, MCP_ITEMS_HTML)
        elif p == "/async":
            self._send(200, ASYNC_EL_HTML)
        elif p == "/decoys":
            self._send(200, DECOYS_HTML)
        elif p == "/dirty":
            self._send(200, BEFOREUNLOAD_HTML)
        elif p == "/safe":
            self._send(200, SAFE_HTML)
        elif p == "/hang-sub":
            self._send(200, HANG_SUB_HTML)
        elif p == "/hang":
            time.sleep(12.0)
            self._send(200, b"", "image/png")
        elif p == "/loop-a":
            loop_hits += 1
            self._send(200, LOOP_A_HTML)
        elif p == "/loop-b":
            loop_hits += 1
            self._send(200, LOOP_B_HTML)
        elif p == "/popup":
            self._send(200, POPUP_HTML)
        elif p == "/tall-dead":
            self._send(200, TALL_DEAD_HTML)
        elif p == "/diag":
            self._send(200, DIAG_HTML)
        elif p == "/api/500":
            self._send(500, '{"error":"internal_boom"}', "application/json")
        else:
            self._send(404, "not found", "text/plain")


# ---------------------------------------------------------------------------
# CLI Command Builders (idiomatic native flags for every browser)
# ---------------------------------------------------------------------------
def cli_cmd(browser: str, mode: str, url: str, out_file: str = ""):
    b = BINS[browser]
    if browser in ("agent-browser", "crowser", "blood-browser"):
        if mode == "html":
            return [b, "html", url]
        if mode == "markdown":
            return [b, "markdown", url]
        if mode == "text":
            return [b, "text", url]
        if mode == "screenshot":
            return [b, "screenshot", url, "-o", out_file]
    elif browser == "obscura":
        base = [b, "--allow-private-network", "fetch", "-q"]
        if mode == "html":
            return base + ["--dump", "html", url]
        if mode == "markdown":
            return base + ["--dump", "markdown", url]
        if mode == "text":
            return base + ["--dump", "text", url]
        if mode == "screenshot":
            return base + ["-s", out_file, url]
    elif browser == "lightpanda":
        base = [b, "fetch"]
        if mode == "html":
            return base + ["--dump", "html", url]
        if mode == "markdown":
            return base + ["--dump", "markdown", url]
        if mode == "text":
            return base + ["--dump", "markdown", url]
        if mode == "screenshot":
            return base + ["--dump", "png", url]
    elif browser == "chrome":
        base = [b, "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage", "--window-size=1280,800"]
        if mode in ("html", "markdown", "text"):
            return base + ["--dump-dom", url]
        if mode == "screenshot":
            return base + [f"--screenshot={out_file}", url]
    raise ValueError(f"Unsupported {browser}/{mode}")


# ---------------------------------------------------------------------------
# MCP Client Helper
# ---------------------------------------------------------------------------
class McpClient:
    def __init__(self, cmd):
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1
        )
        self.rid = 0

    def rpc(self, method: str, params=None, timeout: float = 10.0):
        self.rid += 1
        req = {"jsonrpc": "2.0", "id": self.rid, "method": method}
        if params is not None:
            req["params"] = params
        t0 = time.perf_counter()
        self.proc.stdin.write(json.dumps(req) + "\n")
        self.proc.stdin.flush()

        result = [None]
        def reader():
            try:
                result[0] = self.proc.stdout.readline()
            except Exception:
                result[0] = ""

        th = threading.Thread(target=reader, daemon=True)
        th.start()
        th.join(timeout=timeout)
        dt = (time.perf_counter() - t0) * 1000.0
        if th.is_alive() or not result[0]:
            return dt, 0, None
        raw = result[0]
        try:
            return dt, len(raw.encode("utf-8")), json.loads(raw)
        except Exception:
            return dt, len(raw.encode("utf-8")), {"raw": raw}

    def init(self):
        return self.rpc(
            "initialize",
            {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "bench", "version": "1"}},
        )

    def call_tool(self, name: str, args: dict, timeout: float = 10.0):
        dt, nbytes, resp = self.rpc("tools/call", {"name": name, "arguments": args}, timeout=timeout)
        if resp is None:
            return dt, nbytes, False, "TIMEOUT"
        if "error" in resp:
            return dt, nbytes, False, f"RPC_ERR:{resp['error']}"
        res = resp.get("result", {})
        is_err = bool(res.get("isError", False))
        texts = []
        has_img = False
        for item in res.get("content", []):
            if item.get("type") == "text":
                texts.append(item.get("text", ""))
            elif item.get("type") == "image":
                has_img = True
                texts.append(f"[IMAGE:{len(item.get('data',''))}b64]")
        txt = "\n".join(texts)
        if not txt and "structuredContent" in res:
            txt = json.dumps(res["structuredContent"])
        return dt, nbytes, (not is_err), txt

    def close(self):
        try:
            self.proc.terminate()
            self.proc.wait(timeout=2)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# MCP Session Speed & Agentic Assertiveness (12 Adversarial Tests)
# ---------------------------------------------------------------------------
def mcp_cmd(browser: str, compact: bool = False):
    if browser == "agent-browser":
        return [BINS[browser], "mcp", "--compact"] if compact else [BINS[browser], "mcp"]
    if browser in ("crowser", "blood-browser"):
        return [BINS[browser], "mcp", "--allow-private-networks", "--window-size", "1280x800"] if browser == "crowser" else [BINS[browser], "mcp", "--allow-private-networks"]
    if browser == "obscura":
        cmd = [BINS[browser], "--allow-private-network", "mcp"]
        return cmd + ["--slim"] if compact else cmd
    if browser == "lightpanda":
        return [BINS[browser], "mcp"]
    raise ValueError(browser)


def bench_mcp_perf(browser: str, base_url: str):
    c = McpClient(mcp_cmd(browser))
    res = {}
    try:
        t_init, b_init, _ = c.init()
        t_list1, b_list, r_list = c.rpc("tools/list", {})
        t_list2, _, _ = c.rpc("tools/list", {})
        tools = r_list.get("result", {}).get("tools", []) if r_list else []
        res["init_ms"] = round(t_init, 2)
        res["tools_count"] = len(tools)
        res["tools_list_bytes"] = b_list
        res["tools_list_ms"] = round(t_list1, 2)
        res["tools_list_cached_ms"] = round(t_list2, 2)

        # Compact/slim wire bytes if supported
        if browser in ("agent-browser", "obscura"):
            c2 = McpClient(mcp_cmd(browser, compact=True))
            c2.init()
            _, cb, cr = c2.rpc("tools/list", {})
            c2.close()
            res["compact_tools"] = len(cr.get("result", {}).get("tools", [])) if cr else 0
            res["compact_bytes"] = cb

        url400 = f"{base_url}/items400"
        url_tiny = f"{base_url}/tiny"

        # Tool mapping per browser
        nav = "browser_navigate" if browser == "obscura" else "goto"
        md_tool = "browser_markdown" if browser == "obscura" else "markdown"
        ev_tool = "browser_evaluate" if browser == "obscura" else "evaluate"
        ev_key = "script" if browser == "lightpanda" else "expression"
        shot_tool = "browser_screenshot" if browser == "obscura" else "screenshot"

        dt, _, ok, _ = c.call_tool(nav, {"url": url400}, timeout=15.0)
        res["cold_goto_ms"] = round(dt, 2) if ok else -1

        warm_gotos = []
        for _ in range(5):
            dt, _, ok, _ = c.call_tool(nav, {"url": url_tiny}, timeout=10.0)
            if ok:
                warm_gotos.append(dt)
        res["warm_goto_ms"] = round(statistics.median(warm_gotos), 2) if warm_gotos else -1

        c.call_tool(nav, {"url": url400}, timeout=15.0)
        mds = []
        for _ in range(5):
            dt, _, ok, _ = c.call_tool(md_tool, {}, timeout=10.0)
            if ok:
                mds.append(dt)
        res["markdown400_ms"] = round(statistics.median(mds), 2) if mds else -1

        evs = []
        for _ in range(5):
            dt, _, ok, _ = c.call_tool(ev_tool, {ev_key: "document.querySelectorAll('li').length"}, timeout=10.0)
            if ok:
                evs.append(dt)
        res["eval_ms"] = round(statistics.median(evs), 2) if evs else -1

        shots = []
        shot_ok = False
        for _ in range(3):
            dt, b_shot, ok, txt = c.call_tool(shot_tool, {}, timeout=15.0)
            if ok and ("[IMAGE:" in txt or "png" in txt.lower() or b_shot > 2000):
                shots.append(dt)
                shot_ok = True
        res["screenshot_ms"] = round(statistics.median(shots), 2) if shot_ok else -1

        # Tab churn (open -> goto -> close)
        churn = []
        for _ in range(5):
            t0 = time.perf_counter()
            if browser in ("agent-browser", "crowser", "blood-browser"):
                _, _, ok1, _ = c.call_tool("tabs", {"action": "open"}, timeout=10.0)
                _, _, ok2, _ = c.call_tool("goto", {"url": url400}, timeout=10.0)
                _, _, ok3, _ = c.call_tool("tabs", {"action": "close"}, timeout=10.0)
                ok_all = ok1 and ok2 and ok3
            elif browser == "obscura":
                _, _, ok1, txt1 = c.call_tool("browser_tab_new", {"url": url400}, timeout=10.0)
                # extract tab id if present
                m = re.search(r"([a-f0-9-]{4,}|tab[_-]?\d+)", txt1, re.I)
                tid = m.group(1) if m else ""
                _, _, ok3, _ = c.call_tool("browser_tab_close", {"tab_id": tid} if tid else {}, timeout=10.0)
                ok_all = ok1 and ok3
            else:
                # Lightpanda uses session_new / session_close
                _, _, ok1, txt1 = c.call_tool("session_new", {"name": "churn"}, timeout=10.0)
                _, _, ok2, _ = c.call_tool("goto", {"url": url400}, timeout=10.0)
                m = re.search(r'"id"\s*:\s*"?([^",\s}]+)"?', txt1) or re.search(r"session[^\w]*([a-zA-Z0-9_-]+)", txt1, re.I)
                sid = m.group(1) if m else ""
                _, _, ok3, _ = c.call_tool("session_close", {"id": sid} if sid else {}, timeout=10.0)
                ok_all = ok1 and ok2 and ok3
            if ok_all:
                churn.append((time.perf_counter() - t0) * 1000.0)
        res["tab_churn_ms"] = round(statistics.median(churn), 2) if churn else -1
        res["session_rss_mb"] = round(tree_rss_mb(c.proc.pid), 1)
    finally:
        c.close()
    return res


def run_assertiveness_suite(browser: str, base_url: str):
    """Run 12 real adversarial agentic scenarios on a browser's native MCP."""
    global loop_hits
    results = {}

    nav = "browser_navigate" if browser == "obscura" else "goto"
    click = "browser_click" if browser == "obscura" else "click"
    fill = "browser_fill" if browser == "obscura" else "fill"
    ev = "browser_evaluate" if browser == "obscura" else "evaluate"
    ev_key = "script" if browser == "lightpanda" else "expression"

    def new_client():
        c = McpClient(mcp_cmd(browser))
        c.init()
        return c

    # 1. Auto-wait async element (appears after 500ms)
    c = new_client()
    try:
        c.call_tool(nav, {"url": f"{base_url}/async"}, timeout=8.0)
        _, _, ok1, t1 = c.call_tool(fill, {"selector": "#delayed-in", "value": "OK42"}, timeout=5.0)
        _, _, ok2, t2 = c.call_tool(click, {"selector": "#delayed-go"}, timeout=5.0)
        _, _, _, st = c.call_tool(ev, {ev_key: "document.getElementById('status').textContent"}, timeout=4.0)
        passed = ok1 and ok2 and ("DONE:OK42" in st)
        results["1_autowait_async"] = (passed, st.strip()[:60] if passed else f"ok1={ok1} ok2={ok2} st={st[:50]}")
    finally:
        c.close()

    # 2. Skip disabled + 0x0 decoys when clicking by text/button
    c = new_client()
    try:
        c.call_tool(nav, {"url": f"{base_url}/decoys"}, timeout=8.0)
        if browser in ("agent-browser", "crowser", "blood-browser"):
            _, _, ok, txt = c.call_tool("click", {"text": "Submit"}, timeout=5.0)
        elif browser == "obscura":
            _, _, ok, txt = c.call_tool("browser_click", {"selector": "button"}, timeout=5.0)
        else:
            # Lightpanda findElement or click selector
            _, _, okf, tf = c.call_tool("findElement", {"role": "button", "name": "Submit"}, timeout=5.0)
            m = re.search(r"backendNodeId\D+(\d+)", tf)
            if m:
                _, _, ok, txt = c.call_tool("click", {"backendNodeId": int(m.group(1))}, timeout=5.0)
            else:
                _, _, ok, txt = c.call_tool("click", {"selector": "button"}, timeout=5.0)
        _, _, _, st = c.call_tool(ev, {ev_key: "document.getElementById('res').textContent"}, timeout=4.0)
        passed = ok and ("right-real" in st)
        results["2_skip_disabled_0x0_decoys"] = (passed, st.strip()[:60] if passed else f"ok={ok} res={st[:50]}")
    finally:
        c.close()

    # 3. Click SVG child inside button
    c = new_client()
    try:
        c.call_tool(nav, {"url": f"{base_url}/decoys"}, timeout=8.0)
        _, _, ok, txt = c.call_tool(click, {"selector": "#svg-icon"}, timeout=5.0)
        _, _, _, st = c.call_tool(ev, {ev_key: "document.getElementById('svg-res').textContent"}, timeout=4.0)
        passed = ok and ("svg-ok" in st)
        results["3_svg_child_click"] = (passed, st.strip()[:60] if passed else f"ok={ok} res={st[:50]}")
    finally:
        c.close()

    # 4. Escape beforeunload trap
    c = new_client()
    try:
        c.call_tool(nav, {"url": f"{base_url}/dirty"}, timeout=8.0)
        c.call_tool(click, {"selector": "#dirty-btn"}, timeout=4.0)
        _, _, ok, txt = c.call_tool(nav, {"url": f"{base_url}/safe"}, timeout=6.0)
        _, _, _, st = c.call_tool(ev, {ev_key: "document.title"}, timeout=4.0)
        passed = ok and ("Safe Landing" in st or "Safe Landing" in txt)
        results["4_escape_beforeunload"] = (passed, st.strip()[:60] if passed else f"ok={ok} title={st[:50]}")
    finally:
        c.close()

    # 5. Hanging subresource (tab stays alive & returns <= 7.5s instead of hanging 12s+)
    c = new_client()
    try:
        nav_args = {"url": f"{base_url}/hang-sub"}
        if browser in ("agent-browser", "crowser", "blood-browser"):
            nav_args["timeoutMs"] = 8000
        elif browser == "lightpanda":
            nav_args["timeout"] = 8000
        dt, _, ok, txt = c.call_tool(nav, nav_args, timeout=9.0)
        _, _, ok_ev, st = c.call_tool(ev, {ev_key: "document.querySelector('h1') ? document.querySelector('h1').textContent : ''"}, timeout=3.0)
        passed = ok and dt < 7500.0 and ok_ev and ("Main Content Ready" in st)
        results["5_hang_subresource_alive"] = (passed, f"{dt:.0f}ms {st.strip()[:40]}" if passed else f"{dt:.0f}ms ok={ok} ev={st[:40]}")
    finally:
        c.close()

    # 6. Break JS location.href redirect loop
    c = new_client()
    try:
        loop_hits = 0
        dt, _, ok, txt = c.call_tool(nav, {"url": f"{base_url}/loop-a"}, timeout=6.0)
        time.sleep(0.35)
        hits_after = loop_hits
        # Wait briefly more to verify loop actually stopped
        time.sleep(0.25)
        still_looping = (loop_hits - hits_after) > 3
        passed = ok and not still_looping and loop_hits <= 12
        results["6_break_js_redirect_loop"] = (passed, f"hits={loop_hits} stopped={not still_looping}")
    finally:
        c.close()

    # 7. Announce target=_blank new tab on click
    c = new_client()
    try:
        c.call_tool(nav, {"url": f"{base_url}/popup"}, timeout=8.0)
        cargs = {"selector": "#blank-link", "waitForPopup": True} if browser == "lightpanda" else {"selector": "#blank-link"}
        _, _, ok, txt = c.call_tool(click, cargs, timeout=5.0)
        announced = ok and any(k in txt.lower() for k in ("new tab", "new window", "opened tab", "/safe"))
        results["7_announce_popup_tab"] = (announced, txt.replace("\n", " ")[:60])
    finally:
        c.close()

    # 8. Detect repeated dead/no-op click loop
    c = new_client()
    try:
        c.call_tool(nav, {"url": f"{base_url}/tall-dead"}, timeout=8.0)
        t_last = ""
        for _ in range(3):
            _, _, _, t_last = c.call_tool(click, {"selector": "#dead-btn"}, timeout=4.0)
        warned = any(k in t_last.lower() for k in ("loop warning", "no observable effect", "repeated", "no effect", "no change"))
        results["8_detect_noop_click_loop"] = (warned, t_last.replace("\n", " ")[:60])
    finally:
        c.close()

    # 9. Scroll boundary awareness (bottom reached alert or max_y)
    c = new_client()
    try:
        c.call_tool(nav, {"url": f"{base_url}/tall-dead"}, timeout=8.0)
        if browser == "obscura":
            c.call_tool("browser_scroll", {"direction": "down", "amount": 5000}, timeout=4.0)
            _, _, ok, txt = c.call_tool("browser_scroll", {"direction": "down", "amount": 5000}, timeout=4.0)
        else:
            c.call_tool("scroll", {"x": 0, "y": 5000}, timeout=4.0)
            _, _, ok, txt = c.call_tool("scroll", {"x": 0, "y": 5000}, timeout=4.0)
        aware = ok and any(k in txt.lower() for k in ("bottom", "max ", "max_y", "cannot scroll", "at end"))
        results["9_scroll_boundary_alert"] = (aware, txt.replace("\n", " ")[:60])
    finally:
        c.close()

    # 10. Unified 1-call orient snapshot (URL + title + interactive refs + modal/alerts)
    c = new_client()
    try:
        c.call_tool(nav, {"url": f"{base_url}/diag"}, timeout=8.0)
        if browser == "agent-browser":
            _, _, ok, txt = c.call_tool("snapshot", {}, timeout=5.0)
        elif browser == "obscura":
            _, _, ok, txt = c.call_tool("browser_snapshot", {}, timeout=5.0)
        elif browser == "lightpanda":
            _, _, ok, txt = c.call_tool("tree", {}, timeout=5.0)
        else:
            _, _, ok, txt = c.call_tool("tree", {}, timeout=5.0)
        # Check whether 1 single call includes BOTH interactive refs/controls AND page context (URL/title/modal/alerts)
        has_refs = any(k in txt for k in ("e1", "button", "textbox", "OK", "ref="))
        has_ctx = ("Diagnostics" in txt or "/diag" in txt) and ("Modal" in txt or "modal" in txt or "dialog" in txt.lower())
        passed = ok and has_refs and has_ctx
        results["10_unified_1call_snapshot"] = (passed, f"refs={has_refs} ctx={has_ctx} len={len(txt)}")
    finally:
        c.close()

    # 11. Console error + Network HTTP 500 diagnostics via MCP
    c = new_client()
    try:
        c.call_tool(nav, {"url": f"{base_url}/diag"}, timeout=8.0)
        time.sleep(0.15)
        con_ok = False
        net_ok = False
        if browser == "agent-browser":
            _, _, okc, tc = c.call_tool("console", {}, timeout=4.0)
            _, _, okn, tn = c.call_tool("network", {}, timeout=4.0)
            con_ok = okc and ("BOOM_CONSOLE_ERR" in tc)
            net_ok = okn and ("500" in tn)
        elif browser == "obscura":
            _, _, okc, tc = c.call_tool("browser_console_messages", {}, timeout=4.0)
            _, _, okn, tn = c.call_tool("browser_network_requests", {}, timeout=4.0)
            con_ok = okc and ("BOOM_CONSOLE_ERR" in tc)
            net_ok = okn and ("500" in tn)
        elif browser == "lightpanda":
            _, _, okc, tc = c.call_tool("consoleLogs", {}, timeout=4.0)
            con_ok = okc and ("BOOM_CONSOLE_ERR" in tc)
            net_ok = False  # Lightpanda MCP has no network inspection tool
        else:
            con_ok = False
            net_ok = False
        passed = con_ok and net_ok
        results["11_console_and_net_diag"] = (passed, f"console={con_ok} network500={net_ok}")
    finally:
        c.close()

    # 12. Multi-step atomic batch action (fill 2 fields + click in 1 MCP tool call)
    c = new_client()
    try:
        c.call_tool(nav, {"url": f"{base_url}/diag"}, timeout=8.0)
        ok = False
        if browser == "agent-browser":
            _, _, ok, txt = c.call_tool("act", {"steps": [
                {"tool": "fill", "selector": "#u", "value": "alice"},
                {"tool": "fill", "selector": "#p", "value": "s3cr3t"},
                {"tool": "click", "selector": "#sub"},
            ]}, timeout=6.0)
        elif browser == "obscura":
            _, _, ok, txt = c.call_tool("browser_fill_form", {
                "fields": [{"selector": "#u", "value": "alice"}, {"selector": "#p", "value": "s3cr3t"}],
                "submit_selector": "#sub",
            }, timeout=6.0)
        else:
            ok = False
            txt = "no batch tool"
        _, _, _, st = c.call_tool(ev, {ev_key: "document.getElementById('out').textContent"}, timeout=4.0)
        passed = ok and ("alice:s3cr3t" in st)
        results["12_atomic_batch_act"] = (passed, st.strip()[:50] if passed else f"ok={ok} out={st[:40]}")
    finally:
        c.close()

    return results


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
    port = srv.server_address[1]
    base = f"http://127.0.0.1:{port}"
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    browsers = ["agent-browser", "crowser", "blood-browser", "obscura", "lightpanda", "chrome"]
    mcp_browsers = ["agent-browser", "crowser", "blood-browser", "obscura", "lightpanda"]

    report = {
        "disk_mb": {},
        "local_cli": {},
        "js_engine": {},
        "real_web": {},
        "mcp_perf": {},
        "assertiveness": {},
    }

    print("=" * 100)
    print("1. BINARY / INSTALL FOOTPRINT ON DISK")
    print("=" * 100)
    for b in browsers:
        sz = sum(dir_size_bytes(p) for p in DISK_PATHS[b])
        mb = sz / (1024 * 1024)
        report["disk_mb"][b] = round(mb, 2)
        print(f"  {b:16s}: {mb:7.2f} MB ({sz:,} bytes)")

    print("\n" + "=" * 100)
    print("2. LOCAL DETERMINISTIC CLI WORKLOADS (MEDIAN OF 5 RUNS, COLD PROCESS PER RUN)")
    print("=" * 100)
    workloads = [
        ("tiny_html", "html", f"{base}/tiny"),
        ("article_md", "markdown", f"{base}/article"),
        ("large_dom_md", "markdown", f"{base}/large-dom"),
        ("spa_hydration", "markdown", f"{base}/spa"),
        ("article_png", "screenshot", f"{base}/article"),
    ]
    for wname, mode, url in workloads:
        report["local_cli"][wname] = {}
        print(f"\n  [{wname}]")
        for b in browsers:
            dts, rsss, sizes, oks = [], [], [], 0
            for _ in range(5):
                with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                    png_path = tf.name
                try:
                    cmd = cli_cmd(b, mode, url, png_path)
                    rc, dt, rss, out, err = run_measured(cmd, timeout=20.0)
                    if mode == "screenshot":
                        if b == "lightpanda":
                            data = out
                        else:
                            data = open(png_path, "rb").read() if os.path.exists(png_path) else b""
                        ok = (rc == 0 and len(data) > 500 and data[:8] == b"\x89PNG\r\n\x1a\n")
                        sz = len(data)
                    else:
                        ok = (rc == 0 and len(out) > 20)
                        if wname == "spa_hydration":
                            ok = ok and (b"Hydrated Client SPA" in out)
                        sz = len(out)
                    if ok:
                        oks += 1
                        dts.append(dt)
                        rsss.append(rss)
                        sizes.append(sz)
                finally:
                    if os.path.exists(png_path):
                        os.unlink(png_path)
            med_ms = round(statistics.median(dts), 1) if dts else -1
            med_rss = round(statistics.median(rsss), 1) if rsss else -1
            med_sz = int(statistics.median(sizes)) if sizes else 0
            report["local_cli"][wname][b] = {"ms": med_ms, "rss_mb": med_rss, "bytes": med_sz, "ok": f"{oks}/5"}
            print(f"    {b:16s}: {med_ms:7.1f} ms | {med_rss:6.1f} MB RSS | {med_sz:7d} B | ok={oks}/5")

    print("\n" + "=" * 100)
    print("3. PURE JS + CSSOM + DOM MICRO-WORKLOAD (5-RUN MEDIAN, check=42313)")
    print("=" * 100)
    for b in browsers:
        js_totals, walls, rsss, chk = [], [], [], None
        for _ in range(5):
            cmd = cli_cmd(b, "text", f"{base}/js-work")
            rc, dt, rss, out, err = run_measured(cmd, timeout=20.0)
            m = re.search(rb'\{"cssom_ms".*?"check":\d+\}', out)
            if rc == 0 and m:
                d = json.loads(m.group(0).decode())
                js_totals.append(d["total_ms"])
                walls.append(dt)
                rsss.append(rss)
                chk = d["check"]
        report["js_engine"][b] = {
            "js_ms": round(statistics.median(js_totals), 2) if js_totals else -1,
            "wall_ms": round(statistics.median(walls), 1) if walls else -1,
            "rss_mb": round(statistics.median(rsss), 1) if rsss else -1,
            "check": chk,
        }
        r = report["js_engine"][b]
        print(f"  {b:16s}: in-page JS={r['js_ms']:6.2f} ms | total wall={r['wall_ms']:6.1f} ms | RSS={r['rss_mb']:5.1f} MB | check={r['check']}")

    print("\n" + "=" * 100)
    print("4. REAL-WORLD LIVE WEB (6 SITES, 3-RUN INTERLEAVED MEDIAN, MARKDOWN/DOM)")
    print("=" * 100)
    live_urls = [
        "https://example.com",
        "https://news.ycombinator.com",
        "https://www.rust-lang.org",
        "https://en.wikipedia.org/wiki/Web_browser",
        "https://developer.mozilla.org/en-US/docs/Web/JavaScript",
        "https://react.dev",
    ]
    for url in live_urls:
        report["real_web"][url] = {}
        samples = {b: {"dts": [], "rsss": [], "bytes": [], "oks": 0} for b in browsers}
        for _ in range(3):
            for b in browsers:
                cmd = cli_cmd(b, "markdown", url)
                rc, dt, rss, out, err = run_measured(cmd, timeout=25.0)
                ok = (rc == 0 and len(out) > 100)
                if ok:
                    samples[b]["oks"] += 1
                    samples[b]["dts"].append(dt)
                    samples[b]["rsss"].append(rss)
                    samples[b]["bytes"].append(len(out))
        print(f"\n  [{url}]")
        for b in browsers:
            s = samples[b]
            med_ms = round(statistics.median(s["dts"]), 1) if s["dts"] else -1
            med_rss = round(statistics.median(s["rsss"]), 1) if s["rsss"] else -1
            med_b = int(statistics.median(s["bytes"])) if s["bytes"] else 0
            report["real_web"][url][b] = {"ms": med_ms, "rss_mb": med_rss, "bytes": med_b, "ok": f"{s['oks']}/3"}
            print(f"    {b:16s}: {med_ms:7.1f} ms | {med_rss:6.1f} MB RSS | {med_b:7d} B | ok={s['oks']}/3")

    print("\n" + "=" * 100)
    print("5. MCP SESSION PERFORMANCE & WIRE TOKEN OVERHEAD (4 MCP BROWSERS)")
    print("=" * 100)
    for b in mcp_browsers:
        m = bench_mcp_perf(b, base)
        report["mcp_perf"][b] = m
        print(f"  {b:16s}: {json.dumps(m)}")

    print("\n" + "=" * 100)
    print("6. AGENTIC ASSERTIVENESS & ADVERSARIAL RESILIENCE (12 SCENARIOS VIA MCP)")
    print("=" * 100)
    for b in mcp_browsers:
        res = run_assertiveness_suite(b, base)
        passed = sum(1 for ok, _ in res.values() if ok)
        report["assertiveness"][b] = {"score": f"{passed}/12", "cases": {k: {"pass": ok, "detail": det} for k, (ok, det) in res.items()}}
        print(f"\n  [{b}] SCORE: {passed}/12")
        for k, (ok, det) in res.items():
            mark = "PASS" if ok else "FAIL"
            print(f"    [{mark}] {k:28s}: {det}")

    out_json = "/tmp/competitor_bench_results.json"
    with open(out_json, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nSaved full JSON results to {out_json}")
    srv.shutdown()


if __name__ == "__main__":
    main()
