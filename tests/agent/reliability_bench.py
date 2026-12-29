#!/usr/bin/env python3
"""Head-to-head reliability, AI-agent ergonomics, latency, and memory benchmark:
compares stock blood-browser against our improved agent-browser."""

import http.server
import json
import os
import socketserver
import subprocess
import sys
import threading
import time

HTML_FIXTURES = {
    "/delayed": """<!doctype html><html><head><title>Delayed SPA</title></head><body>
      <h1>SPA App</h1>
      <div id="mount">Loading...</div>
      <div id="status">idle</div>
      <script>
        setTimeout(() => {
          document.getElementById('mount').innerHTML =
            '<input id="email" type="email" placeholder="Email">' +
            '<input id="pw" type="password" placeholder="Password">' +
            '<select id="country"><option value="US">United States</option><option value="BR">Brazil</option></select>' +
            '<button id="submit" onclick="document.getElementById(\\'status\\').textContent = \\'submitted:\\' + document.getElementById(\\'email\\').value + \\':\\' + document.getElementById(\\'pw\\').value + \\':\\' + document.getElementById(\\'country\\').value">Save</button>';
        }, 120);
      </script>
    </body></html>""",
    "/covered": """<!doctype html><html><head><title>Covered Button</title>
      <style>
        #wrap { position: relative; width: 200px; height: 60px; }
        #btn { position: absolute; left: 0; top: 0; width: 200px; height: 60px; }
        #cover { position: absolute; left: 0; top: 0; width: 200px; height: 60px; background: rgba(0,0,0,0.01); }
      </style></head><body>
      <div id="wrap">
        <button id="btn" onclick="document.getElementById('out').textContent='clicked-covered'">Go</button>
        <div id="cover"></div>
      </div>
      <div id="out">none</div>
    </body></html>""",
    "/dups": """<!doctype html><html><head><title>Duplicate Matches</title></head><body>
      <span>Save</span>
      <button id="b1" onclick="document.getElementById('out').textContent='first'">Save</button>
      <button id="b2" onclick="document.getElementById('out').textContent='second'">Save</button>
      <div id="out">none</div>
    </body></html>""",
    "/diag": """<!doctype html><html><head><title>Diagnostics</title></head><body>
      <h1>Page One</h1>
      <a id="next" href="/diag2">Next Page</a>
      <script>
        console.log("boot-ok");
        console.error("simulated-error-42");
        fetch("/missing-404").catch(() => {});
      </script>
    </body></html>""",
    "/diag2": """<!doctype html><html><head><title>Diagnostics Two</title></head><body>
      <h1>Page Two</h1>
    </body></html>""",
}


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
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
                "clientInfo": {"name": "bench", "version": "1.0"},
            },
        )

    def call(self, name, args=None):
        t0 = time.perf_counter()
        res = self.rpc("tools/call", {"name": name, "arguments": args or {}})
        dt = (time.perf_counter() - t0) * 1000
        if "error" in res:
            return False, res["error"].get("message", str(res["error"])), dt
        r = res.get("result", {})
        is_err = bool(r.get("isError", False))
        txt = "".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
        return (not is_err), txt, dt

    def close(self):
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        self.proc.wait(timeout=5)


def run_reliability(binary, port, extra_args=None):
    c = McpClient(binary, extra_args=extra_args)
    results = {}
    base = f"http://127.0.0.1:{port}"
    try:
        # 1. Localhost access without extra flags
        ok, txt, _ = c.call("goto", {"url": f"{base}/delayed"})
        results["1_localhost_default"] = (ok, txt[:100])

        # 2. Auto-wait on delayed SPA input + literal password fill
        ok_e, txt_e, _ = c.call("fill", {"selector": "#email", "value": "ai@mac.local"})
        results["2_autowait_fill"] = (ok_e, txt_e[:100])

        ok_p, txt_p, _ = c.call("fill", {"selector": "#pw", "value": "hunter2"})
        results["3_literal_password"] = (ok_p, txt_p[:100])

        # 4. Select by visible label text ("Brazil" instead of "BR")
        ok_s, txt_s, _ = c.call("select", {"selector": "#country", "value": "Brazil"})
        results["4_select_by_label"] = (ok_s, txt_s[:100])

        # 5. Model-agnostic fuzzy args (css alias, stringified wait, benign extra field, stale ref fallback)
        ok_c, txt_c, _ = c.call(
            "click",
            {"ref": "e99999", "css": "#submit", "wait": "2000", "reason": "submit form"},
        )
        ok_ev, txt_ev, _ = c.call("evaluate", {"expression": "document.getElementById('status').textContent"})
        results["5_fuzzy_and_ref_fallback"] = (
            ok_c and "submitted:ai@mac.local:hunter2:BR" in txt_ev,
            f"click={ok_c} ev={txt_ev[:80]}",
        )

        # 6. Bare URL without http:// scheme
        ok_b, txt_b, _ = c.call("goto", {"url": f"127.0.0.1:{port}/covered"})
        results["6_bare_url_scheme"] = (ok_b, txt_b[:100])

        # 7. Covered button resilient click
        if not ok_b:
            c.call("goto", {"url": f"{base}/covered"})
        ok_cov, txt_cov, _ = c.call("click", {"selector": "#btn"})
        _, out_cov, _ = c.call("evaluate", {"expression": "document.getElementById('out').textContent"})
        results["7_covered_click"] = (ok_cov and "clicked-covered" in out_cov, f"ok={ok_cov} out={out_cov[:60]}")

        # 8. Duplicate matches smart disambiguation + nth
        c.call("goto", {"url": f"{base}/dups"})
        ok_d1, txt_d1, _ = c.call("click", {"text": "Save"})
        _, out_d1, _ = c.call("evaluate", {"expression": "document.getElementById('out').textContent"})
        ok_d2, txt_d2, _ = c.call("click", {"selector": "button", "nth": 1})
        _, out_d2, _ = c.call("evaluate", {"expression": "document.getElementById('out').textContent"})
        results["8_smart_disambig_and_nth"] = (
            ok_d1 and "first" in out_d1 and ok_d2 and "second" in out_d2,
            f"d1={ok_d1}/{out_d1.strip()} d2={ok_d2}/{out_d2.strip()}",
        )

        # 9. One-call snapshot vs 3-call orientation
        c.call("goto", {"url": f"{base}/diag"})
        ok_snap, txt_snap, dt_snap = c.call("snapshot", {})
        results["9_snapshot_tool"] = (
            ok_snap and "Page One" in txt_snap and "Interactive Elements:" in txt_snap,
            f"{dt_snap:.2f}ms len={len(txt_snap)}",
        )

        # 10. Console & Network diagnostics
        ok_con, txt_con, _ = c.call("console", {})
        ok_net, txt_net, _ = c.call("network", {"action": "errors"})
        results["10_console_and_network"] = (
            ok_con and "simulated-error-42" in txt_con and ok_net and "404" in txt_net,
            f"con={ok_con} net={ok_net}",
        )

        # 11. Multi-step act batch + navigate back/forward
        ok_act, txt_act, dt_act = c.call(
            "act",
            {
                "steps": [
                    {"tool": "goto", "url": f"{base}/delayed"},
                    {"tool": "fill", "selector": "#email", "value": "batch@mac.local"},
                    {"tool": "fill", "selector": "#pw", "value": "secret99"},
                    {"tool": "select", "selector": "#country", "value": "Brazil"},
                    {"tool": "click", "selector": "#submit"},
                ],
                "snapshot": True,
            },
        )
        results["11_batch_act_tool"] = (
            ok_act and "submitted:batch@mac.local:secret99:BR" in txt_act,
            f"{dt_act:.2f}ms",
        )

        ok_n1, _, _ = c.call("goto", {"url": f"{base}/diag"})
        ok_n2, _, _ = c.call("click", {"selector": "#next"})
        ok_back, _, _ = c.call("navigate", {"action": "back"})
        _, title_back, _ = c.call("evaluate", {"expression": "document.title"})
        ok_fwd, _, _ = c.call("navigate", {"action": "forward"})
        _, title_fwd, _ = c.call("evaluate", {"expression": "document.title"})
        results["12_history_navigate"] = (
            ok_back and "Diagnostics" in title_back and ok_fwd and "Diagnostics Two" in title_fwd,
            f"back={title_back.strip()} fwd={title_fwd.strip()}",
        )
    finally:
        c.close()

    # 13. Compact tool catalog count
    try:
        c2 = McpClient(binary, extra_args=["--compact"])
        r = c2.rpc("tools/list", {})
        tools = r.get("result", {}).get("tools", [])
        c2.close()
        results["13_compact_catalog"] = (len(tools) == 11, f"{len(tools)} tools")
    except Exception as e:
        results["13_compact_catalog"] = (False, str(e)[:80])

    return results


def measure_real_url(binary, url, mode="markdown"):
    t0 = time.perf_counter()
    r_fd, w_fd = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r_fd)
        os.dup2(w_fd, 1)
        devnull = os.open("/dev/null", os.O_WRONLY)
        os.dup2(devnull, 2)
        os.execv(binary, [binary, mode, url])
    os.close(w_fd)
    chunks = []
    while True:
        data = os.read(r_fd, 65536)
        if not data:
            break
        chunks.append(data)
    os.close(r_fd)
    _, status, rusage = os.wait4(pid, 0)
    dt = (time.perf_counter() - t0) * 1000
    rc = os.waitstatus_to_exitcode(status)
    rss_mb = rusage.ru_maxrss / 1024.0
    out = b"".join(chunks)
    return rc, dt, rss_mb, len(out)


def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} STOCK_BIN IMPROVED_BIN [--real]", file=sys.stderr)
        sys.exit(2)
    stock_bin = sys.argv[1]
    new_bin = sys.argv[2]
    do_real = "--real" in sys.argv[3:]

    server = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        print("=== AI RELIABILITY & ERGONOMICS SUITE (13 CASES) ===")
        stock_res = run_reliability(stock_bin, port, extra_args=["--allow-private-networks"])
        new_res = run_reliability(new_bin, port)
        stock_pass = sum(1 for ok, _ in stock_res.values() if ok)
        new_pass = sum(1 for ok, _ in new_res.values() if ok)
        print(f"{'Test Case':30s} | {'Stock blood-browser':28s} | {'Improved agent-browser':28s}")
        print("-" * 92)
        for k in stock_res:
            s_ok, s_info = stock_res[k]
            n_ok, n_info = new_res[k]
            s_lbl = f"{'PASS' if s_ok else 'FAIL'} ({s_info[:20]})"
            n_lbl = f"{'PASS' if n_ok else 'FAIL'} ({n_info[:20]})"
            print(f"{k:30s} | {s_lbl:28s} | {n_lbl:28s}")
        print("-" * 92)
        print(f"SCORE: stock={stock_pass}/{len(stock_res)} vs improved={new_pass}/{len(new_res)}")

        if do_real:
            urls = [
                "https://example.com",
                "https://news.ycombinator.com",
                "https://www.rust-lang.org",
                "https://en.wikipedia.org/wiki/Web_browser",
                "https://developer.mozilla.org/en-US/docs/Web/JavaScript",
                "https://react.dev",
                "https://github.com/context-dot-dev/blood-browser",
                "https://vercel.com",
            ]
            print("\n=== REAL-WORLD MARKDOWN PERFORMANCE & MEMORY (WALL MS / PEAK RSS MB) ===")
            print(f"{'URL':54s} | {'Stock ms / MB':18s} | {'New ms / MB':18s} | {'Speedup':8s}")
            print("-" * 106)
            for u in urls:
                _, sdt, srss, sout = measure_real_url(stock_bin, u, "markdown")
                _, ndt, nrss, nout = measure_real_url(new_bin, u, "markdown")
                spd = sdt / ndt if ndt > 0 else 1.0
                print(
                    f"{u:54s} | {sdt:7.1f}ms {srss:5.1f}MB | {ndt:7.1f}ms {nrss:5.1f}MB | {spd:6.2f}x"
                )
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
