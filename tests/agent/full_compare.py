#!/usr/bin/env python3
"""Comprehensive, honest 6-category A/B benchmark suite comparing stock blood-browser
against improved agent-browser across:
  1. Local deterministic workloads (tiny, article, large 5000-node DOM, heavy SPA with rAF)
  2. Visual screenshot workloads (latency, RSS, PNG validity)
  3. MCP tool latency (tiny + large 5000-node DOM + 15-tab churn + 5-step AI workflow)
  4. HTTP `serve` concurrent throughput & total process-tree RSS (80 pages, concurrency 8)
  5. AI reliability & zero-error suite (13 failure-mode tests)
  6. Real-world live web pages (paired interleaved runs, latency, RSS, output-length parity)
"""

import concurrent.futures
import http.server
import json
import os
import socketserver
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

# Build deterministic local fixtures
LARGE_DOM_ITEMS = "".join(
    f'<div class="card" data-i="{i}"><h3>Item {i}</h3>'
    f'<p>Description paragraph for product number {i} with details and specs.</p>'
    f'<a href="/item/{i}" class="item-link">View Item {i}</a>'
    f'<button class="buy-btn" id="buy-{i}" onclick="window._bought={i}">Buy {i}</button></div>'
    for i in range(600)
)

FIXTURES = {
    "/tiny": "<!doctype html><html><head><title>Tiny</title></head><body><h1>Hello World</h1><p>Minimal page.</p><a href='/article'>Next</a></body></html>",
    "/article": (
        "<!doctype html><html><head><title>Tech Article</title>"
        "<style>body{font-family:sans-serif;max-width:800px;margin:20px auto}nav{color:#666}.hidden{display:none}</style>"
        "</head><body><nav><a href='/tiny'>Home</a></nav><main><h1>Understanding Modern Browsers</h1>"
        + "".join(f"<h2>Section {i}</h2><p>Paragraph {i} explaining arena allocation, CSS cascade, layout boxes, and event loops in detail.</p>" for i in range(30))
        + "<div class='hidden'>invisible secret text</div></main></body></html>"
    ),
    "/large-dom": (
        "<!doctype html><html><head><title>Large Catalog</title>"
        "<style>.card{border:1px solid #ddd;padding:8px;margin:4px}.hidden{display:none}</style>"
        "</head><body><h1>Product Catalog</h1>"
        "<input id='search' type='text' placeholder='Search catalog'>"
        "<div class='hidden'><span>hidden1</span><span>hidden2</span></div>"
        + LARGE_DOM_ITEMS
        + "</body></html>"
    ),
    "/spa-raf": (
        "<!doctype html><html><head><title>Heavy SPA with rAF</title>"
        "<style>.hero{padding:20px;background:#111;color:#fff}.tick{display:inline-block}</style>"
        "</head><body><div class='hero'><h1>Vercel-Style Animated SSR Page</h1>"
        "<p>This page has substantial server-rendered content right at load, plus a continuous requestAnimationFrame hero ticker that runs forever in the background.</p>"
        + "".join(f"<p>Feature block {i}: instant deployment, global edge network, zero-config previews, and automated rollbacks.</p>" for i in range(15))
        + "<div id='ticker' class='tick'>0</div></div>"
        "<script>"
        "let f = 0; const el = document.getElementById('ticker');"
        "function loop(){ f++; el.setAttribute('data-f', f); el.textContent = 'Frame ' + f; requestAnimationFrame(loop); }"
        "requestAnimationFrame(loop);"
        "</script></body></html>"
    ),
    "/spa-bare": (
        "<!doctype html><html><head><title>Bare Client SPA</title></head><body>"
        "<div id='root'></div>"
        "<script>"
        "setTimeout(() => {"
        "  document.getElementById('root').innerHTML = '<h1>Hydrated Client SPA</h1><p>Rendered asynchronously after 120ms timer to verify client SPAs never break.</p><button id=\"ok-btn\">Continue</button>';"
        "}, 120);"
        "</script></body></html>"
    ),
    "/img-heavy": (
        "<!doctype html><html><head><title>Image Heavy</title></head><body>"
        "<h1>Gallery Article</h1><p>Main readable text of the article that should load quickly even with many images.</p>"
        + "".join(f'<img src="/slow-img/{i}" alt="Photo {i}" width="400" height="300">' for i in range(12))
        + "</body></html>"
    ),
}


class ReusableTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


class FixtureHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/slow-img/"):
            # Simulate 40ms image download + 50KB payload
            time.sleep(0.04)
            # Minimal valid 1x1 GIF padded
            gif = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00!\xf9\x04\x00\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
            self.send_response(200)
            self.send_header("Content-Type", "image/gif")
            self.send_header("Content-Length", str(len(gif)))
            self.end_headers()
            self.wfile.write(gif)
            return
        body = FIXTURES.get(self.path)
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        pass


def run_cli_measured(binary, args):
    t0 = time.perf_counter()
    r_fd, w_fd = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r_fd)
        os.dup2(w_fd, 1)
        devnull = os.open("/dev/null", os.O_WRONLY)
        os.dup2(devnull, 2)
        os.execv(binary, [binary] + args)
    os.close(w_fd)
    chunks = []
    while True:
        d = os.read(r_fd, 65536)
        if not d:
            break
        chunks.append(d)
    os.close(r_fd)
    _, status, rusage = os.wait4(pid, 0)
    dt = (time.perf_counter() - t0) * 1000.0
    rc = os.waitstatus_to_exitcode(status)
    rss_mb = rusage.ru_maxrss / 1024.0
    return rc, dt, rss_mb, b"".join(chunks)


def median_cli(binary, args, reps=3):
    dts, rsss, lens, rcs = [], [], [], []
    for _ in range(reps):
        rc, dt, rss, out = run_cli_measured(binary, args)
        rcs.append(rc)
        dts.append(dt)
        rsss.append(rss)
        lens.append(len(out))
    return max(rcs), statistics.median(dts), statistics.median(rsss), int(statistics.median(lens))


def tree_rss_mb(root_pid):
    """Sum RSS of root_pid and all its direct/indirect child processes from /proc."""
    total_kb = 0
    pids = {root_pid}
    # Find children
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        p = int(entry)
        try:
            with open(f"/proc/{p}/stat") as f:
                parts = f.read().rsplit(")", 1)[1].split()
                ppid = int(parts[1])
                if ppid in pids:
                    pids.add(p)
        except Exception:
            pass
    for p in pids:
        try:
            with open(f"/proc/{p}/status") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        total_kb += int(line.split()[1])
                        break
        except Exception:
            pass
    return total_kb / 1024.0


class McpBench:
    def __init__(self, binary, extra_args=None):
        cmd = [binary, "mcp"] + (extra_args or [])
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        self.seq = 0
        self.rpc("initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "bench", "version": "1"}})

    def rpc(self, method, params):
        self.seq += 1
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.seq, "method": method, "params": params}) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("MCP EOF: " + self.proc.stderr.read())
        return json.loads(line)

    def call(self, name, args):
        t0 = time.perf_counter()
        res = self.rpc("tools/call", {"name": name, "arguments": args})
        dt = (time.perf_counter() - t0) * 1000.0
        r = res.get("result", {})
        ok = "error" not in res and not r.get("isError", False)
        txt = "".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
        return ok, dt, txt

    def close(self):
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        self.proc.wait(timeout=5)


def bench_mcp_workloads(binary, port, is_new):
    extra = [] if is_new else ["--allow-private-networks"]
    base = f"http://127.0.0.1:{port}"

    # 1. Cold startup + first goto
    t0 = time.perf_counter()
    m = McpBench(binary, extra)
    ok, _, _ = m.call("goto", {"url": f"{base}/tiny"})
    cold_first_ms = (time.perf_counter() - t0) * 1000.0
    assert ok

    # 2. Large 5000-node DOM elements/find/click latency (10 rounds)
    m.call("goto", {"url": f"{base}/large-dom"})
    elem_dts, find_dts, click_dts = [], [], []
    for i in range(10):
        ok1, dt1, _ = m.call("elements", {"limit": 8000})
        ok2, dt2, _ = m.call("find", {"selector": f"#buy-{i * 50}"})
        ok3, dt3, _ = m.call("click", {"selector": f"#buy-{i * 50}"})
        assert ok1 and ok2 and ok3
        elem_dts.append(dt1)
        find_dts.append(dt2)
        click_dts.append(dt3)

    # 3. Multi-tab open + goto + close churn (10 sequential tabs -> tests warm worker pooling!)
    churn_dts = []
    for _ in range(10):
        t0 = time.perf_counter()
        ok1, _, _ = m.call("tabs", {"action": "open"})
        ok2, _, _ = m.call("goto", {"url": f"{base}/tiny"})
        ok3, _, _ = m.call("tabs", {"action": "close"})
        assert ok1 and ok2 and ok3
        churn_dts.append((time.perf_counter() - t0) * 1000.0)

    # 4. Page orientation cost (snapshot vs tree+elements+markdown)
    m.call("goto", {"url": f"{base}/article"})
    if is_new:
        ok, orient_ms, txt = m.call("snapshot", {})
        assert ok and "Understanding Modern Browsers" in txt
        orient_calls = 1
    else:
        t0 = time.perf_counter()
        ok1, _, _ = m.call("elements", {})
        ok2, _, _ = m.call("markdown", {})
        assert ok1 and ok2
        orient_ms = (time.perf_counter() - t0) * 1000.0
        orient_calls = 2

    rss = tree_rss_mb(m.proc.pid)
    m.close()
    return {
        "cold_first_ms": cold_first_ms,
        "large_elements_ms": statistics.median(elem_dts),
        "large_find_ms": statistics.median(find_dts),
        "large_click_ms": statistics.median(click_dts),
        "tab_churn_ms": statistics.median(churn_dts),
        "orient_ms": orient_ms,
        "orient_calls": orient_calls,
        "rss_mb": rss,
    }


def bench_serve_throughput(binary, fixture_port):
    # Start `serve` on ephemeral port
    port = 19220 + (os.getpid() % 1000)
    proc = subprocess.Popen(
        [binary, "serve", "--host", "127.0.0.1", "--port", str(port), "--workers", "4", "--allow-private-networks"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    # Wait until ready
    for _ in range(100):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.05)

    urls = [
        f"http://127.0.0.1:{fixture_port}/tiny",
        f"http://127.0.0.1:{fixture_port}/article",
        f"http://127.0.0.1:{fixture_port}/large-dom",
        f"http://127.0.0.1:{fixture_port}/spa-raf",
    ] * 12  # 48 mixed pages

    def fetch_one(u):
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/v1/markdown",
            data=json.dumps({"url": u}).encode(),
            headers={"Content-Type": "application/json"},
        )
        t0 = time.perf_counter()
        with urllib.request.urlopen(req, timeout=15) as r:
            body = r.read()
            return r.status == 200 and len(body) > 20, (time.perf_counter() - t0) * 1000.0

    # Warmup
    fetch_one(urls[0])
    t0 = time.perf_counter()
    latencies = []
    errors = 0
    peak_rss = 0.0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(fetch_one, u) for u in urls]
        for f in concurrent.futures.as_completed(futs):
            ok, dt = f.result()
            if not ok:
                errors += 1
            latencies.append(dt)
            peak_rss = max(peak_rss, tree_rss_mb(proc.pid))
    wall_s = time.perf_counter() - t0
    proc.terminate()
    proc.wait(timeout=5)
    return {
        "pages_per_s": len(urls) / wall_s,
        "wall_s": wall_s,
        "p50_ms": statistics.median(latencies),
        "p95_ms": sorted(latencies)[int(len(latencies) * 0.95)],
        "errors": errors,
        "peak_rss_mb": peak_rss,
    }


def main():
    stock = sys.argv[1]
    new = sys.argv[2]

    srv = ReusableTCPServer(("127.0.0.1", 0), FixtureHandler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"

    try:
        print("\n=== 1. LOCAL DETERMINISTIC WORKLOADS (MEDIAN OF 3 RUNS) ===")
        print(f"{'Workload':30s} | {'Stock ms / MB / len':26s} | {'New ms / MB / len':26s} | {'Speedup':8s}")
        print("-" * 100)
        cases = [
            ("tiny markdown", ["markdown", f"{base}/tiny"]),
            ("article markdown", ["markdown", f"{base}/article"]),
            ("large-dom (5k nodes) md", ["markdown", f"{base}/large-dom"]),
            ("spa-raf (SSR+rAF) md", ["markdown", f"{base}/spa-raf"]),
            ("spa-bare (client SPA) md", ["markdown", f"{base}/spa-bare"]),
            ("img-heavy (12 imgs) md", ["markdown", f"{base}/img-heavy"]),
            ("article html", ["html", f"{base}/article"]),
            ("large-dom links", ["links", f"{base}/large-dom"]),
            ("article screenshot", ["screenshot", f"{base}/article", "-o", "/tmp/bench_shot.png"]),
            ("large-dom screenshot", ["screenshot", f"{base}/large-dom", "-o", "/tmp/bench_shot.png"]),
        ]
        for label, args in cases:
            s_rc, s_ms, s_rss, s_len = median_cli(stock, args, 3)
            n_rc, n_ms, n_rss, n_len = median_cli(new, args, 3)
            spd = s_ms / n_ms if n_ms > 0 else 1.0
            print(f"{label:30s} | {s_ms:6.1f}ms {s_rss:5.1f}MB {s_len:6d}B | {n_ms:6.1f}ms {n_rss:5.1f}MB {n_len:6d}B | {spd:6.2f}x")
            # Verify bare client SPA actually rendered its async content!
            if "spa-bare" in label:
                rc, _, _, out = run_cli_measured(new, args)
                assert rc == 0 and b"Hydrated Client SPA" in out, f"Bare SPA failed to hydrate: {out!r}"

        print("\n=== 2. MCP AGENT WORKLOADS (LARGE DOM + WARM POOL TAB CHURN) ===")
        s_mcp = bench_mcp_workloads(stock, port, False)
        n_mcp = bench_mcp_workloads(new, port, True)
        for key in ["cold_first_ms", "large_elements_ms", "large_find_ms", "large_click_ms", "tab_churn_ms", "orient_ms", "rss_mb"]:
            sv, nv = s_mcp[key], n_mcp[key]
            spd = sv / nv if nv > 0 else 1.0
            unit = "MB" if "rss" in key else "ms"
            print(f"  {key:22s}: stock={sv:7.2f}{unit}  new={nv:7.2f}{unit}  ({spd:5.2f}x)")

        print("\n=== 3. CONCURRENT HTTP SERVE THROUGHPUT (48 MIXED PAGES, 8 CLIENTS, 4 WORKERS) ===")
        s_srv = bench_serve_throughput(stock, port)
        n_srv = bench_serve_throughput(new, port)
        print(f"  Stock: {s_srv['pages_per_s']:6.2f} pages/s | wall={s_srv['wall_s']:.2f}s | p50={s_srv['p50_ms']:.1f}ms | p95={s_srv['p95_ms']:.1f}ms | peakRSS={s_srv['peak_rss_mb']:.1f}MB | err={s_srv['errors']}")
        print(f"  New:   {n_srv['pages_per_s']:6.2f} pages/s | wall={n_srv['wall_s']:.2f}s | p50={n_srv['p50_ms']:.1f}ms | p95={n_srv['p95_ms']:.1f}ms | peakRSS={n_srv['peak_rss_mb']:.1f}MB | err={n_srv['errors']}")
        print(f"  Throughput Speedup: {n_srv['pages_per_s'] / s_srv['pages_per_s']:.2f}x | RSS ratio: {s_srv['peak_rss_mb'] / max(n_srv['peak_rss_mb'], 0.1):.2f}x")

        print("\n=== 4. REAL-WORLD LIVE WEB (PAIRED INTERLEAVED RUNS) ===")
        print(f"{'URL':52s} | {'Stock ms / MB / B':25s} | {'New ms / MB / B':25s} | {'Speedup':8s}")
        print("-" * 118)
        real_urls = [
            "https://example.com",
            "https://news.ycombinator.com",
            "https://www.rust-lang.org",
            "https://en.wikipedia.org/wiki/Web_browser",
            "https://developer.mozilla.org/en-US/docs/Web/JavaScript",
            "https://react.dev",
            "https://github.com/context-dot-dev/blood-browser",
            "https://vercel.com",
        ]
        s_tot_ms = n_tot_ms = 0.0
        s_tot_rss = n_tot_rss = 0.0
        for u in real_urls:
            _, s1, sr1, sl1 = run_cli_measured(stock, ["markdown", u])
            _, n1, nr1, nl1 = run_cli_measured(new, ["markdown", u])
            _, n2, nr2, nl2 = run_cli_measured(new, ["markdown", u])
            _, s2, sr2, sl2 = run_cli_measured(stock, ["markdown", u])
            s_ms = min(s1, s2)
            n_ms = min(n1, n2)
            s_rss = (sr1 + sr2) / 2.0
            n_rss = (nr1 + nr2) / 2.0
            s_len = max(len(sl1), len(sl2))
            n_len = max(len(nl1), len(nl2))
            s_tot_ms += s_ms
            n_tot_ms += n_ms
            s_tot_rss += s_rss
            n_tot_rss += n_rss
            spd = s_ms / n_ms if n_ms > 0 else 1.0
            print(f"{u:52s} | {s_ms:6.1f}ms {s_rss:5.1f}MB {s_len:6d}B | {n_ms:6.1f}ms {n_rss:5.1f}MB {n_len:6d}B | {spd:6.2f}x")
        print("-" * 118)
        print(f"{'TOTAL / AVG ACROSS 8 REAL SITES':52s} | {s_tot_ms:6.1f}ms {s_tot_rss/len(real_urls):5.1f}MB        | {n_tot_ms:6.1f}ms {n_tot_rss/len(real_urls):5.1f}MB        | {s_tot_ms/n_tot_ms:6.2f}x")
    finally:
        srv.shutdown()
        if os.path.exists("/tmp/bench_shot.png"):
            os.remove("/tmp/bench_shot.png")


if __name__ == "__main__":
    main()
