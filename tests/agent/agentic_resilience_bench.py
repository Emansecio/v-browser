#!/usr/bin/env python3
"""Adversarial agentic navigation & anti-loop benchmark.
Tests 14 real-world traps where LLM agents get stuck, loop, or mis-click,
comparing stock blood-browser vs agent-browser."""

import http.server
import json
import re
import socketserver
import subprocess
import sys
import threading
import time

HTML_FIXTURES = {
    "/beforeunload": """<!doctype html><html><head><title>Dirty Form</title></head><body>
      <h1>Unsaved Form</h1>
      <input id="note" type="text" placeholder="Write note">
      <script>
        window.addEventListener('beforeunload', (e) => { e.preventDefault(); e.returnValue = 'Leave?'; });
      </script>
    </body></html>""",
    "/safe": """<!doctype html><html><head><title>Safe Landing</title></head><body>
      <h1>Arrived Safely</h1>
      <p id="ok">escaped-beforeunload</p>
    </body></html>""",
    "/hang-subresource": """<!doctype html><html><head><title>Hanging Tracker</title></head><body>
      <h1>Article Ready</h1>
      <button id="act" onclick="document.getElementById('out').textContent='alive'">Click Me</button>
      <div id="out">waiting</div>
      <img src="/hang-forever.png" width="1" height="1">
    </body></html>""",
    "/loop-a": """<!doctype html><html><head><title>Loop A</title></head><body>
      <h1>Loop A</h1>
      <script>location.href = '/loop-b';</script>
    </body></html>""",
    "/loop-b": """<!doctype html><html><head><title>Loop B</title></head><body>
      <h1>Loop B</h1>
      <script>location.href = '/loop-a';</script>
    </body></html>""",
    "/meta-a": """<!doctype html><html><head><title>Meta A</title>
      <meta http-equiv="refresh" content="0;url=/meta-b"></head><body><h1>Meta A</h1></body></html>""",
    "/meta-b": """<!doctype html><html><head><title>Meta B</title>
      <meta http-equiv="refresh" content="0;url=/meta-a"></head><body><h1>Meta B</h1></body></html>""",
    "/popups": """<!doctype html><html><head><title>Popup Host</title></head><body>
      <a id="blank-link" href="/popup-dest" target="_blank">Open Blank</a>
      <button id="win-open" onclick="window.open('/popup-dest', '_blank')">Open Script</button>
    </body></html>""",
    "/popup-dest": """<!doctype html><html><head><title>Popup Destination</title></head><body>
      <h1>Opened In New Tab</h1>
    </body></html>""",
    "/tall": """<!doctype html><html><head><title>Tall Scroll Page</title>
      <style>body { margin: 0; } .spacer { height: 2400px; background: #eee; }</style>
    </head><body>
      <h1>Top</h1>
      <div class="spacer"></div>
      <button id="dead" type="button">Dead Button</button>
      <p>Bottom</p>
    </body></html>""",
    "/form-label": """<!doctype html><html><head><title>Label & Values</title></head><body>
      <label for="email">Email Address</label>
      <input id="email" type="email" placeholder="you@example.com">
      <label for="pw">Secret Pass</label>
      <input id="pw" type="password" placeholder="Password">
      <button id="go" onclick="document.getElementById('out').textContent = document.getElementById('email').value + '|' + document.getElementById('pw').value">Submit</button>
      <div id="out">empty</div>
    </body></html>""",
    "/pick-and-svg": """<!doctype html><html><head><title>Smart Pick & SVG</title>
      <style>
        #zero { width: 0; height: 0; padding: 0; border: 0; overflow: hidden; display: inline-block; }
        #wrap { position: relative; width: 120px; height: 40px; }
        #svgbtn { position: absolute; left: 0; top: 0; width: 120px; height: 40px; }
        #overlay { position: absolute; left: 0; top: 0; width: 120px; height: 40px; background: rgba(0,0,0,0.01); }
      </style></head><body>
      <button id="dis" disabled onclick="document.getElementById('out').textContent='wrong-disabled'">Submit</button>
      <button id="zero" onclick="document.getElementById('out').textContent='wrong-zero'">Submit</button>
      <button id="real" onclick="document.getElementById('out').textContent='right-real'">Submit</button>
      <div id="wrap">
        <button id="svgbtn" onclick="document.getElementById('svgout').textContent='svg-clicked'">
          <svg width="20" height="20"><rect id="ico" width="20" height="20"/></svg>
        </button>
        <div id="overlay"></div>
      </div>
      <div id="out">none</div>
      <div id="svgout">none</div>
    </body></html>""",
    "/act-late": """<!doctype html><html><head><title>Late SPA Button</title></head><body>
      <h1>Late Mount</h1>
      <input id="step1" type="text">
      <div id="slot"></div>
      <div id="out">idle</div>
      <script>
        setTimeout(() => {
          document.getElementById('slot').innerHTML =
            '<button id="late-btn" onclick="document.getElementById(\\'out\\').textContent=\\'late-ok\\'">Go Late</button>';
        }, 3500);
      </script>
    </body></html>""",
    "/modal-errors": """<!doctype html><html><head><title>Modal & Alerts</title></head><body>
      <h1>Behind Modal</h1>
      <dialog open aria-label="Cookie Consent Dialog"><p>Accept cookies to continue</p><button id="ok">Accept</button></dialog>
      <script>
        fetch('/broken-api-404').catch(() => {});
        setTimeout(() => { throw new Error('boom-runtime-err'); }, 10);
      </script>
    </body></html>""",
}


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


HIT_COUNTS = {}
HIT_LOCK = threading.Lock()


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        with HIT_LOCK:
            HIT_COUNTS[self.path] = HIT_COUNTS.get(self.path, 0) + 1
        if self.path == "/hang-forever.png":
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", "1024")
            self.end_headers()
            try:
                time.sleep(30)
            except Exception:
                pass
            return
        body = HTML_FIXTURES.get(self.path)
        if body is None:
            self.send_response(404)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"not found")
            return
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        pass


class McpClient:
    def __init__(self, binary, extra_args=None):
        cmd = [binary, "mcp"] + (extra_args or [])
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self.seq = 0
        self.init()

    def rpc(self, method, params=None):
        self.seq += 1
        msg = {"jsonrpc": "2.0", "id": self.seq, "method": method, "params": params or {}}
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            err = self.proc.stderr.read()
            raise RuntimeError(f"EOF from MCP server: {err}")
        return json.loads(line)

    def init(self):
        return self.rpc(
            "initialize",
            {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "resilience-bench", "version": "1.0"},
            },
        )

    def call(self, name, args=None):
        t0 = time.perf_counter()
        res = self.rpc("tools/call", {"name": name, "arguments": args or {}})
        dt = (time.perf_counter() - t0) * 1000
        if "error" in res:
            return True, f"JSON-RPC error: {res['error']}", dt
        result = res.get("result", {})
        text = "\n".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
        return bool(result.get("isError", False)), text, dt

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=3)
        except Exception:
            self.proc.kill()


def run_suite(binary, base_url):
    results = []

    def record(name, ok, detail, ms):
        results.append((name, ok, detail, ms))

    def fresh_client():
        return McpClient(binary, ["--allow-private-networks"])

    # 1. beforeunload trap (with user click activation)
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        c.call("goto", {"url": f"{base_url}/beforeunload"})
        c.call("click", {"selector": "#note"})
        c.call("fill", {"selector": "#note", "value": "unsaved work"})
        err, txt, _ = c.call("goto", {"url": f"{base_url}/safe"})
        err2, md, _ = c.call("markdown", {})
        ok = (not err) and (not err2) and ("escaped-beforeunload" in md)
        record("1. Escape beforeunload trap after click+fill", ok, txt.strip()[:90], (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 2. Hanging subresource keeps tab alive
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        err, txt, _ = c.call("goto", {"url": f"{base_url}/hang-subresource", "timeoutMs": 3500})
        err2, clk, _ = c.call("click", {"selector": "#act"})
        err3, md, _ = c.call("markdown", {})
        ok = (not err) and (not err2) and ("alive" in md)
        record("2. Hanging subresource (tab stays alive)", ok, txt.strip()[:90], (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 3. Client-side JS redirect loop breaker (verify loop stops and does not keep bouncing)
    c = fresh_client()
    try:
        with HIT_LOCK:
            HIT_COUNTS["/loop-a"] = 0
            HIT_COUNTS["/loop-b"] = 0
        t0 = time.perf_counter()
        err, txt, dt = c.call("goto", {"url": f"{base_url}/loop-a", "timeoutMs": 4000})
        err_w, wtxt, _ = c.call("wait", {"ms": 250})
        with HIT_LOCK:
            total_hits = HIT_COUNTS.get("/loop-a", 0) + HIT_COUNTS.get("/loop-b", 0)
        combined = f"{txt}\n{wtxt}"
        ok = (not err) and (not err_w) and (dt < 3500) and (total_hits <= 6) and ("redirect loop" in combined.lower())
        record("3. Break JS location.href redirect loop", ok, f"hits={total_hits} | {wtxt.replace(chr(10), ' ')[:75]}", (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 4. Meta refresh redirect loop breaker
    c = fresh_client()
    try:
        with HIT_LOCK:
            HIT_COUNTS["/meta-a"] = 0
            HIT_COUNTS["/meta-b"] = 0
        t0 = time.perf_counter()
        err, txt, dt = c.call("goto", {"url": f"{base_url}/meta-a", "timeoutMs": 4000})
        err_w, wtxt, _ = c.call("wait", {"ms": 250})
        with HIT_LOCK:
            total_hits = HIT_COUNTS.get("/meta-a", 0) + HIT_COUNTS.get("/meta-b", 0)
        combined = f"{txt}\n{wtxt}"
        ok = (not err) and (not err_w) and (dt < 3500) and (total_hits <= 6) and ("redirect loop" in combined.lower())
        record("4. Break <meta refresh> redirect loop", ok, f"hits={total_hits} | {wtxt.replace(chr(10), ' ')[:75]}", (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 5. target="_blank" popup visibility
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        c.call("goto", {"url": f"{base_url}/popups"})
        err, txt, _ = c.call("click", {"selector": "#blank-link"})
        ok = (not err) and ("New tab opened:" in txt)
        record("5. Announce target=_blank new tab", ok, txt.strip()[:95], (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 6. window.open() popup visibility
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        c.call("goto", {"url": f"{base_url}/popups"})
        err, txt, _ = c.call("click", {"selector": "#win-open"})
        ok = (not err) and ("New tab opened:" in txt)
        record("6. Announce window.open() new tab", ok, txt.strip()[:95], (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 7. Scroll directions + bottom boundary feedback
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        c.call("goto", {"url": f"{base_url}/tall"})
        err1, t1, _ = c.call("scroll", {"direction": "bottom"})
        err2, t2, _ = c.call("scroll", {"direction": "down"})
        err3, t3, _ = c.call("scroll", {"direction": "up"})
        m2 = re.search(r"y=(\d+)", t2)
        m3 = re.search(r"y=(\d+)", t3)
        y2 = int(m2.group(1)) if m2 else -1
        y3 = int(m3.group(1)) if m3 else -1
        ok = (not err1) and (not err2) and (not err3) and ("already at page bottom" in t2) and (y2 > 0) and (y3 < y2)
        record("7. Scroll direction + bottom boundary alert", ok, f"{t2.strip()[:60]} | up->{y3}", (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 8. Repeated no-op click loop warning
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        c.call("goto", {"url": f"{base_url}/tall"})
        c.call("click", {"selector": "#dead"})
        err, txt, _ = c.call("click", {"selector": "#dead"})
        ok = (not err) and ("Loop warning:" in txt)
        record("8. Detect repeated no-op click loop", ok, txt.strip()[:95], (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 9. Bare e-ref in selector auto-promotion
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        c.call("goto", {"url": f"{base_url}/form-label"})
        _, els, _ = c.call("elements", {})
        m = re.search(r"(e\d+)\s+button\s+\"Submit\"", els)
        ref = m.group(1) if m else "e999"
        err, txt, _ = c.call("click", {"selector": ref})
        ok = (not err) and ("Clicked" in txt)
        record("9. Auto-promote selector='eN' to ref", ok, f"ref={ref} -> {txt.strip()[:60]}", (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 10. Fill via <label for>, text->value alias, and live values + password masking
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        c.call("goto", {"url": f"{base_url}/form-label"})
        err1, _, _ = c.call("fill", {"selector": "label[for=email]", "text": "agent@fast.dev"})
        err2, _, _ = c.call("fill", {"selector": "#pw", "value": "topsecret123"})
        err3, els, _ = c.call("elements", {})
        ok = (
            (not err1)
            and (not err2)
            and (not err3)
            and ('value="agent@fast.dev"' in els)
            and ('value="[filled]"' in els)
            and ("topsecret123" not in els)
        )
        record("10. Fill via <label>+text alias & live masked values", ok, "ok" if ok else els[:90], (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 11. Smart pick skips disabled & 0x0 + SVG child click climbs to button
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        c.call("goto", {"url": f"{base_url}/pick-and-svg"})
        err1, _, _ = c.call("click", {"text": "Submit"})
        err2, _, _ = c.call("click", {"selector": "#ico"})
        _, md, _ = c.call("markdown", {})
        ok = (not err1) and (not err2) and ("right-real" in md) and ("svg-clicked" in md)
        record("11. Skip disabled/0x0 & climb SVG child click", ok, md.replace("\n", " ")[:90], (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 12. act batch per-step action_deadline reset (>3s earlier step)
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        c.call("goto", {"url": f"{base_url}/act-late"})
        err, txt, _ = c.call(
            "act",
            {
                "steps": [
                    {"tool": "wait", "ms": 3200},
                    {"tool": "click", "selector": "#late-btn", "waitMs": 2000},
                ]
            },
        )
        _, md, _ = c.call("markdown", {})
        ok = (not err) and ("late-ok" in md)
        record("12. act batch resets auto-wait per step (>3s)", ok, txt.strip()[:90], (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 13. act batch reports partial completion on failure
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        c.call("goto", {"url": f"{base_url}/act-late"})
        err, txt, _ = c.call(
            "act",
            {
                "steps": [
                    {"tool": "fill", "selector": "#step1", "value": "done"},
                    {"tool": "click", "selector": "#does-not-exist", "waitMs": 150},
                ]
            },
        )
        ok = err and ("Completed 1 step(s) before failure" in txt)
        record("13. act batch reports completed steps on fail", ok, txt.strip()[:95], (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    # 14. Enriched snapshot: scroll max + open modal + JS/network alerts
    c = fresh_client()
    try:
        t0 = time.perf_counter()
        c.call("goto", {"url": f"{base_url}/modal-errors"})
        c.call("wait", {"ms": 100})
        err, snap, _ = c.call("snapshot", {})
        ok = (
            (not err)
            and ("(max " in snap)
            and ("Modal/Dialog open: Cookie Consent Dialog" in snap)
            and ("Alerts: 1 JS error(s), 1 failed network request(s)" in snap)
        )
        record("14. Enriched snapshot (max scroll, modal, alerts)", ok, snap.replace("\n", " | ")[:95], (time.perf_counter() - t0) * 1000)
    finally:
        c.close()

    return results


def main():
    if len(sys.argv) < 2:
        print("Usage: agentic_resilience_bench.py <bin1> [bin2 ...]")
        sys.exit(2)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{port}"

    for binary in sys.argv[1:]:
        print(f"\n=== Adversarial Agentic Resilience: {binary} ===")
        res = run_suite(binary, base_url)
        passed = sum(1 for _, ok, _, _ in res if ok)
        for name, ok, detail, ms in res:
            mark = "PASS" if ok else "FAIL"
            print(f"  [{mark}] {name:<50} {ms:6.1f} ms | {detail}")
        print(f"  SCORE: {passed}/{len(res)}")

    srv.shutdown()


if __name__ == "__main__":
    main()
