#!/usr/bin/env python3
"""Optional live check: python3 pkg/tls12/tools/interop.py path/to/v-browser."""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

REFERENCE = Path(__file__).resolve().parents[3] / "research/chrome159-fingerprint-tlspeet.json"
HOSTS = (
    "peet.ws", "example.com", "www.cloudflare.com", "one.one.one.one",
    "github.com", "www.amazon.com", "www.wikipedia.org", "www.google.com",
)


def inspect(browser, url, *args):
    result = subprocess.run([browser, "inspect", url, *args], capture_output=True, timeout=120)
    data = json.loads(result.stdout)
    print(url, data["status"], data.get("title"), flush=True)
    if result.returncode or data["status"] != 200 or data.get("error"):
        raise ValueError(data.get("error") or f"unexpected status {data['status']}")
    return data


def normalize(name):
    return re.sub(r"TLS_GREASE \(0x[0-9a-fA-F]+\)", "GREASE", name)


def fingerprint(data):
    tls = data["tls"]
    extensions = [normalize(e["name"]) for e in tls["extensions"]]
    shares = tls.get("share_lengths") or {
        name: len(bytes.fromhex(value))
        for e in tls["extensions"] for share in e.get("shared_keys", [])
        for name, value in share.items()
    }
    return {
        "ja4": tls["ja4"],
        "peetprint": tls["peetprint"],
        "ciphers": [normalize(c) for c in tls["ciphers"]],
        "extensions": sorted(extensions),
        "extension boundaries": [extensions[0], extensions[-1]],
        "key shares": [(normalize(k), v) for k, v in shares.items()],
        "akamai_fingerprint": data["http2"]["akamai_fingerprint"],
    }


def compare(data, reference):
    expected = fingerprint(reference)
    actual = fingerprint(data)
    # Both clients shuffle the interior. Report the exact order and enforce the
    # invariant positions, membership and multiplicity, including both GREASEs.
    chrome = [normalize(e["name"]) for e in reference["tls"]["extensions"]]
    browser = [normalize(e["name"]) for e in data["tls"]["extensions"]]
    print("Chrome extension order", chrome)
    print("v-browser extension order", browser)
    print("Exact order matches:", chrome == browser)
    failures = []
    for key, value in expected.items():
        if actual[key] != value:
            failures.append(f"{key}: expected {value!r}, got {actual[key]!r}")
        else:
            print("match", key, actual[key])
    return failures


def main(browser):
    failures = []
    for host in HOSTS:
        try:
            inspect(browser, f"https://{host}/")
        except (KeyError, ValueError, subprocess.TimeoutExpired) as error:
            failures.append(f"{host}: {error}")
        time.sleep(2)
    try:
        result = inspect(browser, "https://tls.peet.ws/api/all", "--script", "document.body.innerText")
        failures.extend(compare(json.loads(result["eval"]), json.loads(REFERENCE.read_text())))
    except (KeyError, ValueError, subprocess.TimeoutExpired) as error:
        failures.append(f"tls.peet.ws: {error}")
    if failures:
        sys.exit("\n".join(failures))


if __name__ == "__main__":
    main(sys.argv[1])
