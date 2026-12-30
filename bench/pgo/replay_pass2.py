#!/usr/bin/env python3
"""Single-Frontend PGO IR Replay Driver (Pass 1 & Pass 2).

Blood emits 100% byte-identical LLVM IR (.ll), native C (.c), and metadata (.rosetta.o)
between Pass 1 (-fprofile-generate) and Pass 2 (-fprofile-use). Replaying the captured
IR shards directly through Clang + tools/order/clang eliminates redundant 14-15 GB Blood
compiler invocations while producing an identical ThinLTO + PGO + symbol-ordered binary:

  --mode use (default): Replays Pass 2 (-O3 -flto=thin -fprofile-use + symbol ordering),
                        automatically upgrading no-LTO Pass-1 captures to full ThinLTO.
  --mode gen:           Replays Pass 1 (-O3 -fprofile-generate) for zero-Blood retraining
                        when the source tree hash matches the already-captured IR store.

Exit codes:
  0   Success
  10  Incomplete IR capture (caller may fall back to `blood build`)
  1+  Compilation or linker error
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

_HEX_CHARS = frozenset("0123456789abcdefABCDEF")


def is_content_addressed_shard(base: str) -> bool:
    """Return True for Blood's immutable content-addressed shards (`o<64hex>.o`)."""
    return (
        len(base) == 67
        and base.startswith("o")
        and base.endswith(".o")
        and ".rosetta." not in base
        and all(c in _HEX_CHARS for c in base[1:65])
    )


def sha256_file(path: Path) -> bytes:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.digest()


def read_args0(path: Path) -> list[str]:
    raw = path.read_bytes()
    if raw.endswith(b"\0"):
        raw = raw[:-1]
    if not raw:
        return []
    return [part.decode("utf-8", errors="surrogateescape") for part in raw.split(b"\0")]


def find_captured_source(ir_store: Path, obj_name: str) -> Path | None:
    for ext in (".ll", ".c", ".S", ".s"):
        cand = ir_store / f"{obj_name}{ext}"
        if cand.is_file():
            return cand
    return None


def _locate_src_idx(orig_args: list[str], src_path: Path) -> int:
    if "--" in orig_args:
        dd = orig_args.index("--")
        if dd + 1 < len(orig_args):
            return dd + 1
    for idx in range(len(orig_args) - 1, -1, -1):
        a = orig_args[idx]
        if not a.startswith("-") and a.endswith(src_path.suffix):
            return idx
    raise ValueError(f"could not locate source file in argv for {src_path.name}")


def build_compile_argv(
    real_cc: str,
    orig_args: list[str],
    src_path: Path,
    out_path: Path,
    mode: str,
    profdata: Path | None,
    gen_profdir: Path | None,
    want_lto: bool,
) -> tuple[list[str], list[str]]:
    """Rewrite a captured `clang -c` argv for Pass-1 (`gen`) or Pass-2 (`use`).

    Returns (full_cmd, cache_signature_flags).
    """
    src_idx = _locate_src_idx(orig_args, src_path)

    if mode == "use":
        assert profdata is not None
        pgo_flags = [
            f"-fprofile-use={profdata}",
            "-Wno-error=profile-instr-out-of-date",
            "-Wno-error=profile-instr-unprofiled",
            "-Wno-error=backend-plugin",
            "-Wno-profile-instr-out-of-date",
            "-Wno-profile-instr-unprofiled",
        ]
        pgo_sig_flags = pgo_flags[1:]
    else:
        assert gen_profdir is not None
        pgo_flags = [f"-fprofile-generate={gen_profdir}"]
        pgo_sig_flags = [f"-fprofile-generate={gen_profdir}"]

    pgo_warn_set = {
        "-Wno-error=profile-instr-out-of-date",
        "-Wno-error=profile-instr-unprofiled",
        "-Wno-error=backend-plugin",
        "-Wno-profile-instr-out-of-date",
        "-Wno-profile-instr-unprofiled",
    }

    cmd = [real_cc]
    sig_flags: list[str] = [real_cc, f"mode={mode}", f"lto={int(want_lto)}"]
    i = 0
    inserted_pgo = False
    has_lto_flag = False
    while i < len(orig_args):
        a = orig_args[i]
        if i == src_idx:
            cmd.append(str(src_path))
            i += 1
            continue
        if a == "-o" and i + 1 < len(orig_args):
            cmd.extend(["-o", str(out_path)])
            i += 2
            continue
        if a in pgo_warn_set:
            i += 1
            continue
        if a == "-mllvm" and i + 1 < len(orig_args) and orig_args[i + 1] == "-pgo-warn-missing-function":
            i += 2
            continue
        if a.startswith("-flto"):
            if want_lto:
                if not has_lto_flag:
                    cmd.append("-flto=thin")
                    sig_flags.append("-flto=thin")
                    has_lto_flag = True
            i += 1
            continue
        if (
            a.startswith("-fprofile-generate")
            or a.startswith("-fprofile-instr-generate")
            or a.startswith("-fprofile-use")
            or a.startswith("-fprofile-instr-use")
        ):
            if not inserted_pgo:
                cmd.extend(pgo_flags)
                sig_flags.extend(pgo_sig_flags)
                inserted_pgo = True
            i += 1
            continue
        cmd.append(a)
        sig_flags.append(a)
        i += 1

    insert_at = cmd.index("--") if "--" in cmd else len(cmd)
    if want_lto and not has_lto_flag:
        cmd.insert(insert_at, "-flto=thin")
        sig_flags.append("-flto=thin")
        insert_at += 1
    if not inserted_pgo:
        cmd[insert_at:insert_at] = pgo_flags
        sig_flags.extend(pgo_sig_flags)

    return cmd, sig_flags


def build_link_argv(
    linker_wrapper: str,
    orig_link_args: list[str],
    rsp_file: Path,
    out_bin: Path,
    mode: str,
    profdata: Path | None,
    gen_profdir: Path | None,
    want_lto: bool,
) -> list[str]:
    """Rewrite captured link argv for Pass-1 (`gen`) or Pass-2 (`use`)."""
    cmd = [linker_wrapper]
    i = 0
    n = len(orig_link_args)
    replaced_pgo = False
    has_lto_flag = False
    pgo_link_flag = f"-fprofile-use={profdata}" if mode == "use" else f"-fprofile-generate={gen_profdir}"

    while i < n:
        a = orig_link_args[i]
        if a == "-o" and i + 1 < n:
            cmd.extend(["-o", str(out_bin)])
            i += 2
            continue
        if a.startswith("@") and a.endswith(".rsp"):
            cmd.append(f"@{rsp_file}")
            i += 1
            continue
        if a.startswith("-flto"):
            if want_lto and not has_lto_flag:
                cmd.append("-flto=thin")
                has_lto_flag = True
            i += 1
            continue
        if (
            a.startswith("-fprofile-generate")
            or a.startswith("-fprofile-instr-generate")
            or a.startswith("-fprofile-use")
            or a.startswith("-fprofile-instr-use")
        ):
            if not replaced_pgo:
                cmd.append(pgo_link_flag)
                replaced_pgo = True
            i += 1
            continue
        # Strip ThinLTO cache/job flags injected by Blood so tools/order/clang
        # applies the isolated cache dir & right-sized thread count cleanly.
        if a == "-Xlinker" and i + 1 < n:
            nxt = orig_link_args[i + 1]
            if (
                nxt.startswith("--thinlto-cache-dir=")
                or nxt.startswith("--thinlto-cache-policy=")
                or nxt.startswith("--thinlto-jobs=")
            ):
                i += 2
                continue
            if nxt in ("-cache_path_lto", "-prune_interval_lto", "-prune_after_lto", "-cache_size_lto"):
                if i + 3 < n and orig_link_args[i + 2] == "-Xlinker":
                    i += 4
                    continue
            if nxt == "-mllvm" and i + 3 < n and orig_link_args[i + 2] == "-Xlinker":
                if orig_link_args[i + 3].startswith("-threads="):
                    i += 4
                    continue
        if (
            a.startswith("-Wl,--thinlto-cache-dir=")
            or a.startswith("-Wl,--thinlto-cache-policy=")
            or a.startswith("-Wl,--thinlto-jobs=")
            or a.startswith("-Wl,-cache_path_lto,")
            or a.startswith("-Wl,-mllvm,-threads=")
        ):
            i += 1
            continue
        cmd.append(a)
        i += 1

    if want_lto and not has_lto_flag:
        cmd.append("-flto=thin")
    if not replaced_pgo:
        cmd.append(pgo_link_flag)
    return cmd


def prune_obj_cache(obj_cache: Path, prefix: str, max_files: int = 900, keep_files: int = 780) -> None:
    try:
        entries = [p for p in obj_cache.glob(f"{prefix}*.o") if p.is_file()]
        if len(entries) <= max_files:
            return
        entries.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        for old in entries[keep_files:]:
            try:
                old.unlink()
            except OSError:
                pass
    except OSError:
        pass


def main() -> int:
    ap = argparse.ArgumentParser(description="Replay PGO Pass-1 or Pass-2 compilation from captured Blood IR.")
    ap.add_argument("--mode", choices=("use", "gen"), default="use")
    ap.add_argument("--ir-store", required=True, type=Path)
    ap.add_argument("--link-capture", required=True, type=Path)
    ap.add_argument("--profdata", type=Path, default=None)
    ap.add_argument("--gen-profdir", type=Path, default=None)
    ap.add_argument("--gen-lto", choices=("thin", "off", "auto"), default="auto")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--real-cc", required=True)
    ap.add_argument("--linker-wrapper", required=True)
    ap.add_argument("--thinlto-cache", required=True, type=Path)
    ap.add_argument("--obj-cache", required=True, type=Path)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--lto-jobs", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--order-refresh", default="1")
    args = ap.parse_args()

    t0 = time.monotonic()
    rsp_file = args.link_capture / "link.rsp"
    link_args0 = args.link_capture / "link.args0"
    if not rsp_file.is_file() or not link_args0.is_file():
        print("pgo-replay: missing link capture; falling back", file=sys.stderr)
        return 10

    if args.mode == "use":
        if args.profdata is None or not args.profdata.is_file():
            print("pgo-replay: missing profdata; falling back", file=sys.stderr)
            return 10
        want_lto = True
        cache_prefix = "p2_"
        prof_digest = sha256_file(args.profdata)
    else:
        if args.gen_profdir is None:
            print("pgo-replay: missing --gen-profdir for --mode gen", file=sys.stderr)
            return 2
        args.gen_profdir.mkdir(parents=True, exist_ok=True)
        if args.gen_lto == "auto":
            # Linux lld supports --lto-O0 --lto-CGO0 (12x faster Pass-1 ThinLTO link);
            # macOS ld64 does not, so no-LTO -O3 (0.5s link, 100% identical CFG hashes) wins there.
            want_lto = platform.system() != "Darwin"
        else:
            want_lto = args.gen_lto == "thin"
        cache_prefix = "p1_"
        prof_digest = hashlib.sha256(f"gen:{args.gen_profdir.resolve()}:{int(want_lto)}".encode()).digest()

    rsp_items = [line.strip() for line in rsp_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rsp_items:
        print("pgo-replay: empty link.rsp; falling back", file=sys.stderr)
        return 10

    args.obj_cache.mkdir(parents=True, exist_ok=True)
    args.thinlto_cache.mkdir(parents=True, exist_ok=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)

    now = time.time()
    # (src_size_for_lpt, idx, cmd, tmp_o, final_o)
    compile_tasks: list[tuple[int, int, list[str], Path, Path]] = []
    replay_objects: list[str] = [""] * len(rsp_items)
    cache_hits = 0

    for idx, item in enumerate(rsp_items, 1):
        base = os.path.basename(item)
        args0_path = args.ir_store / f"{base}.args0"
        src_path = find_captured_source(args.ir_store, base)
        if args0_path.is_file() and src_path is not None:
            orig_c_args = read_args0(args0_path)
            src_size = src_path.stat().st_size
            _, sig_flags = build_compile_argv(
                args.real_cc,
                orig_c_args,
                src_path,
                Path("__OUT__"),
                args.mode,
                args.profdata,
                args.gen_profdir,
                want_lto,
            )
            h = hashlib.sha256()
            h.update(b"pgo-replay-v2\0")
            h.update(prof_digest)
            h.update(b"\0")
            if is_content_addressed_shard(base) and src_path.suffix == ".ll":
                # Blood's shard filename (`o<64hex>.o`) already embeds the content SHA-256;
                # avoid re-reading 650 MB of .ll text in serial Python on every replay.
                h.update(f"ca:{base}:{src_size}".encode("ascii"))
            else:
                h.update(sha256_file(src_path))
            h.update(b"\0")
            h.update("\0".join(sig_flags).encode("utf-8", errors="surrogateescape"))
            cached_o = args.obj_cache / f"{cache_prefix}{h.hexdigest()}.o"
            replay_objects[idx - 1] = str(cached_o)
            if cached_o.is_file() and cached_o.stat().st_size > 0:
                try:
                    os.utime(cached_o, (now, now))
                except OSError:
                    pass
                cache_hits += 1
            else:
                tmp_o = args.obj_cache / f".tmp.{os.getpid()}.{idx}.o"
                cmd, _ = build_compile_argv(
                    args.real_cc,
                    orig_c_args,
                    src_path,
                    tmp_o,
                    args.mode,
                    args.profdata,
                    args.gen_profdir,
                    want_lto,
                )
                compile_tasks.append((src_size, idx, cmd, tmp_o, cached_o))
        else:
            extra_obj = args.link_capture / "extra" / f"{idx}-{base}"
            # Never silently link a stale PGO bitcode shard (`o<64hex>.o`)
            if not extra_obj.is_file() or is_content_addressed_shard(base):
                print(f"pgo-replay: missing captured IR for {base}; falling back", file=sys.stderr)
                return 10
            replay_objects[idx - 1] = str(extra_obj)

    t_compile0 = time.monotonic()
    if compile_tasks:
        # LPT (Largest-Processing-Time-First) scheduling starts multi-MB shards first
        # so no giant shard creates a single-core straggler tail at the end of compilation.
        compile_tasks.sort(key=lambda t: t[0], reverse=True)
        workers = max(1, args.jobs)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            fut_map = {
                pool.submit(subprocess.run, cmd, capture_output=True, text=True): (tmp_o, final_o)
                for _, _, cmd, tmp_o, final_o in compile_tasks
            }
            for fut in as_completed(fut_map):
                tmp_o, final_o = fut_map[fut]
                res = fut.result()
                if res.returncode != 0:
                    try:
                        tmp_o.unlink(missing_ok=True)
                    except OSError:
                        pass
                    sys.stderr.write(res.stderr or res.stdout or "clang -c failed\n")
                    return res.returncode or 1
                os.replace(tmp_o, final_o)

    t_compile = time.monotonic() - t_compile0

    with tempfile.TemporaryDirectory(prefix=f"pgo-{args.mode}-link-") as tmp_dir:
        replay_rsp = Path(tmp_dir) / "replay.rsp"
        replay_rsp.write_text("\n".join(replay_objects) + "\n", encoding="utf-8")

        orig_link_args = read_args0(link_args0)
        link_cmd = build_link_argv(
            args.linker_wrapper,
            orig_link_args,
            replay_rsp,
            args.out.resolve(),
            args.mode,
            args.profdata.resolve() if args.profdata is not None else None,
            args.gen_profdir.resolve() if args.gen_profdir is not None else None,
            want_lto,
        )

        env = os.environ.copy()
        env["ORDER_CLANG"] = args.real_cc
        env["THINLTO_CACHE_DIR"] = str(args.thinlto_cache.resolve())
        env["THINLTO_JOBS"] = str(max(1, args.lto_jobs))
        env["BLOOD_LTO"] = "thin" if want_lto else "off"
        env.pop("PGO_IR_STORE", None)
        env.pop("PGO_LINK_CAPTURE", None)
        if args.mode == "use":
            env["ORDER_SKIP"] = "0"
            env["ORDER_REFRESH"] = str(args.order_refresh)
            env.pop("BLOOD_PGO_GENERATE", None)
        else:
            env["ORDER_SKIP"] = "1"
            env["BLOOD_PGO_GENERATE"] = str(args.gen_profdir.resolve())

        t_link0 = time.monotonic()
        link_res = subprocess.run(link_cmd, env=env)
        if link_res.returncode != 0:
            return link_res.returncode
        t_link = time.monotonic() - t_link0

    prune_obj_cache(args.obj_cache, cache_prefix)
    total = time.monotonic() - t0
    tag = "pgo-pass2" if args.mode == "use" else f"pgo-pass1({'thinlto-O0' if want_lto else 'O3-noLTO'})"
    print(
        f"[{tag}] {len(compile_tasks)} compiled, {cache_hits} cached "
        f"(clang={t_compile:.1f}s, link={t_link:.1f}s, total={total:.1f}s)",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
