# The fastest release build

    bench/pgo/build.sh OUT                # <0.15s no-op, 1-pass reuse of cached .profdata, or fast 2-pass train
    PGO_RETRAIN=1 bench/pgo/build.sh OUT  # fresh 2-pass PGO (zero-Blood IR-replay when tree IR is captured)
    FORCE_REBUILD=1 bench/pgo/build.sh OUT # force relink even when OUT matches the build stamp
    bench/pgo/build.sh OUT PROFILE        # 1-pass build with an explicit profile path

ThinLTO lets small functions of one package be inlined in another. Blood
0.0.21 emits real calls for them otherwise, even with `@inline(always)`:
1,162 call sites of eight one-line accessors in the plain release build,
12 of them in the interpreter's dispatch loop. The profile then says which
paths are hot. `train.mjs` collects it on public material only: 500 pages of
the generated corpus, React, Vue, jQuery and lodash mounted under a generated
stylesheet of 3,000 rules with forced reads, `tests/bench/rows.html`, and the
JavaScript kernels. It fails when one of its own pages reports an error. No
recordings take part.

## How the Fast 2-Pass PGO Pipeline Works (Zero Quality Loss)

1. **Single-Frontend IR-Replay (`bench/pgo/replay_pass2.py`):** Blood emits byte-identical
   LLVM IR (`.ll`) between Pass 1 and Pass 2. `tools/order/clang` captures content-addressed
   shards via zero-copy hardlinks into `.blood/pgo/ir-store`. Pass 2 replays directly through
   Clang + ThinLTO + symbol ordering with LPT (largest-shard-first) scheduling — eliminating
   the entire second 14 GB Blood frontend pass.
2. **Zero-Blood Retraining on the Same Tree:** When `PGO_RETRAIN=1` runs on a commit whose IR
   is already captured (`captured_hash == tree_hash`), BOTH Pass 1 (`--mode gen`) and Pass 2
   (`--mode use`) replay directly from `.blood/pgo/ir-store` with **zero Blood invocations**.
3. **12×–250× Faster Throwaway Pass-1 Link (100% Identical PGO Hashes):**
   LLVM IR PGO (`-O3 -fprofile-generate`) freezes all 37,075 function CFG hashes before
   link-time code generation:
   - **Linux (`lld`):** Pass 1 uses ThinLTO with `-Wl,--lto-O0 -Wl,--lto-CGO0` (verified
     37,075/37,075 identical hashes and 0% hot-count delta vs `--lto-O2 --lto-CGO2`),
     cutting Pass-1 link from ~155 s to ~13 s cold / ~3.3 s warm.
   - **macOS (`ld64`):** Pass 1 uses `-O3` no-LTO (`PGO_GEN_LTO=off`, ~0.5 s link, verified
     37,075/37,075 identical hashes) and Pass 2 automatically upgrades all shards to full
     `-O3 -flto=thin -fprofile-use`. Override with `PGO_GEN_LTO=thin|off`.
4. **Instant No-Op Fingerprint:** `OUT.build-stamp` records `(tree_hash, profdata_sha256,
   functions.txt, BLOOD_CPU, clang, import_limit, import_hot_mult)` so unchanged rebuilds
   exit in `<0.15 s`.
5. **PGO-Aware ThinLTO Import Limits (`tools/order/clang`):** On `-fprofile-use` links (both
   Linux `lld` and macOS `ld64`, full `--lto-O2`), passes `-import-instr-limit=10` and
   `-import-hot-multiplier=40` (hot PGO callsites still import up to 400 instructions while
   cold/unprofiled functions stop absorbing cross-module bloat), cutting cold ThinLTO link
   time **−31.9%** (`186.4s → 127.0s`) and binary size **−688 KB** with no runtime regression.
   Override with `THINLTO_IMPORT_LIMIT` / `THINLTO_IMPORT_HOT_MULT`.
6. **Shared Build Helper & Memo-Cache Self-Healing (`scripts/build-env.sh`):** One POSIX helper
   centralizes CPU/RAM sizing (keeping `BLOOD_JOBS` aligned with CPUs rather than throttling to
   `2`, which slowed frontend/emit 43–60% without lowering Blood's RAM peak), Clang resolution,
   and automatic reset of bloated `k2-cache/build/memo.{pack,a}` (>512 MiB / >64 MiB),
   preventing Blood 0.0.21's single-thread stall. Override with `BLOOD_KEEP_MEMO=1`.
7. **Lean Post-Link ThinLTO Pass Pipeline (`tools/order/clang`, Linux `lld`):** On `-fprofile-use`
   links, since `clang -O3 -flto=thin` already ran the full pre-link optimization pipeline, passes
   a curated `--lto-newpm-passes` via `-Xlinker` (keeping `pgo-icall-prom`, `always-inline`,
   `cgscc(inline + sroa/early-cse/jump-threading/correlated-propagation/instcombine/simplifycfg/gvn/adce/dse/tailcallelim)`,
   `slp-vectorizer`, `cg-profile`, and `rel-lookup-table-converter` with full `--lto-O2 --lto-CGO2`,
   while dropping OpenMP/coro/lowertypetests, `devirt<4>`, `ipsccp`/`cvp`, and duplicate
   `instcombine`/`jump-threading` passes). Measured cold `lld` link drops another **−18.2%**
   (`127.0s → 103.9s`, **−44.3% vs `186.4s`** original) and binary size shrinks another **−226 KB**
   with zero runtime regression. Override with `THINLTO_FULL_PM=1` or `THINLTO_PM_PASSES=...`.

An old profile stays useful: functions are matched by name, and those that
changed since are compiled without it. Make a new one (`PGO_RETRAIN=1`)
after large changes or when hot functions change.

Measured at b5835864 against main 1ba69338, user-mode hardware counters:

| | instructions | cycles |
|---|---:|---:|
| 25 JavaScript kernels in the browser, geometric mean, code alone | 0.86 | 0.88 |
| the same, with this build (measured one commit earlier) | 0.80 | 0.70 |
| 22 script-heavy recorded pages, sum of medians, code alone | 1.01 | 0.93 |
| the same, with this build (runs of 2) | 0.98 | 0.87 to 0.93 |

The machine should not run two Blood builds concurrently on 16 GB RAM
(Blood peaks around 13–15 GB during frontend/emit; IR-replay peaks under 2.5 GB).
Use `./scripts/install-macos.sh --fast-build` or `--dev` for inner-loop edits,
and `--pgo` / `--pgo-retrain` for releases and speed measurements.
