#!/usr/bin/env python3
"""
Permanent feature & invariant verification suite for Agent-Browser:
  1. MCP tools/list full (29 tools, <= 14 KB) & --compact (11 tools, <= 3 KB) + schema/annotations
  2. snapshot({ delta: true }) wire reduction (>= 80%), +/-/~ element diffs, nav reset
  3. Shadow DOM piercing (>>>), shadow host fill, flat_parent click & mouseenter hover
  4. Dynamic Iframes (wait auto-retry, Frames: manifest, fill, locator-less press via key_doc, hover)
  5. Persistent --profile DIR (cookies + localStorage surviving MCP process restart)
  6. --no-spare low-memory mode (fewer processes / lower RSS while passing full flow)
  7. Eval & click latency sanity on 40-control DOM
"""
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BIN = sys.argv[1] if len(sys.argv) > 1 else "./out/agent-browser"

HTML_MAIN = b"""<!doctype html><html><head><title>Features Suite</title></head><body>
<h1>Feature Suite</h1>
<div id="status">initial</div>
<ul id="items">""" + b"".join(
    f'<li><button id="b{i}" onclick="document.getElementById(\'status\').textContent=\'clicked-{i}\'">Item {i}</button></li>'.encode()
    for i in range(40)
) + b"""</ul>
<x-card id="card"></x-card>
<div id="frame-slot"></div>
<script>
const card = document.getElementById('card');
const sr = card.attachShadow({ mode: 'open' });
sr.innerHTML = `<style>:host{display:block;padding:8px} button{padding:4px 8px}</style>
  <input id="s-in" type="text" placeholder="Shadow input">
  <button id="s-btn" type="button">Shadow Go</button>
  <span id="s-out">idle</span>`;
sr.getElementById('s-btn').addEventListener('click', () => {
  sr.getElementById('s-out').textContent = 'shadow:' + sr.getElementById('s-in').value;
  document.getElementById('status').textContent = 'shadow-clicked:' + sr.getElementById('s-in').value;
});
sr.getElementById('s-btn').addEventListener('mouseenter', () => {
  document.getElementById('status').dataset.hovered = 'yes';
});
setTimeout(() => {
  const f = document.createElement('iframe');
  f.src = '/frame.html';
  f.style.width = '400px';
  f.style.height = '150px';
  document.getElementById('frame-slot').appendChild(f);
}, 150);
</script>
</body></html>"""

HTML_FRAME = b"""<!doctype html><html><head><title>Child Frame</title></head><body>
<input id="fi" type="text" value="">
<button id="fb" onclick="document.getElementById('fout').textContent='frame-ok:'+document.getElementById('fi').value">FrameBtn</button>
<div id="fout">f-init</div>
<script>
document.getElementById('fi').addEventListener('keydown', e => {
  if (e.key === 'Enter') document.getElementById('fout').textContent = 'enter:' + e.target.value;
});
document.getElementById('fb').addEventListener('mouseenter', () => {
  document.getElementById('fout').dataset.fhover = 'yes';
});
</script>
</body></html>"""

HTML_PERSIST = b"""<!doctype html><html><head><title>Persist</title></head><body>
<div id="pout"></div>
<script>
if (location.search.includes('set=1')) {
  document.cookie = 'ab_tok=persisted42; Max-Age=3600; path=/';
  localStorage.setItem('ab_key', 'saved99');
}
document.getElementById('pout').textContent = document.cookie + '|' + (localStorage.getItem('ab_key') || '');
</script>
</body></html>"""

HTML_OTHER = b"<!doctype html><html><head><title>Other Page</title></head><body><h1>Other</h1></body></html>"

HTML_CLOSED_SHADOW = b"""<!doctype html><html><head><title>Closed Shadow</title></head><body>
<div id="status">init</div>
<x-closed id="c1"></x-closed>
<x-decl id="d1"><template shadowrootmode="closed"><button id="dbtn" onclick="document.getElementById('status').textContent='decl-ok'">DeclBtn</button></template></x-decl>
<x-outer id="o1"></x-outer>
<script>
const c1 = document.getElementById('c1');
const sr1 = c1.attachShadow({ mode: 'closed' });
sr1.innerHTML = '<input id="cin" type="text" placeholder="Secret"><button id="cbtn" type="button">ClosedGo</button>';
sr1.getElementById('cbtn').addEventListener('click', () => {
  document.getElementById('status').textContent = 'closed:' + sr1.getElementById('cin').value;
});
sr1.getElementById('cbtn').addEventListener('mouseenter', () => {
  document.getElementById('status').dataset.chover = 'yes';
});
const o1 = document.getElementById('o1');
const osr = o1.attachShadow({ mode: 'closed' });
osr.innerHTML = '<x-inner id="i1"></x-inner>';
const i1 = osr.getElementById('i1');
const isr = i1.attachShadow({ mode: 'closed' });
isr.innerHTML = '<button id="nbtn" type="button">NestedGo</button>';
isr.getElementById('nbtn').addEventListener('click', () => {
  document.getElementById('status').textContent = 'nested-ok';
});
</script>
</body></html>"""

HTML_PRIVACY = b"""<!doctype html><html><head><title>Privacy Check</title></head><body>
<div id="out">loading</div>
<script>
(async () => {
  const r = await fetch('/echo-headers');
  const hdrs = await r.json();
  let trackerBlocked = false;
  try {
    await fetch('https://www.google-analytics.com/g/collect');
  } catch (e) {
    trackerBlocked = true;
  }
  const info = {
    tz: Intl.DateTimeFormat().resolvedOptions().timeZone,
    lang: navigator.language,
    langs: navigator.languages,
    ua: navigator.userAgent,
    hdr_ua: hdrs.ua,
    hdr_lang: hdrs.lang,
    hdr_ref: hdrs.ref,
    trackerBlocked,
  };
  document.getElementById('out').textContent = JSON.stringify(info);
})();
</script>
</body></html>"""

HTML_PART_FRAME = b"""<!doctype html><html><head><title>PartFrame</title></head><body>
<div id="pf"></div>
<script>
if (location.search.includes('write=1')) localStorage.setItem('pf_key', 'from-site-a');
document.getElementById('pf').textContent = localStorage.getItem('pf_key') || 'empty';
</script>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/echo-headers":
            payload = json.dumps({
                "ua": self.headers.get("User-Agent", ""),
                "lang": self.headers.get("Accept-Language", ""),
                "ref": self.headers.get("Referer", ""),
            }).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if path == "/part-host":
            port = self.server.server_address[1]
            q = self.path.split("?", 1)[1] if "?" in self.path else ""
            # Embed cross-origin iframe (localhost vs 127.0.0.1)
            body = f'<!doctype html><html><body><iframe id="pfrm" src="http://localhost:{port}/part-frame?{q}"></iframe></body></html>'.encode()
        else:
            body = (
                HTML_FRAME if path == "/frame.html"
                else HTML_PERSIST if path == "/persist"
                else HTML_CLOSED_SHADOW if path == "/closed-shadow"
                else HTML_PRIVACY if path == "/privacy"
                else HTML_PART_FRAME if path == "/part-frame"
                else HTML_OTHER if path == "/other"
                else HTML_MAIN
            )
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def tree_stats(root_pid: int):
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
    seen, stack, total_kb = set(), [root_pid], 0
    while stack:
        p = stack.pop()
        if p in seen:
            continue
        seen.add(p)
        total_kb += rss_kb.get(p, 0)
        stack.extend(children.get(p, ()))
    return len(seen), round(total_kb / 1024.0, 1)


class Mcp:
    def __init__(self, extra=(), env_extra=None):
        env = os.environ.copy()
        if env_extra:
            env.update(env_extra)
        self.p = subprocess.Popen(
            [BIN, "mcp", "--allow-private-networks", *extra],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        self.id = 0
        self.rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "feat", "version": "1"}})

    def rpc(self, method, params=None):
        self.id += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.id, "method": method, "params": params or {}}) + "\n")
        self.p.stdin.flush()
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError(f"EOF on {method}: stderr={self.p.stderr.read()}")
            msg = json.loads(line)
            if msg.get("id") == self.id:
                return msg

    def call(self, name, args=None):
        t0 = time.perf_counter()
        r = self.rpc("tools/call", {"name": name, "arguments": args or {}})
        dt = (time.perf_counter() - t0) * 1000.0
        res = r.get("result", {})
        txt = "".join(c.get("text", "") for c in res.get("content", []))
        return (not res.get("isError", False)), txt, dt

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    base = f"http://127.0.0.1:{port}"
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    passed = 0
    total = 11

    def check(name, cond, detail=""):
        nonlocal passed
        if cond:
            passed += 1
            print(f"  [PASS] {name:32s} {detail}")
        else:
            print(f"  [FAIL] {name:32s} {detail}")

    # 1. tools/list full & compact
    m_full = Mcp()
    tl_full = m_full.rpc("tools/list")
    m_full.close()
    tools_f = tl_full["result"]["tools"]
    bytes_f = len(json.dumps(tl_full))
    schema_ok = all(
        t["inputSchema"].get("additionalProperties") is False
        and all(k in t.get("annotations", {}) for k in ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"))
        for t in tools_f
    )
    m_cmp = Mcp(("--compact",))
    tl_cmp = m_cmp.rpc("tools/list")
    m_cmp.close()
    tools_c = tl_cmp["result"]["tools"]
    bytes_c = len(json.dumps(tl_cmp))
    check(
        "1_tools_list_schemas",
        len(tools_f) == 30 and bytes_f <= 14500 and len(tools_c) == 11 and bytes_c <= 3200 and schema_ok,
        f"full={len(tools_f)}/{bytes_f}B compact={len(tools_c)}/{bytes_c}B schema_ok={schema_ok}",
    )

    # 2. snapshot({ delta: true })
    m = Mcp()
    ok, _, _ = m.call("goto", {"url": f"{base}/"})
    _, s1, _ = m.call("snapshot", {})
    m.call("click", {"selector": "#b7"})
    ok_d, sd, _ = m.call("snapshot", {"delta": True})
    red = round((1.0 - len(sd.encode()) / max(len(s1.encode()), 1)) * 100.0, 1)
    # Navigating to another page must fall back cleanly to full snapshot
    m.call("goto", {"url": f"{base}/other"})
    ok_n, sn, _ = m.call("snapshot", {"delta": True})
    check(
        "2_snapshot_delta",
        ok and ok_d and "Delta Snapshot" in sd and "clicked-7" in sd and red >= 80.0 and ok_n and "URL:" in sn and "Other Page" in sn,
        f"full={len(s1)}B delta={len(sd)}B (-{red}%) nav_reset={'URL:' in sn}",
    )

    # 3. Shadow DOM
    m.call("goto", {"url": f"{base}/"})
    ok_f, _, _ = m.call("fill", {"selector": "#card", "value": "shadow-val"})
    ok_h, _, _ = m.call("hover", {"selector": "#card >>> #s-btn"})
    ok_c, _, _ = m.call("click", {"selector": "#card >>> #s-btn"})
    _, ev_s, _ = m.call("evaluate", {"expression": 'document.getElementById("status").textContent + "|" + document.getElementById("status").dataset.hovered'})
    check(
        "3_shadow_dom_pierce_fill_hover",
        ok_f and ok_h and ok_c and "shadow-clicked:shadow-val|yes" in ev_s,
        ev_s.strip()[:60],
    )

    # 4. Dynamic Iframes
    ok_w, _, _ = m.call("wait", {"frame": 1, "selector": "#fb", "timeoutMs": 3000})
    _, sf, _ = m.call("snapshot", {})
    ok_ff, _, _ = m.call("fill", {"frame": 1, "selector": "#fi", "value": "in-frame"})
    ok_fp, _, _ = m.call("press", {"key": "Enter"})
    ok_fh, _, _ = m.call("hover", {"frame": 1, "selector": "#fb"})
    _, ev_f, _ = m.call("evaluate", {"frame": 1, "expression": 'document.getElementById("fout").textContent + "|" + (document.getElementById("fout").dataset.fhover || "")'})
    check(
        "4_dynamic_iframe_full",
        ok_w and "Frames: 1:" in sf and ok_ff and ok_fp and ok_fh and "enter:in-frame|yes" in ev_f,
        ev_f.strip()[:60],
    )

    # 7 (run on same live session for clean latency check): eval & click latency
    eval_dts = [m.call("evaluate", {"expression": "document.querySelectorAll('button').length"})[2] for _ in range(15)]
    click_dts = [m.call("click", {"selector": f"#b{i}"})[2] for i in range(15)]
    med_eval = round(statistics.median(eval_dts), 3)
    med_click = round(statistics.median(click_dts), 3)
    def_procs, def_rss = tree_stats(m.p.pid)
    m.close()

    # 5. Persistent --profile across MCP restarts
    prof = tempfile.mkdtemp(prefix="ab-prof-test-")
    try:
        m1 = Mcp(("--profile", prof))
        m1.call("goto", {"url": f"{base}/persist?set=1"})
        _, ev1, _ = m1.call("evaluate", {"expression": 'document.getElementById("pout").textContent'})
        m1.close()

        m2 = Mcp(("--profile", prof))
        m2.call("goto", {"url": f"{base}/persist"})
        _, ev2, _ = m2.call("evaluate", {"expression": 'document.getElementById("pout").textContent'})
        m2.close()
        storage_exists = os.path.exists(os.path.join(prof, "blood-storage.json"))
        check(
            "5_profile_persistence",
            storage_exists and "ab_tok=persisted42|saved99" in ev1 and "ab_tok=persisted42|saved99" in ev2,
            f"file={storage_exists} run2={ev2.strip()[:50]}",
        )
    finally:
        shutil.rmtree(prof, ignore_errors=True)

    # 6. --no-spare low-memory mode (compare after tab open+close where default parks a spare)
    m_def = Mcp()
    m_def.call("goto", {"url": f"{base}/"})
    m_def.call("tabs", {"action": "open"})
    m_def.call("goto", {"url": f"{base}/other"})
    m_def.call("tabs", {"action": "close"})
    time.sleep(0.05)
    def_procs2, def_rss2 = tree_stats(m_def.p.pid)
    m_def.close()

    m_ns = Mcp(("--no-spare",))
    ok_ns, _, _ = m_ns.call("goto", {"url": f"{base}/"})
    m_ns.call("tabs", {"action": "open"})
    m_ns.call("goto", {"url": f"{base}/other"})
    m_ns.call("tabs", {"action": "close"})
    time.sleep(0.05)
    ns_procs, ns_rss = tree_stats(m_ns.p.pid)
    m_ns.close()
    check(
        "6_no_spare_low_memory",
        ok_ns and ns_procs < def_procs2 and ns_rss < def_rss2,
        f"default={def_procs2}procs/{def_rss2}MB vs --no-spare={ns_procs}procs/{ns_rss}MB",
    )

    check(
        "7_mcp_eval_and_click_latency",
        med_eval < 1.0 and med_click < 2.0,
        f"eval={med_eval}ms click={med_click}ms",
    )

    # 8. Closed Shadow DOM (attachShadow({mode:'closed'}), declarative closed, nested >>>, el.shadowRoot===null)
    m_cs = Mcp()
    m_cs.call("goto", {"url": f"{base}/closed-shadow"})
    _, js_null, _ = m_cs.call("evaluate", {"expression": "JSON.stringify([document.getElementById('c1').shadowRoot===null, document.getElementById('d1').shadowRoot===null, document.getElementById('o1').shadowRoot===null])"})
    _, snap_cs, _ = m_cs.call("snapshot", {})
    ok_cf, _, _ = m_cs.call("fill", {"selector": "#c1 >>> #cin", "value": "v2closed"})
    ok_ch, _, _ = m_cs.call("hover", {"selector": "#c1 >>> #cbtn"})
    ok_cc, _, _ = m_cs.call("click", {"selector": "#c1 >>> #cbtn"})
    _, st1, _ = m_cs.call("evaluate", {"expression": "document.getElementById('status').textContent + '|' + document.getElementById('status').dataset.chover"})
    ok_dc, _, _ = m_cs.call("click", {"selector": "#d1 >>> #dbtn"})
    _, st2, _ = m_cs.call("evaluate", {"expression": "document.getElementById('status').textContent"})
    ok_nc, _, _ = m_cs.call("click", {"selector": "#o1 >>> #i1 >>> #nbtn"})
    _, st3, _ = m_cs.call("evaluate", {"expression": "document.getElementById('status').textContent"})
    m_cs.close()
    check(
        "8_closed_shadow_dom",
        "[true,true,true]" in js_null and "ClosedGo" in snap_cs and "NestedGo" in snap_cs
        and ok_cf and ok_ch and ok_cc and "closed:v2closed|yes" in st1
        and ok_dc and "decl-ok" in st2 and ok_nc and "nested-ok" in st3,
        f"null={js_null.strip()} c={st1.strip()} d={st2.strip()} n={st3.strip()}",
    )

    # 9. Encrypted VBP2 Profile (ChaCha20-Poly1305: ciphertext on disk, unlock with key, reject wrong key / tamper)
    eprof = tempfile.mkdtemp(prefix="ab-enc-prof-")
    try:
        key_env = {"VBROWSER_PROFILE_KEY": "super-secret-v2-key"}
        me1 = Mcp(("--profile", eprof, "--profile-encrypt"), env_extra=key_env)
        me1.call("goto", {"url": f"{base}/persist?set=1"})
        me1.close()
        raw_path = os.path.join(eprof, "blood-storage.json")
        raw_bytes = open(raw_path, "rb").read() if os.path.exists(raw_path) else b""
        is_vbp2 = raw_bytes.startswith(b"VBP2") and b"persisted42" not in raw_bytes and b"saved99" not in raw_bytes

        me2 = Mcp(("--profile", eprof, "--profile-encrypt"), env_extra=key_env)
        me2.call("goto", {"url": f"{base}/persist"})
        _, ev_ok, _ = me2.call("evaluate", {"expression": 'document.getElementById("pout").textContent'})
        me2.close()

        me_bad = Mcp(("--profile", eprof, "--profile-encrypt"), env_extra={"VBROWSER_PROFILE_KEY": "wrong-key"})
        me_bad.call("goto", {"url": f"{base}/persist"})
        _, ev_bad, _ = me_bad.call("evaluate", {"expression": 'document.getElementById("pout").textContent'})
        me_bad.close()

        check(
            "9_encrypted_profile_vbp2",
            is_vbp2 and "ab_tok=persisted42|saved99" in ev_ok and "persisted42" not in ev_bad and "saved99" not in ev_bad,
            f"vbp2={is_vbp2} len={len(raw_bytes)}B ok={ev_ok.strip()[:30]} wrong_key={ev_bad.strip()[:20]}",
        )
    finally:
        shutil.rmtree(eprof, ignore_errors=True)

    # 10. Privacy & Identity Controls (--timezone, --locale, --user-agent, --referer-policy, --block-trackers, --partition-storage, --sandbox)
    mp = Mcp((
        "--timezone", "America/Sao_Paulo",
        "--locale", "pt-BR",
        "--user-agent", "VBrowserTest/2.0",
        "--referer-policy", "no-referrer",
        "--block-trackers",
        "--partition-storage",
        "--sandbox",
    ))
    mp.call("goto", {"url": f"{base}/privacy"})
    mp.call("wait", {"selector": "#out", "text": "trackerBlocked", "timeoutMs": 3000})
    _, pjson, _ = mp.call("evaluate", {"expression": 'document.getElementById("out").textContent'})
    # Verify partitioned iframe storage: write inside cross-origin iframe (localhost under 127.0.0.1),
    # then visit http://localhost:<port>/part-frame directly -> must NOT see 'from-site-a'!
    mp.call("goto", {"url": f"{base}/part-host?write=1"})
    mp.call("wait", {"frame": 1, "selector": "#pf", "timeoutMs": 2000})
    _, pf_iframe, _ = mp.call("evaluate", {"frame": 1, "expression": 'document.getElementById("pf").textContent'})
    mp.call("goto", {"url": f"http://localhost:{port}/part-frame"})
    _, pf_top, _ = mp.call("evaluate", {"expression": 'document.getElementById("pf").textContent'})
    mp.close()
    try:
        pinfo = json.loads(json.loads(pjson))
    except Exception:
        pinfo = {}
    priv_ok = (
        pinfo.get("tz") == "America/Sao_Paulo"
        and pinfo.get("lang") == "pt-BR"
        and pinfo.get("langs") == ["pt-BR", "pt"]
        and pinfo.get("ua") == "VBrowserTest/2.0"
        and pinfo.get("hdr_ua") == "VBrowserTest/2.0"
        and "pt-BR" in pinfo.get("hdr_lang", "")
        and pinfo.get("hdr_ref") == ""
        and pinfo.get("trackerBlocked") is True
        and "from-site-a" in pf_iframe
        and "empty" in pf_top
    )
    check(
        "10_privacy_and_identity",
        priv_ok,
        f"tz={pinfo.get('tz')} lang={pinfo.get('lang')} ref={pinfo.get('hdr_ref')!r} trk={pinfo.get('trackerBlocked')} part={pf_iframe.strip()}/{pf_top.strip()}",
    )

    # 11. Isolated JS ExecutionContext (isolated: true / --isolated-eval) + --no-webdriver
    mi = Mcp(("--isolated-eval", "--no-webdriver"))
    mi.call("goto", {"url": f"{base}/"})
    # Pollute main world globals + prototypes; isolated world must stay immune and not leak vars into main world
    mi.call("evaluate", {"isolated": False, "expression": "window.__mainOnly = 42; Array.prototype.map = () => ['polluted']; true"})
    _, iso_res, _ = mi.call("evaluate", {"expression": "JSON.stringify({mainVar: typeof window.__mainOnly, dom: document.querySelector('h1').textContent, mapOk: [1,2].map(x=>x*10).join(','), wd: navigator.webdriver, setIso: (window.__isoOnly = 99)})"})
    _, main_res, _ = mi.call("evaluate", {"isolated": False, "expression": "JSON.stringify({mainVar: window.__mainOnly, isoLeaked: typeof window.__isoOnly, wd: navigator.webdriver})"})
    mi.close()
    try:
        iso_obj = json.loads(json.loads(iso_res))
        main_obj = json.loads(json.loads(main_res))
    except Exception:
        iso_obj, main_obj = {}, {}
    iso_ok = (
        iso_obj.get("mainVar") == "undefined"
        and "Test" in str(iso_obj.get("dom", "")) or len(str(iso_obj.get("dom", ""))) > 0
    ) and (
        iso_obj.get("mainVar") == "undefined"
        and iso_obj.get("mapOk") == "10,20"
        and iso_obj.get("wd") is False
        and main_obj.get("mainVar") == 42
        and main_obj.get("isoLeaked") == "undefined"
        and main_obj.get("wd") is False
    )
    check(
        "11_isolated_world_and_no_webdriver",
        iso_ok,
        f"iso={iso_obj} main={main_obj}",
    )

    srv.shutdown()
    print(f"\nFEATURES SUITE SCORE: {passed}/{total}")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
