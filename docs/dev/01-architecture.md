# 01 · Architecture

## Summary

Scenima is a Rust Cargo workspace. The core is headless: model, format, sync, registry, runtime, render, media, export, AI and MCP. The GPUI front-end (`scn-ui`) sits on top, and a single binary (`scenima`) provides both the GUI and a CLI. Manim runs in a pool of long-lived Python worker processes that the app manages through uv and talks to over JSON-RPC on stdio. Every edit becomes a typed operation on one model. Code text, sprites, clips and exports are all derived from that model.

## Decisions

- **D-ARC-01 · Layered workspace with a headless core and one-way dependencies** (D33). Only `scn-ui` and `scenima` depend on GPUI. *Why:* the CLI, the MCP server and tests can reuse everything, and the two of us can work on separate crates without conflicts.
- **D-ARC-02 · Python runs out of process in a worker pool, over JSON-RPC on stdio** (D34). *Why:* a Manim crash never takes down the app, workers render in parallel, and there is no PyO3 packaging pain.
- **D-ARC-03 · The model is the single source of truth, and every change is an op** (D9, D35). Code, sprites and clips are derived artifacts, rebuilt from model revisions. *Why:* one undo history, AI transactions, autosave, and an easier path to a CRDT later.
- **D-ARC-04 · Two executors: GPUI for UI and CPU work, plus one shared tokio runtime for I/O.** GPUI's foreground executor owns all UI state. Its background executor runs CPU-bound work: lifting, codegen, frame decoding, zip I/O. One multi-threaded tokio runtime (2 worker threads), created by `scenima` at startup, runs I/O-heavy async work that needs the tokio ecosystem: worker stdio, HTTP to AI providers, the MCP server, and ACP child processes. Results get back to GPUI over `async-channel`. *Why:* `reqwest`, `rmcp`, `genai` and `agent-client-protocol` all assume tokio, while GPUI entities must stay on its own executor. Headless crates expose plain `async fn`s and never spawn onto a runtime themselves; whoever calls them supplies the runtime.
- **D-ARC-05 · Errors:** `thiserror` enums in libraries, `anyhow` only in `scenima`. User-facing errors carry a stable `code` (for example `RUNTIME_UV_MISSING`) plus a message key. *Why:* the UI can map codes to helpful guidance, and tests can assert on them.
- **D-ARC-06 · Logging with `tracing`** everywhere. `tracing-subscriber` writes to stderr in dev and to a rolling file in the log directory. Spans cover each op, render job and worker RPC. Secrets are never logged: keys are wrapped in a `Secret<T>` type whose `Debug` output is redacted.
- **D-ARC-07 · Dependency pinning:** `gpui-kit` and everything GPUI-related is pinned to exact versions (`=x.y.z`) and only imported inside `scn-ui` (D11). `Cargo.lock` and `python/uv.lock` are committed. Each Scenima release pins one Manim CE version, and the registry is generated against it (D17). `cargo-deny` checks licences and advisories.
- **D-ARC-08 · Feature flags:** compile-time Cargo features only for platform or optional integrations (`keynote` is macOS-only via `cfg`; `crash-reports` for Sentry). Unfinished work merged to trunk sits behind runtime flags (`[experimental]` in `settings.toml`, readable through a `Flags` struct) (D38).
- **D-ARC-09 · Security boundaries:** untrusted decks run no Python (D46); the external MCP endpoint is localhost-only, off by default, and needs a per-session token (D28); secrets live in the OS keychain; ACP and Claude Code child processes only receive Scenima's MCP tools, not raw file-system or terminal access.
- **D-ARC-10 · i18n and accessibility defaults:** English only in v1, but every user-facing string goes through one `t!()` lookup in `scn-ui` so translations can be added later. The UI is keyboard-first: every command is in the command palette, with AccessKit roles from gpui-kit.

## Design

### Crate graph

```mermaid
graph TD
  registry[scn-registry]
  model[scn-model] --> registry
  format[scn-format] --> model
  sync[scn-sync] --> model
  sync --> registry
  runtime[scn-runtime]
  media[scn-media]
  render[scn-render] --> model
  render --> sync
  render --> runtime
  export[scn-export] --> format
  export --> render
  export --> media
  mcp[scn-mcp] --> model
  mcp --> format
  mcp --> render
  ai[scn-ai] --> mcp
  ai --> model
  ui[scn-ui] --> model
  ui --> registry
  ui --> sync
  ui --> render
  ui --> media
  ui --> ai
  ui --> export
  app[scenima] --> ui
  app --> format
  app --> mcp
  app --> export
```

Rules: arrows point to dependencies. No cycles. Nothing except `scn-ui` and `scenima` may import `gpui`/`gpui-kit`. `scn-runtime` and `scn-media` are leaves that know nothing about the model. CI enforces the graph with a small test that reads `cargo metadata` (ARC-022).

| Crate | Responsibility |
|---|---|
| `scn-registry` | Types for the Manim class registry; loads the generated JSON in `data/` plus hand-written UI overrides |
| `scn-model` | Deck/Slide/Step/Object model, stable IDs, ops and op log, deck theme tokens |
| `scn-format` | `.scn` zip container: manifest, versioning, migrations, asset store |
| `scn-sync` | Codegen (model → Manim Python), tree-sitter lifter (Python → model), minimal-patch writer |
| `scn-runtime` | uv environment management, Python worker pool, JSON-RPC client |
| `scn-render` | Render jobs (sprites, step clips, reversed clips), scheduler, content-addressed cache |
| `scn-media` | ffmpeg decoding into RGBA frames; seek, loop, reverse |
| `scn-export` | HTML (reveal.js), PPTX (OOXML), Keynote (JXA via `osascript`) |
| `scn-mcp` | Deck tool server (in-process and external endpoint) |
| `scn-ai` | Provider lanes, agent loop, ACP client, secrets |
| `scn-ui` | GPUI views, design system, canvas, inspector, timeline, present mode |
| `scenima` | Binary: GUI entry point, CLI (`render`, `export`, `mcp`), settings, paths, logging, crash handling |
| `python/scenima` | Python helper library (`Slide`, `pause()`, theme tokens) and `worker.py` RPC server |

### Process model

```mermaid
graph LR
  subgraph App["scenima (main process)"]
    UI[GPUI foreground<br/>UI + model owner]
    BG[GPUI background executor<br/>lift / codegen / decode]
    TK[tokio runtime<br/>I/O, RPC, HTTP]
    MCPs[MCP server<br/>in-process]
  end
  W1[Python worker 1]:::py
  W2[Python worker N]:::py
  CC[claude headless<br/>optional]
  ACP[ACP agent<br/>optional]
  EXT[external agent<br/>via `scenima mcp` bridge]
  OSA[osascript / Keynote<br/>macOS export]
  TK <-->|JSON-RPC stdio| W1
  TK <-->|JSON-RPC stdio| W2
  TK <-->|stdio| CC
  TK <-->|ACP stdio| ACP
  EXT -->|localhost HTTP + token| MCPs
  TK --> OSA
  classDef py fill:#2b3a55,color:#fff
```

- **Worker pool size** defaults to `min(physical_cores - 1, 4)`. Workers are warmed up in the background after the window shows. A worker that crashes is restarted with backoff, and its in-flight job is retried once.
- **Child processes** are killed when the app exits; a parent-death watchdog on stdin EOF makes sure orphans die too.

### Data flow: an edit

```mermaid
sequenceDiagram
  participant Src as GUI / Code editor / AI tool
  participant Log as Op log (scn-model)
  participant M as Model rev N+1
  participant Sync as scn-sync
  participant R as scn-render
  participant W as Worker pool
  participant C as Canvas (scn-ui)
  Src->>Log: apply(op or transaction)
  Log->>M: new revision + changed object IDs
  M-->>Sync: patch code text (minimal edits)
  Sync-->>Src: code editor updated (if not the origin)
  M-->>R: invalidate sprites/clips by content hash
  R->>W: render_sprites(changed objects)
  W-->>R: PNGs (cached by hash)
  R-->>C: sprite ready → composite at 60 fps
  R->>W: render_step_clip (background, debounced)
  W-->>R: MP4 (cached) → available for preview/present
```

When the code editor is the source, `scn-sync` lifts the edited text on the background executor (debounced around 150 ms). It diffs the lifted model against the current one and emits ops. Ops record their origin (`Gui | Code | Ai{transaction} | Undo`) so the code editor never patches text the user is still typing.

### Directories

Resolved once by `scenima::paths` using the `directories` crate, then passed down explicitly. Crates never look up paths themselves.

| Purpose | macOS | Linux |
|---|---|---|
| Settings (`settings.toml`), keybindings, layouts | `~/Library/Application Support/Scenima/` | `$XDG_CONFIG_HOME/scenima/` |
| Python runtime (uv env, TinyTeX) | `~/Library/Application Support/Scenima/runtime/` | `$XDG_DATA_HOME/scenima/runtime/` |
| Render and sprite cache | `~/Library/Caches/Scenima/` | `$XDG_CACHE_HOME/scenima/` |
| Logs and crash reports | `~/Library/Logs/Scenima/` | `$XDG_STATE_HOME/scenima/logs/` |
| Autosave and recovery | `…/Application Support/Scenima/recovery/` | `$XDG_DATA_HOME/scenima/recovery/` |

`SCENIMA_HOME` overrides all of them, which tests and portable installs use.

### Performance budgets

Measured on a 2022-era laptop (M1 MacBook Air / 4-core x86 with integrated GPU) with a 50-slide deck. These are checked in M9 (ARC-030); regressions in earlier milestones are tracked by benches (ARC-024).

| Metric | Budget |
|---|---|
| Canvas frame time with 200 objects | ≤ 16.6 ms (60 fps) |
| Drag/resize feedback | same frame (local sprite transform) |
| Sprite refresh after a property change | p50 ≤ 300 ms, p95 ≤ 1 s (LaTeX p95 ≤ 1.5 s) with warm workers |
| Code → canvas lift of a 500-line slide | ≤ 50 ms |
| Cold start to interactive window | ≤ 1.5 s (workers warm up afterwards) |
| Worker warm-up (Manim imported) | ≤ 3 s |
| Open a 50-slide `.scn` (no renders) | ≤ 1 s |
| Present: step-to-step latency | ≤ 100 ms |
| Editor memory with a 50-slide deck | ≤ 1.5 GB |

### Error, crash and telemetry handling

- A panic hook writes `crash-<timestamp>.log` (backtrace, last 200 log lines, app version, OS) to the log directory and tells the user on next start (D48).
- With the `crash-reports` feature and explicit opt-in (asked on first run), the same report goes to Sentry. No usage analytics.

### Security boundaries

| Boundary | Control |
|---|---|
| Deck from another person → Python execution | Restricted mode: no worker jobs for the deck until "Trust this deck"; model-generated code is safe, but raw code regions and ejected slides need trust (D46) |
| External agents → app | MCP endpoint bound to `127.0.0.1`, off by default, random per-session token, tool calls logged (D28) |
| AI agents → filesystem/terminal | Agents only get Scenima's MCP tools; we don't advertise ACP fs/terminal capabilities |
| Secrets | OS keychain (`keyring`), `Secret<T>` redaction, never written into `.scn` or logs |
| Python workers → system | Unsandboxed in v1; OS sandbox is in the post-v1 backlog |

## Open questions

- **ffmpeg licensing** when statically linked into an Apache/MIT app: build an LGPL-only ffmpeg (no GPL parts; H.264 *decoding* uses ffmpeg's native LGPL decoder) and decide between static linking with the relinking obligation and shipping a dynamic library in the bundle. Blocks M1 (decide before `scn-media` ships in builds).
- Exact gpui-kit/gpui-pre version to pin, and when to move to Zed's official standalone `gpui` crate once it's published. Blocks M0 (UI-001 spike).
- Whether `scn-mcp` should own the tool *definitions* while `scn-ai` only consumes them, or whether a thin `scn-tools` crate is needed. Revisit at M7.

## Tasks

### M0

- [ ] **ARC-001** · M0 · Create the root Cargo workspace and pin the toolchain
  - Files: `Cargo.toml`, `rust-toolchain.toml`, `.cargo/config.toml`
  - Depends: DEV-001
  - Done when: `cargo metadata` succeeds; the toolchain is pinned to a stable version with rustfmt and clippy; `[workspace.dependencies]` and `[workspace.package]` (edition 2024, licence `MIT OR Apache-2.0`) are defined.
  - Linear: —
- [ ] **ARC-002** · M0 · Add lint and format config, plus the cargo-deny policy
  - Files: `rustfmt.toml`, `deny.toml`, `Cargo.toml`
  - Depends: ARC-001
  - Done when: `[workspace.lints]` sets the clippy and rust lints (for example `unsafe_code = "deny"` except in `scn-media`); `cargo fmt --check` and `cargo deny check` pass on the empty workspace; the allowed licences cover MIT/Apache/BSD/ISC/Zlib/Unicode/MPL-2.0 and LGPL only for ffmpeg.
  - Linear: —
- [ ] **ARC-003** · M0 · Stub the `scn-registry` crate
  - Files: `crates/scn-registry/Cargo.toml`, `crates/scn-registry/src/lib.rs`
  - Depends: ARC-001
  - Done when: the crate builds and has a doc comment describing its responsibility; `crates/scn-registry/data/.gitkeep` exists.
  - Linear: —
- [ ] **ARC-004** · M0 · Stub the `scn-model` crate
  - Files: `crates/scn-model/Cargo.toml`, `crates/scn-model/src/lib.rs`
  - Depends: ARC-003
  - Done when: the crate builds and depends on `scn-registry` only.
  - Linear: —
- [ ] **ARC-005** · M0 · Stub the `scn-format` crate
  - Files: `crates/scn-format/Cargo.toml`, `crates/scn-format/src/lib.rs`
  - Depends: ARC-004
  - Done when: the crate builds and depends on `scn-model`.
  - Linear: —
- [ ] **ARC-006** · M0 · Stub the `scn-sync` crate
  - Files: `crates/scn-sync/Cargo.toml`, `crates/scn-sync/src/lib.rs`
  - Depends: ARC-004
  - Done when: the crate builds and depends on `scn-model` and `scn-registry`.
  - Linear: —
- [ ] **ARC-007** · M0 · Stub the `scn-runtime` crate
  - Files: `crates/scn-runtime/Cargo.toml`, `crates/scn-runtime/src/lib.rs`
  - Depends: ARC-001
  - Done when: the crate builds with no internal dependencies (it's a leaf).
  - Linear: —
- [ ] **ARC-008** · M0 · Stub the `scn-media` crate
  - Files: `crates/scn-media/Cargo.toml`, `crates/scn-media/src/lib.rs`
  - Depends: ARC-001
  - Done when: the crate builds with no internal dependencies (it's a leaf). ffmpeg isn't linked yet.
  - Linear: —
- [ ] **ARC-009** · M0 · Stub the `scn-render` crate
  - Files: `crates/scn-render/Cargo.toml`, `crates/scn-render/src/lib.rs`
  - Depends: ARC-006, ARC-007
  - Done when: the crate builds and depends on `scn-model`, `scn-sync` and `scn-runtime`.
  - Linear: —
- [ ] **ARC-010** · M0 · Stub the `scn-export` crate
  - Files: `crates/scn-export/Cargo.toml`, `crates/scn-export/src/lib.rs`
  - Depends: ARC-005, ARC-008, ARC-009
  - Done when: the crate builds, has a `keynote` feature gated on `cfg(target_os = "macos")`, and depends on format, render and media.
  - Linear: —
- [ ] **ARC-011** · M0 · Stub the `scn-mcp` crate
  - Files: `crates/scn-mcp/Cargo.toml`, `crates/scn-mcp/src/lib.rs`
  - Depends: ARC-005, ARC-009
  - Done when: the crate builds and depends on model, format and render.
  - Linear: —
- [ ] **ARC-012** · M0 · Stub the `scn-ai` crate
  - Files: `crates/scn-ai/Cargo.toml`, `crates/scn-ai/src/lib.rs`
  - Depends: ARC-011
  - Done when: the crate builds and depends on `scn-mcp` and `scn-model`.
  - Linear: —
- [ ] ~~**ARC-013** · M0 · Stub the `scn-ui` crate with gpui-kit pinned to an exact version~~ (Struck: duplicate of UI-003, which owns the `scn-ui` crate.)
  - Files: `crates/scn-ui/Cargo.toml`, `crates/scn-ui/src/lib.rs`
  - Depends: ARC-006, ARC-008, ARC-009, ARC-010, ARC-012
  - Done when: the crate builds with `gpui-kit = "=<version>"`; no other crate depends on gpui-kit.
  - Linear: —
- [ ] **ARC-014** · M0 · Stub the `scenima` binary
  - Files: `crates/scenima/Cargo.toml`, `crates/scenima/src/main.rs`
  - Depends: UI-003
  - Done when: `cargo run -p scenima -- --version` prints the version.
  - Linear: —
- [ ] **ARC-015** · M0 · Stub the Python package (uv project)
  - Files: `python/pyproject.toml`, `python/scenima/__init__.py`
  - Depends: —
  - Done when: `uv sync` in `python/` creates a venv with Manim CE pinned; `python -c "import scenima"` works; `uv.lock` is committed.
  - Linear: —
- [ ] **ARC-016** · M0 · Set up tracing (stderr in dev, rolling file in release)
  - Files: `crates/scenima/src/logging.rs`, `crates/scenima/src/main.rs`
  - Depends: ARC-014
  - Done when: `RUST_LOG=debug cargo run -p scenima` prints spans; a release build writes to the log directory; a unit test checks that `Secret<T>` redacts its `Debug` output.
  - Linear: —
- [ ] ~~**ARC-017** · M0 · Spike: gpui-kit hello window with a dock and theme switching~~ (Struck: merged into spike UI-001. Record its findings in this doc too.)
  - Files: `crates/scn-ui/src/lib.rs`, `crates/scenima/src/main.rs`, `docs/dev/01-architecture.md`
  - Depends: ARC-014
  - Done when: a window opens on macOS and Linux (X11 and Wayland) with a two-panel dock and a dark/light toggle; the findings (pinned version, build deps, problems) are written up in this doc.
  - Linear: —
- [ ] **ARC-018** · M0 · Add the CLI skeleton (`gui` default, `render`, `export`, `mcp` subcommands)
  - Files: `crates/scenima/src/cli.rs`, `crates/scenima/src/main.rs`
  - Depends: ARC-014
  - Done when: `scenima --help` lists the subcommands; the non-GUI subcommands exit with "not implemented" (code 2); `clap` parse tests pass.
  - Linear: —
- [ ] **ARC-019** · M0 · Add `AppPaths` (config/data/cache/log/recovery dirs) with the `SCENIMA_HOME` override
  - Files: `crates/scenima/src/paths.rs`
  - Depends: ARC-014
  - Done when: unit tests cover macOS, Linux and `SCENIMA_HOME` resolution; `scenima --print-paths` shows them.
  - Linear: —

### M1

- [ ] **ARC-020** · M1 · Bridge the tokio runtime to GPUI
  - Files: `crates/scenima/src/runtime.rs`, `crates/scn-ui/src/tokio_bridge.rs`
  - Depends: UI-003
  - Done when: the app owns a 2-thread tokio runtime; a helper runs a tokio future and delivers its result to a GPUI entity; a test does this round trip without blocking the UI thread.
  - Linear: —
- [ ] **ARC-021** · M1 · Add settings (`settings.toml`) with `[experimental]` flags
  - Files: `crates/scenima/src/settings.rs`, `crates/scenima/src/flags.rs`
  - Depends: ARC-019
  - Done when: settings load with defaults, unknown keys are kept, a broken file falls back to defaults with a warning, and `Flags` is readable app-wide; round-trip tests pass.
  - Linear: —
- [ ] **ARC-022** · M1 · Enforce the crate dependency graph in a test
  - Files: `crates/scenima/tests/dep_graph.rs`
  - Depends: ARC-014
  - Done when: the test reads `cargo metadata`, fails if any crate other than `scn-ui`/`scenima` depends on gpui/gpui-kit or if an edge goes against the graph in this doc, and runs in CI.
  - Linear: —
- [ ] **ARC-023** · M1 · Wire the walking skeleton together (open deck → canvas → render → present → export)
  - Files: `crates/scenima/src/app.rs`, `crates/scenima/src/main.rs`
  - Depends: ARC-020, DOC-005, DOC-006, RUN-017, UI-017, PRE-002, EXP-012
  - Done when: opening the sample deck shows the slide, present plays the clip, and export writes HTML. This is the M1 demo.
  - Linear: —

### M2

- [ ] **ARC-024** · M2 · Set up a bench harness and record performance baselines
  - Files: `crates/scn-model/benches/oplog.rs`, `crates/scn-format/benches/scn_io.rs`, `docs/dev/01-architecture.md`
  - Depends: DOC-007, DOC-006
  - Note: the lifter benchmark is added later, in SYN-043 (M9), once the lifter exists (M3).
  - Done when: `cargo bench` runs criterion benches; baseline numbers are recorded in this doc; CI runs them weekly and posts a non-blocking report.
  - Linear: —
- [ ] **ARC-025** · M2 · Add a panic hook and local crash log, with a notice on next start
  - Files: `crates/scenima/src/crash.rs`, `crates/scenima/src/main.rs`
  - Depends: ARC-016, ARC-019
  - Done when: a forced panic writes `crash-*.log` with a backtrace and recent logs, and the next start shows a "Scenima crashed last time" notice with an "open folder" action.
  - Linear: —
- [ ] **ARC-026** · M2 · Define the user-facing error code catalogue
  - Files: `crates/scn-model/src/error_code.rs`, `docs/dev/01-architecture.md`
  - Depends: ARC-004
  - Done when: an `ErrorCode` enum with stable string codes exists; every crate's error maps to a code; this doc lists all codes with guidance text keys.
  - Linear: —

### M4

- [ ] **ARC-027** · M4 · Add profiling mode (`SCENIMA_PROFILE=1` → Chrome trace file)
  - Files: `crates/scenima/src/logging.rs`
  - Depends: ARC-016
  - Done when: running with the variable writes a `trace-*.json` that opens in Perfetto and shows op, render and RPC spans.
  - Linear: —

### M6

- [ ] **ARC-028** · M6 · Write the threat model (trust mode, workers, assets, decks from the internet)
  - Files: `docs/dev/01-architecture.md`
  - Depends: PRE-033
  - Done when: this doc has a threat-model section listing assets, entry points and mitigations; the open risks are filed as tasks.
  - Linear: —

### M7

- [ ] **ARC-029** · M7 · Security review of the AI and MCP boundaries
  - Files: `docs/dev/01-architecture.md`
  - Depends: AI-061, AI-025
  - Done when: tests show the endpoint refuses a missing or wrong token and non-localhost connections; agents get no fs/terminal capabilities; findings are recorded here.
  - Linear: —

### M9

- [ ] **ARC-030** · M9 · Verify performance budgets on reference hardware
  - Files: `docs/dev/01-architecture.md`
  - Depends: ARC-024, ARC-027
  - Done when: every budget in the table is measured on macOS and Linux, and any misses have a fix task or an ADR that relaxes the budget.
  - Linear: —
- [ ] **ARC-031** · M9 · Add opt-in crash reports (Sentry, `crash-reports` feature)
  - Files: `crates/scenima/src/crash.rs`, `crates/scenima/Cargo.toml`, `crates/scenima/src/settings.rs`
  - Depends: ARC-025, ARC-021
  - Done when: reports are sent only after the first-run opt-in; turning it off stops them; no secrets or deck content leave the machine (checked with a redaction test).
  - Linear: —
- [ ] **ARC-032** · M9 · Audit user-facing strings (everything goes through `t!()`)
  - Files: `crates/scn-ui/src/i18n.rs`, `crates/scn-ui/locales/en.toml`
  - Depends: UI-070
  - Done when: a lint script finds no string literals in `scn-ui` views outside `t!()`, and `en.toml` is complete.
  - Linear: —
- [ ] **ARC-033** · M9 · Accessibility audit (keyboard paths, AccessKit roles, contrast)
  - Files: `docs/dev/01-architecture.md`
  - Depends: UI-070
  - Done when: every main flow can be done with the keyboard alone; VoiceOver and Orca read the main panels; theme contrast meets WCAG AA; gaps become tasks.
  - Linear: —
