# v-browser / Agent Browser — Technical Engineering Changelog

> **Looking for the high-level overview, 6-browser comparison tables, and quickstart?** See [`README.md`](README.md) and the raw 6-browser benchmark data in [`bench/results/competitor_6browsers.json`](bench/results/competitor_6browsers.json).

An upgraded, macOS-focused AI agent browser built on top of the 360k-LOC Blood native browser engine (`blood-browser`), engineered for **genuine core-engine speed**, **lower memory footprint**, **near-zero execution errors**, and **universal model-agnostic AI tool ergonomics** — with **ZERO media blocking**, **ZERO settle/timeout cuts**, and **100% honest, auditable parity**.

> **Audit Guarantee:** Every benchmark below uses identical flags, identical media/image/font fetching, and identical settle logic (`pkg/engine/web/page.blood`, `page_settle.blood`, and `page_tasks.blood` have **0 lines changed** from stock `blood-browser`).

## Latest Final Release Summary (Rounds 3–5 + 5 Deep Themes + 5 Insights)
- **6-Browser Live Benchmark (`bench/results/competitor_6browsers.json`)**:
  - **Agentic Assertiveness**: **`12/12` (100%)** vs Obscura `7/12`, Lightpanda `5/12`, Crowser `4/12`, Blood Stock `1/12`.
  - **6 Real Websites Total**: **`1,787.7 ms`** vs Blood `1,893.4 ms`, Chrome `5,976.8 ms` (**3.3×**), Obscura `6,421.2 ms` (**3.6×**), Crowser `9,088.8 ms` (**5.1×**).
  - **JS + CSSOM + DOM (`check=42313`)**: **`40.1 ms` wall** (`33.0 ms` solo A/B, **24.6 MB RSS**) vs Obscura `75.0 ms`, Blood `81.7 ms`, Lightpanda `108.4 ms`, Crowser `117.5 ms`, Chrome `836.6 ms`.
  - **MCP Wire Economy & Low-RAM Mode**: `tools/list` = **`12,288 B` (29 tools)** with full JSON Schema + MCP `annotations`, **`2,571 B` (`--compact`, 11 tools)**, **`snapshot({ delta: true })` = `-91.9%` bytes** (`2,064 B -> 164 B`), **`--no-spare` = `31.2 MB` RSS (`-52.1%`)**.
  - **New Capabilities**: Shadow DOM piercing (`>>>`) with `flat_parent` click/fill/hover, dynamic iframe auto-wait (`wait(frame=1)`), `Frames:` manifest in `snapshot`, locator-less iframe keyboard focus (`press("Enter")`), `--profile DIR` cookie + `localStorage` persistence, and single-pass `pointer_hit` click (`0.73 ms` solo) + fast `screenshot` (`3.79 ms` solo).
- **Full Verification Gate**: `1,299/1,299` unit tests across all modified packages (`+120/120` v2 unit tests across `pkg/net`, `pkg/netio`, `pkg/app`, `pkg/engine/web`) · `50/50` `smoke.mjs --js` · `11/11` `tests/agent/features_bench.py` · `29/29` `tests/agent/real_web_stress_bench.py` (13 modern web archetypes + 16 live public sites) · `13/13` `reliability_bench.py` · `14/14` `agentic_resilience_bench.py` (**117/117 end-to-end PASS**).

## v2 / v2.1 Release: Security, Privacy, Identity, Isolated Worlds & Modern Framework Fidelity
All v2/v2.1 additions keep **0 lines changed** in `pkg/engine/web/page.blood`, `page_settle.blood`, and `page_tasks.blood`, add only **`+98.8 KB` (`26.74 MB`)** to the ThinLTO+PGO binary, and show **zero performance/RSS regression** in paired A/B benchmarks against v1 (`eval 0.09 ms -4.3%`, `cold_goto 3.60 ms`, MCP RSS `-3.5%`, `--no-spare` RSS `-4.6%`):
1. **Closed Shadow DOM (`>>>` piercing + JS stealth)**: Verified end-to-end across `attachShadow({mode: 'closed'})`, declarative `<template shadowrootmode="closed">`, and nested `#o1 >>> #i1 >>> #nbtn` while preserving `el.shadowRoot === null` in page JS (`8_closed_shadow_dom`).
2. **Encrypted Profiles at Rest (`VBP2` ChaCha20-Poly1305 AEAD, `pkg/app/control_profile.blood`)**: Authenticated encryption with OS CSPRNG 12-byte nonces, AAD file-path binding, `volatile_zero` key erasure, `VBROWSER_PROFILE_KEY` or automatic macOS Keychain integration (`/usr/bin/security`), 100% backwards-compatible with legacy plaintext `blood-storage.json`, and stripped from worker process environments (`9_encrypted_profile_vbp2`).
3. **Privacy & Consistent Identity (`pkg/net/policy.blood`, `pkg/netio/`, `pkg/engine/web/storage_area.blood`, `pkg/engine/web/win_global.blood`, `pkg/app/cdp_page.blood`)**: O(labels) zero-alloc FNV-1a `HostFilter` + opt-in `--block-trackers` (42 curated tracker hosts, 0 ns when disabled), `--partition-storage` (top-site cookie partitioning + cross-origin iframe `localStorage` partitioning preserved across bfcache via `PageOptions.partition_storage` and `frame_top`), `--referer-policy`, full HTTP ↔ JS identity consistency (`--user-agent`, `--locale`/`--lang` with BCP-47 `navigator.languages` fallback e.g. `["pt-BR","pt"]`, `--timezone`), and opt-in `--no-webdriver` (`p.host.tools.automated = false`, matching `Emulation.setAutomationOverride`) (`10_privacy_and_identity`).
4. **Isolated JS ExecutionContext (`evaluate({ isolated: true })` / `--isolated-eval`, `pkg/app/tools_page.blood`, `tools.blood`)**: Runs `evaluate` in the engine's native isolated world (`world_by_key`), keeping agent scripts immune to page prototype pollution (`Array.prototype`, `JSON.stringify`) without leaking variables into `window` (`11_isolated_world_and_no_webdriver`).
5. **macOS Worker OS Sandbox (`pkg/app/worker.blood`, `pkg/app/package.blood`)**: Native `sandbox_init` / `sandbox_free_error` FFI via `libSystem.B.dylib` applying a compile-time `CStr` deny-default Seatbelt profile to page workers (`--sandbox` / `--no-sandbox`, auto-enabled on macOS under `--strict-security`) blocking `$HOME` reads, disk writes except `/dev/null`, and `process-exec`/`process-fork`.
6. **Real-Web Stress & Modern UI Framework Fidelity (`tests/agent/real_web_stress_bench.py`, `pkg/app/`)**: Skipped unused 256 MiB HTTP response-body retention in pure MCP mode (`cdp_net.blood`), dispatched full W3C `pointerdown`→`mousedown`→`pointerup`→`mouseup`→`click` in covered-element click fallback (`tools_elements.blood`, Radix UI / React Aria / Headless UI), ensured `fill` fires bubbling `change` for lazy/blur-validated forms, added honest human-verification/CAPTCHA interstitial alerts in `goto`/`navigate`/`snapshot` (`tools_page.blood`), added `scroll` `amount`/`pixels`/`distance`/`delta` + `deltaX`/`deltaY`, `select` `label`/`option` aliases + `<optgroup disabled>` compliance, and `console` `action="errors"` / `level="error"` filtering — passing **29/29** across 13 modern web archetypes + 16 diverse live public sites in a single long-lived MCP session.

## v2.2 Release: MITM Proxy/CA, Preload Instrumentation, Full Session `storage_state` & 5 ms Single-Shot JSON `inspect`
Built directly into the main `v-browser` binary with **0 lines changed** in `pkg/engine/web/page.blood`, `page_settle.blood`, and `page_tasks.blood`, **`26.87 MB`** ThinLTO+PGO binary size (`+0.84%` vs v1 baseline), and **zero latency/RAM regression** in paired A/B benchmarks (`--no-spare --compact`: `goto 4.72 ms vs 4.81 ms`, `eval 0.13 ms vs 0.15 ms`, `click 0.28 ms vs 0.28 ms`, `RSS 36.4 MB vs 37.6 MB`):
1. **Proxy, Custom CA, Host Blocking & Session Timeouts in MCP (`pkg/app/mcp.blood`, `pkg/netio/files.blood`, `pkg/app/tools_front.blood`, `pkg/app/cdp_cycle.blood`)**: Exposed `--proxy-server`, `--proxy-bypass`/`--proxy-bypass-list`, `--no-proxy-server`, `--ignore-certificate-errors`, `--ca-cert PATH` (plus `SSL_CERT_FILE` / `NODE_EXTRA_CA_CERTS` forwarded to workers), `--block-origin`/`--blocked-origins`, `--timeout-navigation MS`, and `--timeout-action MS` in `mcp` and `serve --mcp`. Loopback proxy connections work cleanly under `--strict-security` while post-DNS private-IP SSRF blocking remains active for target destinations.
2. **Preload Scripts per MCP Session (`--init-script PATH`, repeatable) (`pkg/app/mcp.blood`, `pkg/app/cdp_page.blood`)**: Fast-fail file validation at startup (<= 1 MiB, UTF-8, up to 16 files), automatically injected in **main world** before inline `<script>` tags on every document/frame via `c.preload` / `sync_preload` (readable with `evaluate({ isolated: false })`, invisible when `isolated: true`).
3. **Full Session Cookies & Playwright-Compatible `storage_state` (`pkg/app/tools.blood`, `pkg/app/tools_front.blood`, `pkg/app/tools_page.blood`)**: Expanded `cookies` with `action: "set"` (supporting `httpOnly`, `secure`, `sameSite`, `expires`, `domain`, `path`, `url`) and `action: "delete"`; added `storage_state` (`action: "get" | "set"` with inline `state` or `path`, Playwright `{ cookies, origins: [{ origin, localStorage }] }` format) hydrating `HttpOnly` cookies + `localStorage` before the first `goto` and flushing dirty page storage synchronously before every MCP tool reply. Kept outside `--compact` (`11` tools / `2,773 B`).
4. **Fast Single-Shot Scriptable JSON CLI (`agent-browser inspect` / `probe`) (`pkg/engine/web/inspect.blood`, `pkg/app/render.blood`, `pkg/app/cli.blood`)**: Deterministic single-process execution (**5.0 ms median**, **0 orphan processes**) supporting `--proxy`, `--no-proxy`, `--ca-cert`, `--insecure`, `--no-private` (post-DNS SSRF block on `127.0.0.1` / `169.254.169.254`), `--block-host`, `--init-script`, `--storage-state`, `--header`, `--cookie`, `--script`, and `--wait-until`, emitting `{ url, status, title, dialogs, console, network, eval, error }` JSON on stdout (including structured JSON errors on policy/timeout blocks).
5. **Full Verification Gate**: **125 / 125** E2E PASS (`hunt_capabilities_bench.py` **8/8**, `features_bench.py` **11/11**, `real_web_stress_bench.py` **29/29**, `reliability_bench.py` **13/13**, `agentic_resilience_bench.py` **14/14**, `smoke.mjs --js` **50/50**).

---

## Detailed Engineering Log — Rounds 1 & 2 (103 Blood files, +3,850 / -1,023 LOC)

### 1. Core Browser Engine Optimizations — Round 1 (Waves A–D) & Round 2 (Waves E–H), 100% Lossless

#### Waves A & G — CSS Parser, Indexing, Matching & Invalidation (`pkg/base/atoms.blood`, `pkg/css/`, `pkg/engine/web/`)
- **Single-pass stylesheet parsing**: Exposed `AtRule.conditions`/`has_body` and added spec-accurate `AtRule.in_import_header` (`seen_non_import`); added `face_rules_of(sheet, url)` and `import_urls_of(sheet)` so `sheet_text` and `flatten` parse each stylesheet once instead of 3×.
- **Zero-copy grouping at-rules & URL resolution**: `AtRule.has_body` avoids megabyte body copies for `@media`/`@supports`/`@container`/`@layer`/`@scope`/`@starting-style`; `background.blood` checks zero-alloc `has_url_hint` + `has_url` before calling `absolutize`.
- **Lean CSS tokenization & declaration parsing**: Single-alloc `tok_lower` (`token.blood`, `selector.blood`), `prop_find` on borrowed slice before `name`/`span_text` allocation (`block.blood`), move instead of `.clone()` in `fit()` (`parse.blood`).
- **Precomputed lowercase FNV-1a atom hashes (`pkg/base/atoms.blood`)**: `Atoms.hashes: Vec<u32>` + `hash_lower(a)` replaces repeated string hashing across `mark_element`, `own_bits`, and `invalidate.blood`.
- **Flat-bucket selector index & subject Bloom AND-filter (`pkg/css/engine.blood`, `walk.blood`)**: Replaced `Map<str, Vec<Ref>>` with flat `Index.buckets: Vec<Vec<Ref>>` + dedicated `attrs`/`root`/`host` buckets, lookup-before-clone `index_bucket`, `Ref.req_subject: u64` (AND-bloom of all subject classes/id/tag/attrs), `Ref.shadow_only`, division-free `slot(h)` (`h & 1023`), flat `Atom → bucket` `Vec<u32>` caches in `style_tree`, `query_active` cache cap `128 → 2048`, and incremental append-only `Engine.set_sheets` fast path.
- **Zero-alloc matching & O(1) invalidation (`pkg/css/match.blood`, `invalidate.blood`, `animate.blood`)**: Zero-alloc `attr_op_ci` (`eq_ci`, `word_in_ci`, `contains_ci`), direct `base.atom.*` constants replacing string atom lookups, O(1) `add_watch` via `wmap: Map<u64, Vec<u32>>`, `.State` in `plan.alone`, lazy `PathFilter` on `quick` animation frames, and safe cross-parent style sharing via canonical `Resolved.inh_key`.

#### Waves B & F — Fonts & Layout (`pkg/fonts/`, `pkg/layout/`, `pkg/paint/grid_fit.blood`)
- **Zero-copy OpenType/WOFF2 & shaping (`pkg/fonts/`)**: Flat `Fitter.scripts` + direct cmap segment walker + hoisted `fit_scripts()`, zero-copy `cov_blob` slab, `gpos` `<2` early-outs, `study_ascii` dedup, direct format-4 `coverage_of`, single-bounds-check `rd16`/`rd24`/`rd32`, zero-clone `brotli.decompress` in `woff.blood`, zero-alloc `line_breaks_into`, kerning `e == 0` fast path, and `db.shape_once` on large trees (`>= 256` boxes).
- **Warm system `FontDb` retention in `serve` (`pkg/fonts/db.blood`)**: `FontDb.into_installed` truncates trailing per-page web fonts while keeping the parsed system font index/cache hot across `serve` requests — contributing to **1.40× faster `serve /v1/screenshot`** (`-9.1 MB` RSS).
- **Grid, Flex & Flow layout (`pkg/layout/`)**: `definite: bool` skips redundant intrinsic sizing on fixed/1fr grid tracks; `h_dep: u8` stored in `Cached`'s padding byte (keeping `sizeof(Work) == 80`) skips redundant Pass-2 re-layouts; lazy `c.intrinsic(b)` in row `flex_item`; `.Auto` early-out + zero-bitset fast path in `place_cells`; reusable `Ctx.dep_stack`, unblocked non-percent `Relative`, `@inline` helpers, and fused ASCII scan/face-cache in `prep.blood` — delivering up to **1.41× faster `layout`** on 1,500-card CSS Grid and **1.34×** on live `rust-lang.org`.

#### Waves B & H — Raster, Paint & PNG Encode (`pkg/raster/`, `pkg/paint/`)
- **Rounded Box-Shadow Rasterizer (`pkg/raster/shadow.blood`)**: Precomputed horizontal `CornerSlices` integrals + 4-way symmetric 2D corner wedge LUT (`sym_wedge_table` / `sub_sym_row`, ~67× fewer `k.cdf()` and ~100× fewer `sqrt()` calls).
- **SIMD Alpha Blit & Span Fast Paths (`pkg/raster/blit.blood`, `canvas.blood`)**: `ALPHA_SPREAD` `u8x32.swizzle` replacing `u16_u32`/`u32_u16`, opaque (`0x8888_8888`) and zero (`0xFFFF_FFFF`) SIMD skips in `over_row`, 64-bit `load_u64_le` `0`/`~0` fast paths in `over_cov`/`scale_row_cov`/`glyph_row` + SWAR scalar tail, SIMD `fill_bytes` in `clip_path`, and zero-copy direct `over_row` in `pop_tinted_layer`.
- **Gradients, Images & Analytic Fill (`pkg/raster/shade.blood`, `image.blood`, `fill.blood`)**: Vertical linear gradient constant-row 32-byte tile broadcast, hoisted interval splats + fused clamp/pack, SWAR `halve` for even mipmaps, seamless 1:1 repeating `same_row`, 64-bit pair loads in `bilinear_row`, axis-aligned `trilinear_row`, precomputed `Crossing.slope` + 2-edge non-crossing fast path + vertical-edge fast path + solid-255 run promotion in `fill.blood`.
- **Scene Phase Bitmasks, Rounded-Clip Culling & Zero-Copy PNG Encode (`pkg/paint/`)**: Bottom-up `box_phases`/`inner_phases` skipping empty paint phases, `corners_hit` skipping rounded clip masks when cull rect misses all 4 corners, deduplicated `clip_chain` on leaf items, grayscale `contrast_level` fast path, skipping redundant `db.outline` when autofit succeeds, skipping `premultiply` on opaque JPEGs, 4× unrolled `all_opaque` + identical-row SIMD `zero_bytes` skip + zero-copy `deflate_zlib_level_into` directly into the PNG output buffer — delivering **9.61× faster `paint` algorithmically (`plain`) on `dash20`**, **5.80× `paint` on `grid1500`**, **1.23×–1.32× faster PNG `encode`**, and **1.21×–1.53× faster `paint` on live sites** with **0/3,686,400 pixel diffs** on `grid1500`, `imgtest`, `example.com`, and `rust-lang.org`.

#### Waves C, D & E — HTML, DOM, Extract, JS Engine & Bindings (`pkg/html/`, `pkg/dom/`, `pkg/extract/`, `pkg/engine/js/`, `pkg/engine/web/`)
- **JS VM, Parser, Compiler & GC (`pkg/engine/js/`)**: `HF_ASCII` fast string tag, zero-alloc ASCII `make_name`, cached shapes on `Realm` (`object_shape`, `array_shape`, `fn_shape`, `async_fn_shape`, `promise_shape`, `native_shapes[5]`, `async_gen_shape`), `promise_ctor_slot`/`promise_ctor_epoch` & epoch-guarded O(1) `promise_species`, reusable `Runtime.builder` + LIFO scratch stacks + flat `local_regs`, direct bit-ops in `dispatch`, 1-token parser peek cache, `skipped_binds`, read-only own-property `GET` IC, inlined `.Arrow`/non-strict `CALL` dispatch, amortized `safepoint`/`poll`, and O(map.len()) pre-sweep pruning.
- **DOM & WebIDL Bindings (`pkg/dom/`, `pkg/engine/web/`)**: Lazy `clone_tree` work Vec, per-doc `reflect_atoms` cache, `is_loader_attr()` early-out + `discover_inner(..., known_connected)`, single-intern `set_attribute` fast path, popover guard, skip redundant `indexed_len` on NodeList/HTMLCollection/NamedNodeMap, and O(1) cross-frame `bridge.wrappers` guard in `node_projection`.
- **HTML & Markdown (`pkg/html/`, `pkg/extract/`)**: `saw_custom_reg` guard, `count_rows` gated by `p.o.scripting`, 0-probe attribute `read_ref`, zero-copy `Source.take`, deduplicated ID atom interning, reused `w.fresh` buffer + plain-text fast path — delivering **1.34× faster `script`, 1.42× faster `style`, 1.33× faster `markdown`** on 80k-node `rows.html` (**1.29× wall**), **1.15× on `deltablue`**, and **1.29× faster `script` on live GitHub**.

### 2. MCP, Network & Concurrency Optimizations (100% Lossless)
- **Zero-alloc accessibility & tight-budget DOM scanner (`pkg/app/tools_elements.blood`, `cdp_a11y.blood`, `tools.blood`)**: **2.46× faster `elements`** and **1.47× faster `find`** on 5,000-node DOMs.
- **Lean warm worker pooling for MCP & Agent mode (`pkg/app/cdp_pool.blood`, `cdp_front.blood`, `agent.blood`)**: 1 recyclable spare worker (20 s TTL) cuts sequential tab churn by **2.96×** (`5.15 ms → 1.74 ms`). *(Transparent trade-off: idle MCP tree RSS after `tab_churn` is 64.3 MB vs 46.3 MB stock because of that 1 warm spare.)*
- **Persistent TLS root store + stateless keep-alive/DNS reuse (`pkg/netio/worker_io.blood`)**: Always wipes cookies and HTTP cache while reusing OS root certs and idle keep-alive sockets under matching policies — paired with warm `FontDb` delivers **1.40× faster `serve /v1/screenshot` (`-9.1 MB` RSS)** and **1.10× faster `serve /v1/markdown` (`-6.9 MB` RSS)**.
- **Parallel UA stylesheet pre-parsing (`pkg/app/render.blood`)** extended to `links`, `extract`, and `tables`.

### 3. Near-Zero Execution Errors & Universal Model-Agnostic AI Tooling
- **Cooperative auto-wait & retry (`pkg/app/tools_page.blood`)**: Non-blocking 25 ms polling (up to 3,000 ms) for dynamic SPA elements.
- **Resilient click fallback, smart disambiguation & `nth`, smart `<select>` label matching, and `ref` + fallback locator (`pkg/app/tools_elements.blood`)**.
- **Forgiving LLM argument normalization (`pkg/app/tools.blood`)**: Coerces aliases (`css` → `selector`, `code`/`js`/`script` → `expression`, `index` → `nth`, `wait` → `waitMs`), stringified numbers/booleans, and benign extra fields (`reason`).
- **5 new high-leverage tools** (29 total, 100% backwards-compatible): `snapshot`, `act` (up to 32 batched steps + optional `snapshot` in 1 RPC — **1.87× faster wall, 6× fewer LLM turns**), `navigate`, `console`, and `network`.
- **Daily-driver v1 defaults + opt-in flags**: `localhost` / private networks, `file://`, literal password `fill`, bare URL scheme completion, 32 tabs/session. Pass `--strict-security` for locked-down mode, `--compact` for an 11-tool catalog for small/local LLMs, and `--fast` (opt-in only!) when you explicitly want to skip images/fonts/media in MCP sessions.

### 3b. Agentic Navigation Resilience & Anti-Loop Hardening (`pkg/app/`)
- **Never trapped by `beforeunload` (`control_window.blood`, `cdp_nav.blood`)**: Automatically accepts `beforeunload` prompts during MCP/Agent navigations when no CDP/WebDriver dialog handler is attached (reporting `(dismissed beforeunload prompt)`).
- **Graceful post-`DOMContentLoaded` release (`tools_page.blood`)**: When a single hanging tracker/image/iframe prevents `load` forever after `DOMContentLoaded`, releases cleanly after grace window (`released_loader`), keeping the tab alive and preventing subsequent clicks from stalling.
- **Sliding-window client-side redirect loop breaker (`tools_page.blood`, `cdp_nav.blood`)**: Stops infinite `location.href` and `<meta http-equiv="refresh">` loops after 2 repeat hits / 8 hops in a 5 s window (`4` requests vs `123–269` runaway hits in stock) without killing the tab.
- **Popup & `target="_blank"` visibility + cap (`tools_front.blood`, `cdp_target.blood`, `mcp_rpc.blood`, `agent.blood`)**: Announces `[New tab opened: <id> (<url>)...]` for both `target="_blank"` links and `window.open()` popups, and enforces a 16-tab/context cap on `window.open()` popup bombs.
- **Zero-progress & error anti-loop engine (`tools_page.blood`, `agent_model.blood`)**: Structural DOM fingerprint excluding transient `:hover/:focus/:active` noise accurately flags dead clicks as `No navigation` and emits `[Loop warning: ...]` at 2×; repeated tool errors emit recovery guidance; built-in `agent_model` tightens exact-repeat cap to 3× (with 2× warning), detects A↔B 2-step ping-pong cycles, and stops after 4 consecutive failures.
- **Assertive targeting, scroll bounds & `act` reliability (`tools.blood`, `tools_elements.blood`, `tools_page.blood`)**: Auto-promotes bare e-refs (`selector: "e5"` → `ref: "e5"`), coerces `scroll` `direction`/`to` (`up`/`down`/`top`/`bottom`/`left`/`right`) with `(max maxY)` & boundary alerts, coerces `fill` `text` → `value` + resolves `<label for>` + verifies applied value + displays live values in `elements`/`snapshot` (masking passwords as `"[filled]"`), scores candidates to skip `disabled`/0×0 duplicates and climbs SVG children to parent buttons, resets `action_deadline` per `act` step, reports completed steps on mid-batch failure, adds 25 ms backoff + transient error tolerance to `wait`, and surfaces open `<dialog>`/`[aria-modal="true"]`, tab count, and JS/network error alerts in `snapshot`.

### 4. First-Class macOS (Apple Silicon) Support
- **Automatic `RLIMIT_NOFILE` raise** (256 → 10,240 FDs), **orphan-proof Darwin supervision** (`getppid()`), **native Darwin CPU pressure telemetry** (`proc_pidinfo(PROC_PIDTASKINFO)`), **platform-aware RSS budgets** (72 MiB idle / 160 MiB peak on 16 KB pages), **stall-free font discovery** skipping `/Network/Library/Fonts`, and one-command installer `./scripts/install-macos.sh [--register-mcp]`.

---

## 100% Honest, Auditable Round 2 Benchmarks (Zero Media Blocking, Zero Settle Cuts)

### A. Verification & Exact Parity Gate
| Check | Stock `blood-browser 0.1.10` | `agent-browser` (Round 2) | Status |
|---|---:|---:|---|
| Unit tests across all 13 packages (`pkg/app`: 264/264) | — | **1,777/1,777 + 184/184 + 107/107 `web`** | **0 failures** |
| Official smoke suite (`smoke.mjs --js`) — **BOTH `plain` & `PGO`** | 50 / 50 | **50 / 50 (`plain`) · 50 / 50 (`PGO`)** | **0 regressions** |
| PGO training corpus (`train.mjs` × 2) | — | **1,036 / 1,036 pages** | **0 failures** |
| AI Reliability & Ergonomics (`reliability_bench.py`) | 1 / 13 (7.7%) | **13 / 13 (100%)** | **+12 cases** |
| Adversarial Agentic Resilience (`agentic_resilience_bench.py`) | 0 / 14 (0%) | **14 / 14 (100%)** | **+14 traps solved** |
| Markdown parity (8/8 live sites + `rows.html` + `grid1500` + frameworks) | Exact baseline | **100% byte-for-byte identical** | Verified |
| Exact PNG pixel parity (`grid1500`, `imgtest`, `example.com`, `rust-lang.org`) | Reference | **`0 / 3,686,400` diffs (`max_diff = 0`, exact PNG bytes)** | Verified |
| Dual-stacked rounded-shadow RGBA parity (`dash20`, 3,686,400 ch) | Reference | `184` ch (`0.00499%`) `max_diff = 1/255` | Float sum order |

### B. Core Engine — 3-Way Paired Interleaved (`Stock 0.1.10` vs `Plain Algo` vs `ThinLTO+PGO`)
| Benchmark (100% same work, zero shortcuts) | Stock `0.1.10` *(ThinLTO+PGO)* | `plain` *(Algo only, no LTO/PGO)* | `agent-browser` *(ThinLTO+PGO)* | Best Speedup |
|---|---:|---:|---:|---:|
| **`dash20` Rounded Shadow + Gradient + Tile Dashboard** (screenshot) | 171.16 ms (`paint` 153.24, `encode` 5.51) | **32.96 ms (`paint` 15.95, `encode` 4.17)** | **33.81 ms (`paint` 16.18, 27.0 MB)** | **5.19× wall / 9.61× paint / 1.32× encode** |
| **`grid1500` CSS Grid + 600 rules + shadows** (screenshot, exact 123,924 B) | 123.42 ms (`paint` 76.73, `layout` 16.17) | 57.16 ms (`paint` 15.00, `layout` 12.94) | **52.99 ms (`paint` 13.24, `layout` 11.46, -0.7 MB)** | **2.33× wall / 5.80× paint / 1.41× layout / 1.23× encode** |
| **Upstream `rows.html`** (80,007 DOM nodes, markdown, exact bytes) | 305.01 ms (`js` 219.0, `style` 29.6, `md` 16.2) | 318.71 ms (`style` 27.7 — 1.07×) | **236.24 ms (`js` 163.5, `style` 20.9, `md` 12.2)** | **1.29× wall / 1.34× JS / 1.42× style / 1.33× MD** |
| **Upstream JS `deltablue`** (`bench/js/classic.py`, 7 rounds × 12) | 6.358 ms | 6.383 ms | **5.517 ms (6/7 wins, 1.33× of V8 jitless)** | **1.15×** |
| **Upstream JS `richards`** (`bench/js/classic.py`, 7 rounds × 12) | 4.108 ms | 4.350 ms | **3.808 ms (5/7 wins)** | **1.08×** |
| **Frameworks 100-row** (React / Vue / jQuery / Lodash `script` / `js compile` / `bindings`) | 15.1–19.6 ms | `bindings` 1.04–1.10× · `compile` 1.05–1.16× | **14.7–19.0 ms (`script` 1.02–1.12×, `bindings` 1.16–1.23×)** | **1.04×–1.12× `script` · 1.04×–1.17× `compile`** |

### C. Live Web Screenshots (`--timings` per Stage, 3-Way Paired Interleaved)
| Live Site (100% same media & settle) | Stock `0.1.10` | `plain` *(no LTO/PGO)* | `agent-browser` *(ThinLTO+PGO)* | Stage Speedups (`PGO` vs Stock) |
|---|---:|---:|---:|---|
| **`github.com/context-dot-dev/blood-browser`** | 1,112.5 ms / 192.0 MB | **964.2 ms** (1.15×) / 185.8 MB | **873.4 ms (1.27×) / 184.7 MB (-7.3 MB)** | `paint` **1.37×** · `css` **1.32×** · `style` **1.30×** · `script` **1.29×** · `layout` **1.21×** |
| **`en.wikipedia.org/wiki/Web_browser`** | 568.2 ms / 117.4 MB | 557.9 ms (1.02×) / 116.2 MB | **486.7 ms (1.17×) / 116.3 MB (-1.1 MB)** | `css` **1.36×** · `style` **1.30×** · `script` **1.21×** · `paint` **1.21×** · `layout` **1.13×** |
| **`developer.mozilla.org/.../JavaScript`** | 407.0 ms / 59.1 MB | 402.4 ms (1.01×) / 58.6 MB | **377.5 ms (1.08×) / 58.9 MB (-0.2 MB)** | `style` **1.28×** · `paint` **1.26×** · `layout` **1.15×** · `encode` **1.07×** · `script` **1.05×** |
| **`www.rust-lang.org`** | 182.4 ms / 58.7 MB | 187.5 ms (0.97×) / 59.9 MB | **177.7 ms (1.03×) / 58.7 MB** | `paint` **1.53×** · `layout` **1.34×** · `script` **1.28×** · `css` **1.25×** · `encode` **1.16×** |

### D. Live Web CLI Markdown, Concurrent HTTPS `serve` & MCP Agent Workloads
| Workload (100% identical media & settle) | Stock `0.1.10` | `agent-browser` (Round 2 ThinLTO+PGO) | Result |
|---|---:|---:|---|
| **8 Real-world live sites CLI markdown** (`full_compare.py`) | 8,168.3 ms / 85.4 MB avg | **7,729.9 ms / 83.0 MB avg (8/8 wins, 8/8 exact B)** | **1.06× total · GitHub 1.27× · Rust 1.19× · Wiki 1.15× · -2.4 MB avg** |
| **Live HTTPS `serve /v1/screenshot`** (8 reqs, 4w, 3-rd med) | 1.00 s / p95 463 ms / 309.2 MB | **0.71 s / p95 392 ms / 300.1 MB** (`plain`: 0.82 s / 1.22×) | **1.40× faster · -9.1 MB treeRSS** |
| **Live HTTPS `serve /v1/markdown`** (12 reqs, 4w, 3-rd med) | 1.23 s / p95 519 ms / 364.0 MB | **1.12 s / p95 470 ms / 357.1 MB** (`plain`: 1.22 s / 1.01×) | **1.10× faster · -6.9 MB treeRSS** |
| **MCP 10-tab sequential churn** (`open+goto+close`) | 5.15 ms | **1.74 ms** | **2.96× faster** |
| **MCP 5k-DOM `elements` / `find`** | 3.03 / 0.58 ms | **1.23 / 0.39 ms** | **2.46× / 1.47× faster** |
| **MCP 5-step form workflow** (`6 RPCs` vs `1 act+snapshot`) | 4.34 ms (6 RPCs) | **2.32 ms (1 RPC)** (`plain`: 2.74 ms / 1.59×) | **1.87× faster · 6× fewer LLM turns** |
| **MCP page orientation** (`elements+md` vs `snapshot`) | 2.04 ms (2 RPCs) | **1.60 ms (1 RPC)** | **1.28× faster · 2× fewer LLM turns** |
| **MCP cold startup + first `goto`** | 8.51 ms | **7.39 ms** | **1.15× faster** |
| **MCP `latency.py` (all 7 tools, 50 iters)** | 0.149–2.657 ms | **0.136–2.400 ms (7/7 wins)** | **`click` 1.25× · `fill` 1.23× · `wait` 1.22× · `eval` 1.18× · `goto` 1.11×** |
| **MCP idle RSS after `tab_churn`** *(transparent trade-off)* | 46.3 MB (0 spares) | 64.3 MB (1 warm spare) | +18.0 MB (trades RAM for 2.96× churn) |

## Reproducible Audit Commands
```bash
# 1. Verify zero settle/page shortcuts
git diff pkg/engine/web/page.blood pkg/engine/web/page_settle.blood pkg/engine/web/page_tasks.blood

# 2. Smoke (both binaries) & AI reliability suite
node tests/smoke/smoke.mjs ./out/agent-browser-plain --js
node tests/smoke/smoke.mjs ./out/agent-browser --js
python3 tests/agent/reliability_bench.py ~/.local/bin/blood-browser ./out/agent-browser

# 3. Upstream JS classic benchmarks (Plain & ThinLTO+PGO)
python3 bench/js/classic.py ~/.local/bin/blood-browser ./out/agent-browser-plain -n 7 --loops 12
python3 bench/js/classic.py ~/.local/bin/blood-browser ./out/agent-browser -n 7 --loops 12

# 4. Full 6-category A/B suite (100% identical media & settle) + MCP latency
python3 tests/agent/full_compare.py ~/.local/bin/blood-browser ./out/agent-browser
python3 tests/agent/latency.py ~/.local/bin/blood-browser && python3 tests/agent/latency.py ./out/agent-browser
```

---

## Round 3: Zero-Detour, Zero-Waste Audit (IPC, Wire Bytes, Polling, Loops & Engine Hot Paths)

All Round 3 optimizations preserve **100% honesty** (`pkg/engine/web/page.blood`, `pkg/engine/web/page_settle.blood`, and `pkg/engine/web/page_tasks.blood` remain **0 lines changed** from stock) and pass **1,149/1,149** unit tests across modified packages, **50/50** `smoke.mjs --js`, **13/13** `reliability_bench.py`, and **14/14** `agentic_resilience_bench.py` with **0 stale PGO functions**.

### Eliminated Detours, Loops & Wire Waste
- **IPC / MCP / Process Lifecycle (`pkg/app/`)**:
  - Removed false `c.damaged = true` on HTTP `>= 400` / aborted subresources (`cdp_net.blood`) and tool errors (`cdp_page.blood`) so 404 favicons and subresources no longer destroy page-process pool recycling (**2.63×–2.92× faster `tab_churn`**).
  - Replaced blind `30 ms` / `5 s` / `10 ms` / `100 ms` polling timers with exact deadlines (`cdp_front.blood`, `cdp_nav.blood`), eliminated `50×1 ms` blocking `Clock.sleep` in `page_crashed` (`cdp_target.blood`), and woke 25 ms auto-wait retries immediately on `doc.version` change (`tools_page.blood`).
  - Cached `tools/list` JSON and omitted the HTTP-only `"browser"` schema field in stdio mode (**26,037 B -> 22,209 B, −14.7% wire bytes**); replaced O(29) `tool_named` Vec scan with O(1) `match` (`tools.blood`); eliminated double tool validation/normalization and `McpSession`/`ToolBrowser` cloning (`mcp_rpc.blood`, `tools_front.blood`).
  - Eliminated double JSON decode on every MCP tool call in `tab_for` and executed idle `FRAME_TOOL` inline (`cdp_page.blood`); skipped byte-by-byte JSON escaping (`q()`) and intermediate `{"data":"..."}` wrap/parse on base64 PNG screenshots (`cdp_capture.blood`, `tools_page.blood`, `mcp_rpc.blood`).
  - Replaced O(N) `tool_dom_fingerprint` DOM scan on every `click`/`fill`/`select`/`check`/`press` with an O(1) `Document.content_version` counter (`pkg/dom/`, `tools_page.blood`) that excludes transient `:hover`/`:focus`/`:active` visual-only changes (`looks = true`).
  - HTTP `serve` & worker pool (`serve.blood`, `pool.blood`, `worker.blood`, `render.blood`): inline `flush_client()` + tracked `writable`/`tx_writable` flags eliminate redundant `epoll_ctl` + `epoll_wait` round-trips; zero-copy `rx -> body` swap; single-buffer `<16 KiB` worker framing; parallel UA stylesheet pre-parse for `.Render | .Pdf | .Evaluate`.
- **Engine, CSS, DOM, HTML, Fonts & NetIO (`pkg/`)**:
  - **CSSOM (`pkg/engine/web/css_sheets.blood`)**: eliminated O(N²) rule-list cloning in `CSSRuleList_length`/`item`, mutated rules in place in `insert_rule`/`delete_rule`, added O(1) append fast path.
  - **CSS (`pkg/css/compute.blood`, `pkg/css/walk.blood`)**: direct `initial_value(id)` fast path (verified bit-for-bit against `parse_longhand` across all 420 properties), zero-alloc `contains_ci` for `sibling-`, gated pseudo `@container` checks on `h.r.phases & 16 != 0`.
  - **JS (`pkg/engine/js/string.blood`, `json_native.blood`, `regexp_native.blood`)**: 1-pass ASCII fast path for `toLowerCase`/`toUpperCase`/`normalize`, direct ASCII key interning in `JSON.parse`, lazy `REGEXP_STATICS` offset recording (0 substring allocations on `RegExp.test`/`exec` unless legacy `RegExp.$1..$9` statics are read).
  - **DOM / HTML / Fonts / NetIO**: O(1) leaf-node fast skip in `take_out` (`dom_mutate.blood`), lazy 32 KB `CachedName` allocation in `pkg/html/`, cached global Linux fallback font order + O(N) `seen` bitmap (`pkg/fonts/`), lazy `job_headers` + empty-cache short-circuit (`pkg/netio/cache.blood`), pre-reserved decompression buffers (`pkg/netio/decode.blood`), and move-instead-of-clone in `io_loop` (`pkg/netio/io.blood`).

### Verified Round 3 Results (Fresh ThinLTO+PGO, 0 Stale Functions)
| Benchmark | Stock `blood-browser` | Pre-Round-3 | Round 3 Final | Speedup |
|---|---:|---:|---:|---:|
| Engine micro-workload (CSSOM+String+JSON+RegExp+DOM, `check=42313`) | 66.50 ms | 45.70 ms | **17.80 ms** | **3.74× vs stock / 2.57× vs pre** |
| — `toLowerCase`/`toUpperCase`/`normalize` (20k) | 41.20 ms | 27.80 ms | **5.60 ms** | **7.36× vs stock** |
| — DOM `appendChild` + `removeChild` (2k) | 5.20 ms | 4.40 ms | **1.70 ms** | **3.06× vs stock** |
| — `JSON.parse` (40 × 120 objs) | 5.80 ms | 3.50 ms | **2.90 ms** | **2.00× vs stock** |
| — `RegExp.test` (15k) | 9.10 ms | 6.20 ms | **5.00 ms** | **1.82× vs stock** |
| — CSSOM `insertRule`+read+`deleteRule` | 4.30 ms | 3.70 ms | **2.70 ms** | **1.59× vs stock** |
| MCP `tools/list` wire bytes (stdio) | — | 26,037 B | **22,209 B** | **−14.7% bytes** (0.16 ms cached) |
| MCP `tab_churn` (with 404 subresources) | — | 6.26 ms | **2.38 ms** | **2.63× faster** |
| MCP `tab_churn` (`full_compare.py`) | 5.23 ms | — | **1.79 ms** | **2.92× vs stock** |
| MCP `large_elements` (5k DOM) | 2.76 ms | — | **1.13 ms** | **2.45× vs stock** |
| HTTP `serve` (48 pages, 8 clients, 4 workers) | 296.0 p/s (p95 26.9 ms) | — | **309.1 p/s (p95 22.6 ms)** | **−16% p95 latency** |
| Real-world live web (8 sites, exact byte parity) | 8,352.8 ms / 87.8 MB avg | — | **7,826.9 ms / 84.6 MB avg** | **8/8 sites faster (−3.2 MB avg RAM)** |

