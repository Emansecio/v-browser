#!/usr/bin/env python3
"""
End-to-end acceptance suite for v-browser v2.2 capabilities:
  1. HTTPS MITM Proxy + Custom CA (--ca-cert / NODE_EXTRA_CA_CERTS) + --ignore-certificate-errors
     + --strict-security with loopback proxy + --block-origin + --timeout-navigation/action
  2. Preload scripts (--init-script, repeatable) running in main world before inline <script>
     (readable with isolated=false, hidden with isolated=true) + fast-fail validation
  3. Full session cookies (set/delete) & Playwright storage_state (get/set/path) hydrating
     HttpOnly cookies + localStorage BEFORE the first goto
  4. Fast single-shot JSON CLI mode (`inspect` / `probe`) capturing dialogs, console,
     network, init-script & eval in JSON, enforcing --no-private SSRF guard, and leaving
     zero orphan processes.
"""
import json
import os
import select
import shutil
import socket
import ssl
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BIN = sys.argv[1] if len(sys.argv) > 1 else "./out/agent-browser"


class McpClient:
    def __init__(self, extra_args=(), env=None):
        full_env = os.environ.copy()
        if env:
            full_env.update(env)
        self.p = subprocess.Popen(
            [BIN, "mcp", *extra_args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=full_env,
        )
        self.id = 0
        r = self.rpc("initialize", {
            "protocolVersion": "2026-07-28",
            "capabilities": {},
            "clientInfo": {"name": "v22-accept", "version": "1"},
        })
        assert "result" in r, f"init failed: {r}"

    def rpc(self, method, params=None):
        self.id += 1
        req = {"jsonrpc": "2.0", "id": self.id, "method": method}
        if params is not None:
            req["params"] = params
        self.p.stdin.write(json.dumps(req) + "\n")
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
        try:
            self.p.stdin.close()
        except Exception:
            pass
        try:
            self.p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait(timeout=5)


def generate_mitm_certs(tmpdir):
    """Generate a self-signed Root CA and a leaf cert for 127.0.0.1/localhost."""
    ca_key = os.path.join(tmpdir, "ca.key")
    ca_crt = os.path.join(tmpdir, "ca.pem")
    srv_key = os.path.join(tmpdir, "srv.key")
    srv_csr = os.path.join(tmpdir, "srv.csr")
    srv_crt = os.path.join(tmpdir, "srv.pem")
    ext_cfg = os.path.join(tmpdir, "ext.cnf")
    with open(ext_cfg, "w") as f:
        f.write(
            "basicConstraints=CA:FALSE\n"
            "keyUsage=digitalSignature,keyEncipherment\n"
            "extendedKeyUsage=serverAuth\n"
            "subjectAltName=IP:127.0.0.1,DNS:localhost\n"
        )
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
         "-keyout", ca_key, "-out", ca_crt, "-days", "2",
         "-subj", "/CN=VBrowser Test MITM Root CA"],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        ["openssl", "req", "-newkey", "rsa:2048", "-nodes",
         "-keyout", srv_key, "-out", srv_csr,
         "-subj", "/CN=127.0.0.1"],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        ["openssl", "x509", "-req", "-in", srv_csr, "-CA", ca_crt, "-CAkey", ca_key,
         "-CAcreateserial", "-out", srv_crt, "-days", "2", "-extfile", ext_cfg],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return ca_crt, srv_crt, srv_key


class LocalMitmProxy:
    """Minimal HTTP/HTTPS CONNECT MITM proxy that terminates TLS with our test CA."""
    def __init__(self, srv_crt, srv_key):
        self.srv_crt = srv_crt
        self.srv_key = srv_key
        self.observed = []
        self.lock = threading.Lock()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.sock.listen(32)
        self.running = True
        self.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.ctx.load_cert_chain(certfile=srv_crt, keyfile=srv_key)
        self.thread = threading.Thread(target=self._accept_loop, daemon=True)
        self.thread.start()

    def _accept_loop(self):
        self.sock.settimeout(0.5)
        while self.running:
            try:
                conn, _ = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle_client, args=(conn,), daemon=True).start()

    def _handle_client(self, conn):
        try:
            conn.settimeout(5.0)
            data = b""
            while b"\r\n\r\n" not in data:
                chunk = conn.recv(4096)
                if not chunk:
                    return
                data += chunk
            head, rest = data.split(b"\r\n\r\n", 1)
            first = head.decode("latin1").split("\r\n")[0]
            parts = first.split(" ")
            if len(parts) < 2:
                return
            method, target = parts[0], parts[1]
            if method == "CONNECT":
                host, port_s = target.rsplit(":", 1)
                port = int(port_s)
                conn.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                tls_conn = self.ctx.wrap_socket(conn, server_side=True)
                try:
                    req = b""
                    while b"\r\n\r\n" not in req:
                        c = tls_conn.recv(4096)
                        if not c:
                            return
                        req += c
                    req_line = req.split(b"\r\n", 1)[0].decode("latin1")
                    req_path = req_line.split(" ")[1] if " " in req_line else "/"
                    with self.lock:
                        self.observed.append(("MITM-HTTPS", f"{host}:{port}{req_path}"))
                    # Forward over TLS to upstream origin (accepting test cert)
                    up_ctx = ssl.create_default_context()
                    up_ctx.check_hostname = False
                    up_ctx.verify_mode = ssl.CERT_NONE
                    with socket.create_connection((host, port), timeout=5.0) as raw_up:
                        with up_ctx.wrap_socket(raw_up, server_hostname=host) as up:
                            up.sendall(req)
                            resp = b""
                            while True:
                                chunk = up.recv(4096)
                                if not chunk:
                                    break
                                resp += chunk
                    tls_conn.sendall(resp)
                finally:
                    try:
                        tls_conn.close()
                    except Exception:
                        pass
            else:
                with self.lock:
                    self.observed.append(("HTTP", target))
                conn.sendall(
                    b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n"
                    b"<!doctype html><html><head><title>Proxied HTTP</title></head><body>ok</body></html>"
                )
        except Exception:
            pass
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def stop(self):
        self.running = False
        try:
            self.sock.close()
        except Exception:
            pass


def start_servers(srv_crt, srv_key):
    seen_cookies = []
    seen_lock = threading.Lock()

    class AppHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            cookie_hdr = self.headers.get("Cookie", "")
            with seen_lock:
                seen_cookies.append((self.path, cookie_hdr))
            if self.path == "/mitm-check":
                body = b"<!doctype html><html><head><title>MITM TLS OK</title></head><body><h1>HTTPS-VIA-MITM-OK</h1></body></html>"
            elif self.path == "/preload-test":
                body = (
                    b"<!doctype html><html><head>"
                    b'<meta http-equiv="Content-Security-Policy" content="default-src \'self\' \'unsafe-inline\'">'
                    b"<title>Preload Test</title></head><body>"
                    b"<div id='out'>ready</div>"
                    b"<script>"
                    b"if (window.__CLIENT_INTEL__) { window.__CLIENT_INTEL__.order.push('inline-page'); }"
                    b"history.pushState({p:1}, '', '/spa-dashboard');"
                    b"window.dispatchEvent(new MessageEvent('message', { data: 'hello-msg' }));"
                    b"</script></body></html>"
                )
            elif self.path == "/session-check":
                safe_hdr = cookie_hdr.replace("&", "&amp;").replace("<", "&lt;")
                body = (
                    f"<!doctype html><html><head><title>Session Check</title></head><body>"
                    f"<div id='srv-cookie'>{safe_hdr}</div>"
                    f"<div id='js-cookie'></div>"
                    f"<div id='ls-val'></div>"
                    f"<script>"
                    f"document.getElementById('js-cookie').textContent = document.cookie;"
                    f"document.getElementById('ls-val').textContent = localStorage.getItem('jwt_token') || '';"
                    f"localStorage.setItem('from_page', 'written-by-js');"
                    f"</script></body></html>"
                ).encode()
            elif self.path == "/inspect-fixture":
                body = (
                    b"<!doctype html><html><head><title>Inspect Fixture</title></head><body>"
                    b"<h1>Inspect Fixture</h1>"
                    b"<script>"
                    b"alert('dialog-ok');"
                    b"confirm('confirm-ok');"
                    b"console.warn('warn-1');"
                    b"console.error('err-1');"
                    b"fetch('/api/ping').then(r => r.json()).then(d => { window.__API_DATA__ = d; });"
                    b"</script></body></html>"
                )
            elif self.path == "/api/ping":
                body = b'{"pong":true,"ts":42}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("X-Probe-Hdr", "verified")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)
                return
            elif self.path == "/fast":
                body = b"<!doctype html><html><head><title>Fast</title></head><body><p>ok</p></body></html>"
            else:
                body = b"<!doctype html><html><head><title>Not Found</title></head><body>404</body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)

    http_srv = ThreadingHTTPServer(("127.0.0.1", 0), AppHandler)
    http_port = http_srv.server_address[1]
    threading.Thread(target=http_srv.serve_forever, daemon=True).start()

    https_srv = ThreadingHTTPServer(("127.0.0.1", 0), AppHandler)
    https_port = https_srv.server_address[1]
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=srv_crt, keyfile=srv_key)
    https_srv.socket = ctx.wrap_socket(https_srv.socket, server_side=True)
    threading.Thread(target=https_srv.serve_forever, daemon=True).start()

    return http_srv, http_port, https_srv, https_port, seen_cookies


def main():
    tmpdir = tempfile.mkdtemp(prefix="vbrowser_v22_")
    passed = 0
    total = 8

    def check(name, cond, detail=""):
        nonlocal passed
        if cond:
            passed += 1
            print(f"  [PASS] {name:36s} {detail}")
        else:
            print(f"  [FAIL] {name:36s} {detail}")

    try:
        ca_crt, srv_crt, srv_key = generate_mitm_certs(tmpdir)
        proxy = LocalMitmProxy(srv_crt, srv_key)
        http_srv, http_port, https_srv, https_port, seen_cookies = start_servers(srv_crt, srv_key)
        http_base = f"http://127.0.0.1:{http_port}"
        https_base = f"https://127.0.0.1:{https_port}"
        proxy_url = f"http://127.0.0.1:{proxy.port}"

        # ── Test 1a: HTTPS MITM Proxy + --ca-cert ──
        proxy.observed.clear()
        m = McpClient((
            "--no-spare",
            f"--proxy-server={proxy_url}",
            "--proxy-bypass=<-loopback>",
            f"--ca-cert={ca_crt}",
            "--timeout-navigation=10000",
            "--timeout-action=5000",
        ))
        ok_ca, txt_ca, _ = m.call("goto", {"url": f"{https_base}/mitm-check"})
        ok_ev, txt_ev, _ = m.call("evaluate", {"expression": "document.querySelector('h1')?.textContent"})
        m.close()
        saw_mitm_ca = any(kind == "MITM-HTTPS" and "/mitm-check" in target for kind, target in proxy.observed)
        check(
            "1a_mitm_https_ca_cert",
            ok_ca and ok_ev and "HTTPS-VIA-MITM-OK" in txt_ev and saw_mitm_ca,
            f"ok={ok_ca} h1={txt_ev.strip()} observed={len(proxy.observed)}",
        )

        # ── Test 1b: NODE_EXTRA_CA_CERTS + --ignore-certificate-errors + TLS reject by default ──
        proxy.observed.clear()
        m_env = McpClient(
            ("--no-spare", f"--proxy-server={proxy_url}", "--proxy-bypass=<-loopback>"),
            env={"NODE_EXTRA_CA_CERTS": ca_crt},
        )
        ok_env, _, _ = m_env.call("goto", {"url": f"{https_base}/mitm-check"})
        m_env.close()

        m_ign = McpClient(("--no-spare", f"--proxy-server={proxy_url}", "--proxy-bypass=<-loopback>", "--ignore-certificate-errors"))
        ok_ign, _, _ = m_ign.call("goto", {"url": f"{https_base}/mitm-check"})
        m_ign.close()

        m_def = McpClient(("--no-spare", f"--proxy-server={proxy_url}", "--proxy-bypass=<-loopback>"))
        ok_def, txt_def, _ = m_def.call("goto", {"url": f"{https_base}/mitm-check"})
        m_def.close()

        check(
            "1b_env_ca_and_ignore_cert_errors",
            ok_env and ok_ign and (not ok_def),
            f"NODE_EXTRA_CA_CERTS={ok_env} ignore_cert_errs={ok_ign} untrusted_rejected={not ok_def}",
        )

        # ── Test 1c: --strict-security + loopback proxy + --block-origin ──
        m_blk = McpClient((
            "--no-spare",
            "--strict-security",
            f"--proxy-server={proxy_url}",
            "--proxy-bypass=<-loopback>",
            f"--ca-cert={ca_crt}",
            "--block-origin=169.254.169.254;blocked.local",
        ))
        # In --strict-security, private destinations (127.0.0.1 / 169.254.169.254) must be blocked post-DNS
        ok_priv, txt_priv, _ = m_blk.call("goto", {"url": f"{https_base}/mitm-check"})
        ok_meta, txt_meta, _ = m_blk.call("goto", {"url": "http://169.254.169.254/latest/meta-data/"})
        m_blk.close()

        # Also test --block-origin without --strict-security (allows 127.0.0.1, blocks 169.254.169.254)
        m_bo = McpClient(("--no-spare", "--block-origin=169.254.169.254"))
        ok_local, _, _ = m_bo.call("goto", {"url": f"{http_base}/fast"})
        ok_bo, txt_bo, _ = m_bo.call("goto", {"url": "http://169.254.169.254/"})
        m_bo.close()

        check(
            "1c_strict_ssrf_and_block_origin",
            (not ok_priv) and (not ok_meta) and ok_local and (not ok_bo),
            f"strict_priv_blocked={not ok_priv} strict_meta_blocked={not ok_meta} local_ok={ok_local} bo_blocked={not ok_bo}",
        )

        # ── Test 2: --init-script (repeatable, main world before inline script, isolated eval invisible) ──
        init_a = os.path.join(tmpdir, "init_a.js")
        init_b = os.path.join(tmpdir, "init_b.js")
        with open(init_a, "w") as f:
            f.write(
                "window.__CLIENT_INTEL__ = { order: ['preload-a'], routes: [], messages: [], csp: [], "
                "summary() { return { order: this.order, routes: this.routes, messages: this.messages, csp: Array.from(document.querySelectorAll('meta[http-equiv=\"Content-Security-Policy\"]')).map(m => m.content) }; } };\n"
                "const _ps = history.pushState.bind(history);\n"
                "history.pushState = function(s, t, u) { window.__CLIENT_INTEL__.routes.push(String(u)); return _ps(s, t, u); };\n"
                "window.addEventListener('message', e => { window.__CLIENT_INTEL__.messages.push(String(e.data)); });\n"
            )
        with open(init_b, "w") as f:
            f.write("window.__CLIENT_INTEL__.order.push('preload-b');\n")

        m_pre = McpClient(("--no-spare", f"--init-script={init_a}", f"--init-script={init_b}"))
        ok_g, _, _ = m_pre.call("goto", {"url": f"{http_base}/preload-test"})
        ok_mw, txt_mw, _ = m_pre.call("evaluate", {"expression": "window.__CLIENT_INTEL__?.summary()", "isolated": False})
        ok_iso, txt_iso, _ = m_pre.call("evaluate", {"expression": "typeof window.__CLIENT_INTEL__", "isolated": True})
        m_pre.close()

        # Startup validation: missing --init-script fails fast
        bad_pre = subprocess.run(
            [BIN, "mcp", "--init-script=/nonexistent/missing_preload.js"],
            capture_output=True, text=True, timeout=5,
        )
        mw_data = json.loads(txt_mw) if ok_mw and txt_mw.strip().startswith("{") else {}
        pre_ok = (
            ok_g
            and mw_data.get("order") == ["preload-a", "preload-b", "inline-page"]
            and "/spa-dashboard" in mw_data.get("routes", [])
            and "hello-msg" in mw_data.get("messages", [])
            and len(mw_data.get("csp", [])) == 1
            and ok_iso and "undefined" in txt_iso
            and bad_pre.returncode != 0
        )
        check(
            "2_init_script_main_vs_isolated",
            pre_ok,
            f"order={mw_data.get('order')} routes={mw_data.get('routes')} iso={txt_iso.strip()} bad_rc={bad_pre.returncode}",
        )

        # ── Test 3: cookies set/delete + storage_state get/set BEFORE goto ──
        seen_cookies.clear()
        state_file = os.path.join(tmpdir, "state.json")
        m_ss = McpClient(("--no-spare",))
        ok_cs, txt_cs, _ = m_ss.call("cookies", {
            "action": "set",
            "cookies": [{"name": "auth_sid", "value": "httponly-secret-42", "url": http_base, "httpOnly": True}],
        })
        ok_ss_set, txt_ss_set, _ = m_ss.call("storage_state", {
            "action": "set",
            "state": {
                "cookies": [{"name": "pref", "value": "dark", "url": http_base}],
                "origins": [{"origin": http_base, "localStorage": [{"name": "jwt_token", "value": "eyJ.hydrated"}]}],
            },
        })
        ok_sg, _, _ = m_ss.call("goto", {"url": f"{http_base}/session-check"})
        ok_se, txt_se, _ = m_ss.call("evaluate", {
            "expression": "({ srv: document.getElementById('srv-cookie').textContent, js: document.getElementById('js-cookie').textContent, ls: document.getElementById('ls-val').textContent })"
        })
        ok_get, txt_get, _ = m_ss.call("storage_state", {"action": "get"})
        ok_save, _, _ = m_ss.call("storage_state", {"action": "get", "path": state_file})
        ok_del, txt_del, _ = m_ss.call("cookies", {"action": "delete", "name": "pref", "domain": "127.0.0.1"})
        ok_lst, txt_lst, _ = m_ss.call("cookies", {"action": "list"})
        m_ss.close()

        se_obj = json.loads(txt_se) if ok_se and txt_se.strip().startswith("{") else {}
        exported = json.loads(txt_get) if ok_get and txt_get.strip().startswith("{") else {}
        first_req_hdr = next((hdr for path, hdr in seen_cookies if path == "/session-check"), "")
        exported_ck_names = {c.get("name") for c in exported.get("cookies", [])}
        exported_ls = {
            item["name"]: item["value"]
            for orig in exported.get("origins", [])
            for item in orig.get("localStorage", [])
        }
        ss_ok = (
            ok_cs and ok_ss_set and ok_sg and ok_get and ok_save and ok_del and ok_lst
            and "auth_sid=httponly-secret-42" in first_req_hdr
            and "pref=dark" in first_req_hdr
            and "auth_sid" not in se_obj.get("js", "")
            and se_obj.get("ls") == "eyJ.hydrated"
            and {"auth_sid", "pref"}.issubset(exported_ck_names)
            and exported_ls.get("jwt_token") == "eyJ.hydrated"
            and exported_ls.get("from_page") == "written-by-js"
            and os.path.exists(state_file)
            and "auth_sid" in txt_lst and "pref" not in txt_lst
        )
        check(
            "3_cookies_and_storage_state",
            ss_ok,
            f"first_hdr={first_req_hdr!r} ls={se_obj.get('ls')!r} exported_ls={exported_ls}",
        )

        # ── Test 4a: Single-shot `inspect` capturing dialogs, console, network, init-script, storage-state, eval ──
        probe_init = os.path.join(tmpdir, "probe_init.js")
        with open(probe_init, "w") as f:
            f.write("window.__PROBE_HOOK__ = 'armed';\n")
        probe_state = os.path.join(tmpdir, "probe_state.json")
        with open(probe_state, "w") as f:
            json.dump({
                "cookies": [{"name": "probe_ck", "value": "v1", "url": http_base, "httpOnly": True}],
                "origins": [{"origin": http_base, "localStorage": [{"name": "probe_key", "value": "hydrated-ok"}]}],
            }, f)

        r_ins = subprocess.run(
            [
                BIN, "inspect",
                "--wait-until=networkidle0",
                f"--init-script={probe_init}",
                f"--storage-state={probe_state}",
                "--timeout=5000",
                "--script", "({ hook: window.__PROBE_HOOK__, ls: localStorage.getItem('probe_key'), api: window.__API_DATA__ })",
                f"{http_base}/inspect-fixture",
            ],
            capture_output=True, text=True, timeout=15,
        )
        ins_data = json.loads(r_ins.stdout) if r_ins.stdout.strip().startswith("{") else {}
        dlgs = ins_data.get("dialogs", [])
        cons = ins_data.get("console", [])
        nets = ins_data.get("network", [])
        ev = ins_data.get("eval") or {}
        ins_ok = (
            r_ins.returncode == 0
            and ins_data.get("status") == 200
            and any(d.get("type") == "alert" and d.get("message") == "dialog-ok" for d in dlgs)
            and any(d.get("type") == "confirm" and d.get("message") == "confirm-ok" for d in dlgs)
            and any(c.get("level") == "warn" and "warn-1" in c.get("text", "") for c in cons)
            and any(c.get("level") == "error" and "err-1" in c.get("text", "") for c in cons)
            and any("/api/ping" in n.get("url", "") and n.get("status") == 200 for n in nets)
            and ev.get("hook") == "armed"
            and ev.get("ls") == "hydrated-ok"
            and (ev.get("api") or {}).get("pong") is True
            and ins_data.get("error") is None
        )
        check(
            "4a_inspect_json_telemetry",
            ins_ok,
            f"rc={r_ins.returncode} dlgs={len(dlgs)} cons={len(cons)} net={len(nets)} eval={ev}",
        )

        # ── Test 4b: Single-shot `probe` alias + --no-private SSRF guard (127.0.0.1 & 169.254.169.254) ──
        r_ssrf1 = subprocess.run(
            [BIN, "probe", "--no-private", "--timeout=3000", f"{http_base}/fast"],
            capture_output=True, text=True, timeout=10,
        )
        r_ssrf2 = subprocess.run(
            [BIN, "probe", "--no-private", "--timeout=3000", "http://169.254.169.254/latest/meta-data/"],
            capture_output=True, text=True, timeout=10,
        )
        j1 = json.loads(r_ssrf1.stdout) if r_ssrf1.stdout.strip().startswith("{") else {}
        j2 = json.loads(r_ssrf2.stdout) if r_ssrf2.stdout.strip().startswith("{") else {}
        ssrf_ok = (
            r_ssrf1.returncode == 4 and bool(j1.get("error"))
            and r_ssrf2.returncode == 4 and bool(j2.get("error"))
        )
        check(
            "4b_probe_no_private_ssrf_guard",
            ssrf_ok,
            f"loopback_rc={r_ssrf1.returncode} err1={j1.get('error')!r} meta_rc={r_ssrf2.returncode} err2={j2.get('error')!r}",
        )

        # ── Test 4c: Single-shot `inspect` latency & zero orphan processes ──
        times = []
        for _ in range(5):
            t0 = time.perf_counter()
            r = subprocess.run(
                [BIN, "inspect", "--wait-until=domcontentloaded", f"{http_base}/fast"],
                capture_output=True, text=True, timeout=10,
            )
            dt = (time.perf_counter() - t0) * 1000.0
            assert r.returncode == 0
            times.append(dt)
        med_ms = statistics.median(times)
        # Check no leftover agent-browser processes remain after exit (exact comm match, capped at 15 chars on Linux)
        pg = subprocess.run(["pgrep", "-x", os.path.basename(BIN)[:15]], capture_output=True, text=True)
        orphans = [p for p in pg.stdout.strip().splitlines() if p.strip()]
        check(
            "4c_inspect_speed_and_no_orphans",
            med_ms < 50.0 and len(orphans) == 0,
            f"median={med_ms:.1f}ms (runs={[round(t,1) for t in times]}) orphans={len(orphans)}",
        )

        proxy.stop()
        http_srv.shutdown()
        https_srv.shutdown()
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    print(f"\nHunt / v2.2 Acceptance Suite: {passed}/{total} passed")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
