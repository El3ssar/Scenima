# Runtime & rendering

## Summary

This area covers everything between "the model produced Manim code" and "pixels on screen":

- **Runtime**: an isolated Python 3.12 + Manim CE environment that the app manages through uv, plus optional TinyTeX.
- **Worker pool**: long-lived Python processes that speak JSON-RPC over stdio.
- **Sprite rendering**: per-object transparent images for the editing canvas.
- **Clip rendering**: one H.264 clip per step, a reversed copy, posters and loop flags.
- **Render scheduler and cache**.
- **`scn-media`**: decodes clips into frames for GPUI, for both preview and presenting.

Crates: `scn-runtime`, `scn-render`, `scn-media`, plus the `python/scenima/worker/` subpackage.

## Decisions

- **D-RUN-01 · App-managed runtime through uv** (from D6). The app bundles a `uv` binary. On first run it installs a pinned CPython 3.12, creates a venv, and installs pinned Manim CE plus the `scenima` package from a hash-locked requirements file. Everything lives in the app's data directory, never in the user's global Python. *Why:* installing Manim is the main onboarding pain, and uv is fast, reproducible and licensed MIT/Apache.
- **D-RUN-02 · The runtime is versioned in lockstep with the app** (from D34). `runtime.toml` pins the Python, Manim CE and `scenima` versions. Its hash is the **runtime id**. Each runtime id gets its own directory, so an upgrade installs side by side and swaps atomically.
- **D-RUN-03 · TeX is optional** (from D6). We detect a system TeX (`latex` + `dvisvgm`). If none is found, the user can opt into a TinyTeX download with the packages Manim needs. A deck without `Tex`/`MathTex` never needs TeX.
- **D-RUN-04 · "Use my own environment" override** (from D6). Advanced users can point to an existing interpreter. We check that its Manim version falls in our supported range, and with the user's consent we install the `scenima` package into it.
- **D-RUN-05 · Worker pool speaking JSON-RPC 2.0 over stdio, one JSON object per line** (from D34). Workers stay alive, so Manim is imported once. The default pool size is `clamp(physical_cores - 1, 1, 4)` and can be changed in settings. stdout carries only the protocol; Python's `sys.stdout` is redirected to stderr, and stderr is captured as logs.
- **D-RUN-06 · Cancellation is cooperative first, then a hard kill.** A hook between `play()` calls checks a cancel flag. If the worker hasn't stopped after a 2 s grace period, it is killed and restarted. *Why:* Manim can't be interrupted safely in the middle of an animation, and restarting a worker costs about 1–2 s.
- **D-RUN-07 · Sprites are rendered by advancing to each step's end state** (from D10, the Manimble technique). The worker runs `construct()` with animations skipped. At each `pause()` boundary it maps the live top-level Mobjects to their **variable names**, which are our object IDs (D13), by reading the caller's `f_locals`. It then renders each object alone onto a transparent canvas and returns a PNG plus bounds in scene units.
- **D-RUN-08 · Clips are cut at `pause()` boundaries using Manim sections.** `scenima`'s `Slide.pause()` calls `next_section()`, and the worker renders with `save_sections=True`, so Manim CE produces one video per step natively. *Why:* we reuse Manim's own partial-movie caching instead of reinventing it.
- **D-RUN-09 · The clip encoding profile is fixed** (from D29). H.264 High profile, level ≤ 4.2, `yuv420p`, even dimensions, `+faststart`, no audio track. Two quality presets: **draft** (480p30, keyframe every 10 frames for scrubbing) and **final** (the deck's resolution and fps, normal GOP). *Why:* this one profile plays in Scenima, every browser, PowerPoint and Keynote.
- **D-RUN-10 · Each step gets a pre-rendered reversed clip** (from D24). The worker builds it after rendering with PyAV, in chunks for long clips. We never decode backwards at playback time.
- **D-RUN-11 · Content-addressed render cache.** The key is `blake3(kind, quality, codegen output for the slide (including the carry-over predecessor's key), sorted asset hashes, theme tokens, runtime id)`. Location: `~/Library/Caches/Scenima/renders` on macOS, `$XDG_CACHE_HOME/scenima/renders` on Linux. Eviction is LRU with a 10 GB cap by default.
- **D-RUN-12 · Priority scheduler** (from D18). Priorities, highest first:
  - **P0**: sprites for the visible slide
  - **P1**: the clip for the selected step
  - **P2**: the other steps of the visible slide
  - **P3**: neighbouring slides (±2)
  - **P4**: background work for the rest of the deck
  Edits are debounced by 300 ms. A newer job with the same `(slide, kind, quality)` replaces an older one that is queued or running. Unlinked slides render in parallel; linked slides wait for their predecessor's key.
- **D-RUN-13 · `scn-media` uses `ffmpeg-next` against our own LGPL-only FFmpeg build, shipped as a shared library inside the app bundle by default** (refines D20). We need only the native H.264 decoder and the MP4 demuxer, so a minimal LGPL build is enough, and GPL components (x264) are never linked into the app. D20 said "statically linked". Static linking of LGPL code into our Apache/MIT binary carries relinking obligations, so **the M0 spike (RUN-002) makes the final call**. If we choose static linking, we write an ADR and ship the object files needed for relinking. *Why not `ffmpeg-sidecar`?* Piping raw frames from a separate `ffmpeg` process doubles memory copies and makes exact seeking clumsy.
- **D-RUN-14 · Frames reach GPUI as BGRA `RenderImage`s from a ring buffer.** A decoder thread per active clip produces frames, and the player clock picks which one to show. The sequencer pre-rolls the next clip so step changes are gapless.
- **D-RUN-15 · Golden render tests run in a separate CI job** (from D41). A small fixture set is rendered at a fixed quality and compared frame-by-frame with a tolerance. The job runs nightly and whenever runtime or render paths change. Only one fixture needs TeX.

## Design

### Directory layout

| What | macOS | Linux |
|---|---|---|
| Runtime | `~/Library/Application Support/Scenima/runtime/<runtime-id>/` | `$XDG_DATA_HOME/scenima/runtime/<runtime-id>/` |
| uv cache | `…/Scenima/uv-cache/` | `$XDG_CACHE_HOME/scenima/uv-cache/` |
| TinyTeX | `…/Scenima/tex/<tinytex-version>/` | `$XDG_DATA_HOME/scenima/tex/<ver>/` |
| Render cache | `~/Library/Caches/Scenima/renders/<k[0..2]>/<key>/` | `$XDG_CACHE_HOME/scenima/renders/…` |
| Worker logs | `~/Library/Logs/Scenima/workers/` | `$XDG_STATE_HOME/scenima/logs/workers/` |

`runtime/<id>/installed.json` records the versions, install time and a verification result. Its presence means the install completed; the install writes it last.

### Install pipeline

```mermaid
flowchart LR
  A[Locate bundled uv] --> B[uv python install 3.12<br/>UV_PYTHON_INSTALL_DIR]
  B --> C[uv venv runtime/&lt;id&gt;/venv]
  C --> D[uv pip install --require-hashes<br/>-r runtime.lock]
  D --> E[verify: python -m scenima.worker --selftest]
  E --> F[write installed.json]
  F --> G{Deck uses TeX and<br/>no system TeX?}
  G -- offer --> H[TinyTeX download + tlmgr install<br/>standalone preview doublestroke ...]
```

- Every step reports progress events (`StepStarted`, `Progress{bytes,total}`, `Log(line)`, `StepDone`, `Failed{step, hint}`) to the onboarding screen.
- The pipeline is idempotent: re-running it resumes from the first step that is incomplete.
- Linux needs system `cairo` and `pango` libraries for pycairo and ManimPango. The doctor detects them and shows the distro-specific command to install them (see Open questions).

### Worker protocol (`protocol_version = 1`)

Transport: JSON-RPC 2.0, one compact JSON object per line on stdin/stdout, UTF-8. Bulky outputs (PNGs, MP4s) are written to files under the job's output directory, and the reply carries only their paths.

| Method | Params | Result |
|---|---|---|
| `hello` | `{protocol_version}` | `{protocol_version, python, manim, scenima, capabilities[]}` |
| `ping` | `{}` | `{pong: true}` |
| `introspect` | `{modules[]}` | registry JSON (classes, signatures, defaults, docstrings) |
| `render_sprites` | `{job_id, code, scene, steps: [k…] or "all", quality, out_dir, assets_dir, config}` | `{steps: [{index, objects: [{id, png, bbox:{x,y,w,h}, z}], frame_png}]}` |
| `render_step_clips` | `{job_id, code, scene, steps, quality, out_dir, assets_dir, config, reverse: bool}` | `{clips: [{index, forward, reverse?, duration_s, fps, frames, first_png, last_png, loop}]}` |
| `render_latex` | `{job_id, tex, preamble, color, out_dir}` | `{svg, png, bbox}` |
| `cancel` | `{job_id}` | `{cancelled: bool}` |
| `shutdown` | `{}` | `{}` and the worker exits 0 |

Notifications from the worker: `progress {job_id, step, fraction}` and `log {level, msg}`.

Errors use the JSON-RPC `error` with `data: {kind: "python"|"latex"|"timeout"|"cancelled", message, traceback?, generated_line?, tex_log_excerpt?}`. `generated_line` is mapped back to a model object through the codegen source map from SYN.

Timeouts by request type: `ping`/`hello` 5 s; sprites 60 s; LaTeX 30 s; clips `max(120 s, 4 × expected duration)`. A timeout triggers the cancel-then-kill path.

### Worker lifecycle

```mermaid
stateDiagram-v2
  [*] --> Spawning
  Spawning --> Ready: hello ok
  Spawning --> Failed: exit / timeout
  Ready --> Busy: request
  Busy --> Ready: result
  Busy --> Cancelling: cancel / timeout
  Cancelling --> Ready: cooperative stop
  Cancelling --> Restarting: grace 2s elapsed (kill)
  Busy --> Restarting: crash (EOF / exit)
  Restarting --> Spawning: backoff 0.5s→8s
  Failed --> [*]
```

If a worker crashes repeatedly (5 times within 60 s), the pool is marked unhealthy and the UI points to `scenima doctor`.

### Sprite rendering detail

1. Apply the deck config (resolution, background, theme) with `tempconfig`. Resolve embedded assets from `assets_dir`.
2. Execute `construct()` with `skip_animations=True`. `Slide.pause()` is wrapped so that at each boundary it calls `snapshot(step_index, caller_frame.f_locals)`.
3. A snapshot walks `scene.mobjects`. Each mobject is matched to a local name by identity, and that name becomes its object ID. Raw code regions are matched to their region ID through a `scenima.region("id")` context manager that codegen emits. Anything still unmatched is grouped as `__anon_<n>`.
4. Each object is rendered alone on a transparent camera at the target resolution. Its bounds come from `get_critical_point`, converted to scene units.
5. A full frame is also rendered for the background "verify" pass (D10).

### Render scheduling and cache

```mermaid
flowchart TB
  E[Model op applied] --> D[debounce 300ms]
  D --> K[compute keys per slide/kind/quality<br/>via codegen + hashes]
  K --> C{cache hit?}
  C -- yes --> R[publish result]
  C -- no --> Q[priority queue P0..P4]
  Q --> P[worker pool]
  P --> W[write to cache atomically<br/>tmp dir + rename]
  W --> R
  V[UI viewport/selection] -->|priority hints| Q
```

- Linked slides (carry-over, D18): the predecessor's key is part of the successor's key, so editing slide N invalidates every slide linked after it.
- Results are written to `<key>.tmp/` and then renamed, so a crash never leaves a half-written cache entry.
- Present-ready (PRE) and export always need **final** quality. The editor uses **draft** quality.

### `scn-media` playback

- `Decoder`: opens an MP4, gives exact `fps`/`frames`/`duration`, decodes to BGRA, and seeks to a frame by jumping to the previous keyframe and decoding forward.
- `Player`: clock (play, pause, rate), `hold_last_frame`, `loop`, frame ring buffer (8 frames), and frame-ready signals for the UI.
- `Sequencer`: a queue of clips (forward or reverse) with pre-roll of the next one; it emits `ClipFinished`, which drives step navigation (PRE).
- `VideoView` (in `scn-ui`): a GPUI element that pulls the current frame and paints it at the slide size, letterboxed.

### Edge cases

- **A deck opened while the runtime is still installing.** Show embedded renders or posters if the deck has them, and queue jobs until the runtime is ready.
- **LaTeX missing and the deck uses MathTex.** The job fails with `kind: latex`, and the UI offers the TinyTeX install.
- **Disk full while writing the cache.** The job fails and the temporary directory is removed. A cache GC pass is forced.
- **The user switches env (D-RUN-04).** The runtime id changes, so every key changes too and old cache entries simply age out.
- **Very long clips (> 2 min) in a step.** The reverse is built in 10 s chunks in parallel, and the UI warns that the step is unusually long.

## Open questions

- Do pycairo and ManimPango wheels need system cairo and pango on every supported Linux distro, or can we vendor them? Is a Flatpak runtime enough? **Blocks M1** (onboarding on Linux); answered by RUN-001.
- Do PyAV's wheels include an H.264 *encoder* (libx264, which is GPL) on every platform? If not, we fall back to `libopenh264`. **Blocks M1**; answered by RUN-001.
- Can we keep a draft-quality scrub that stays smooth with the short-GOP setting? Or should the editor use an intra-only or PNG-sequence proxy instead? **Blocks M4**.
- Should FFmpeg be linked statically or as a bundled shared library (D-RUN-13)? **Blocks M1**; answered by RUN-002, with an ADR if we choose static.
- Default cache cap and per-deck pinning (keep a deck's renders even under LRU pressure)? **Blocks M4**.

## Tasks

### M0

- [ ] **RUN-001** · M0 · Spike: uv-managed Python + Manim CE install and a worker `ping`
  - Files: `spikes/uv-worker/src/main.rs`, `spikes/uv-worker/worker.py`, `docs/dev/04-runtime-rendering.md`
  - Depends: ARC-001
  - Done when: the finding is written up in this doc, covering install time and size on macOS and Linux, whether system cairo/pango is required on Linux, whether PyAV can encode H.264, and the cold-start and ping round-trip times.
  - Linear: —
- [ ] **RUN-002** · M0 · Spike: decode H.264 with `ffmpeg-next` and show the frames in a GPUI window
  - Files: `spikes/ffmpeg-gpui/src/main.rs`, `spikes/ffmpeg-gpui/Cargo.toml`, `docs/dev/04-runtime-rendering.md`
  - Depends: ARC-001
  - Done when: a 1080p60 clip plays smoothly on macOS and Linux; CPU use and frame pacing are recorded; and the static-vs-shared linking choice and the LGPL build recipe are written here (or an ADR is opened).
  - Linear: —

### M1

- [ ] **RUN-010** · M1 · Runtime manifest (`runtime.toml`) and runtime id
  - Files: `crates/scn-runtime/runtime.toml`, `crates/scn-runtime/src/manifest.rs`
  - Depends: RUN-001
  - Done when: a unit test parses the pinned Python, Manim and `scenima` versions, and the runtime id is a stable hash of the file.
  - Linear: —
- [ ] **RUN-011** · M1 · Per-OS paths for the runtime, caches, logs and TeX
  - Files: `crates/scn-runtime/src/paths.rs`
  - Depends: RUN-010
  - Done when: unit tests assert the macOS and Linux layouts from the Design table, and an env override (`SCENIMA_HOME`) redirects every path for tests.
  - Linear: —
- [ ] **RUN-012** · M1 · Locate and invoke uv, streaming its output
  - Files: `crates/scn-runtime/src/uv.rs`
  - Depends: RUN-011
  - Done when: a test using a fake `uv` script checks binary resolution (bundled → `SCENIMA_UV` → `PATH` in dev builds), that the env vars (`UV_PYTHON_INSTALL_DIR`, `UV_CACHE_DIR`) are passed, and that output is streamed line by line.
  - Linear: —
- [ ] **RUN-013** · M1 · Hash-locked worker requirements
  - Files: `python/runtime-requirements.in`, `crates/scn-runtime/README.md`
  - Depends: RUN-010, ARC-015
  - Done when: `uv pip compile --generate-hashes` produces `python/runtime.lock` (generated), and the README documents how to regenerate it whenever `runtime.toml` changes.
  - Linear: —
- [ ] **RUN-014** · M1 · Idempotent install pipeline with progress events
  - Files: `crates/scn-runtime/src/install.rs`, `crates/scn-runtime/src/progress.rs`
  - Depends: RUN-012, RUN-013
  - Done when: an `#[ignore]` integration test (run in the runtime CI job) installs into a temp `SCENIMA_HOME` and writes `installed.json`; a second run is a no-op; and killing it midway then re-running resumes the install.
  - Linear: —
- [ ] **RUN-015** · M1 · JSON-RPC protocol types (Rust side)
  - Files: `crates/scn-runtime/src/protocol.rs`
  - Depends: ARC-001
  - Done when: serde types exist for every method, notification and error in the Design table, and insta snapshots pin their JSON shape.
  - Linear: —
- [ ] **RUN-016** · M1 · Python worker RPC loop: `hello`, `ping`, `shutdown`, `--selftest`
  - Files: `python/scenima/worker/__main__.py`, `python/scenima/worker/rpc.py`
  - Depends: ARC-015
  - Done when: pytest covers line framing, an unknown method returning an error, `print()` going to stderr, and `--selftest` importing Manim and exiting 0.
  - Linear: —
- [ ] **RUN-017** · M1 · Rust worker handle: spawn, request/response, clean shutdown
  - Files: `crates/scn-runtime/src/worker.rs`
  - Depends: RUN-014, RUN-015, RUN-016
  - Done when: an integration test spawns the worker, checks `hello` versions against the manifest, sends 100 pings concurrently with request IDs matched, and shuts down with exit code 0.
  - Linear: —
- [ ] **RUN-018** · M1 · Python: `render_step_clips` v0 (forward clips via sections)
  - Files: `python/scenima/worker/render.py`, `python/scenima/worker/config.py`
  - Depends: RUN-016, SYN-006
  - Done when: a pytest renders a two-step fixture slide at draft quality into two MP4s with the D-RUN-09 profile, verified by `ffprobe`, and the deck config (resolution, background) is applied.
  - Linear: —
- [ ] **RUN-019** · M1 · Python: `render_sprites` v0 (end-state snapshot, per-object PNG and bounds)
  - Files: `python/scenima/worker/sprites.py`
  - Depends: RUN-018
  - Done when: for a fixture slide containing `title = Text(...)` and `eq = MathTex(...)`, a pytest gets back two transparent PNGs with IDs `title` and `eq` and correct bounds within 1 px.
  - Linear: —
- [ ] **RUN-020** · M1 · `scn-render` job API v0 on a single worker
  - Files: `crates/scn-render/src/lib.rs`, `crates/scn-render/src/job.rs`
  - Depends: RUN-017, SYN-005
  - Done when: `Renderer::submit(RenderJob{slide, kind, quality})` takes a model slide, runs codegen, calls the worker and returns typed sprite/clip results; an integration test renders the walking-skeleton fixture.
  - Linear: —
- [ ] **RUN-021** · M1 · Content-addressed cache v0
  - Files: `crates/scn-render/src/cache.rs`
  - Depends: RUN-020
  - Done when: unit tests show that keys change with code, assets, theme, quality and runtime id and with nothing else; a second identical submit is served from the cache without calling the worker; and writes use tmp-dir + rename.
  - Linear: —
- [ ] **RUN-022** · M1 · Provision FFmpeg for development and CI
  - Files: `scripts/setup-ffmpeg.sh`, `crates/scn-media/build.rs`
  - Depends: RUN-002, DEV-009
  - Done when: a fresh macOS or Linux checkout builds `scn-media` after running the script, and CI uses the same script.
  - Linear: —
- [ ] **RUN-023** · M1 · `scn-media` decoder v0
  - Files: `crates/scn-media/src/decoder.rs`, `crates/scn-media/src/lib.rs`
  - Depends: RUN-022
  - Done when: tests on a committed tiny fixture MP4 check the frame count, fps and duration, decode frame 0 and the last frame to BGRA, and check pixels against a reference.
  - Linear: —
- [ ] **RUN-024** · M1 · `scn-media` player v0: play, pause and hold the last frame
  - Files: `crates/scn-media/src/player.rs`, `crates/scn-media/src/clock.rs`
  - Depends: RUN-023
  - Done when: tests with a mock clock check that the right frame is chosen at time t, that the player stops on the last frame, and that `ClipFinished` is emitted.
  - Linear: —
- [ ] **RUN-025** · M1 · GPUI `VideoView` element
  - Files: `crates/scn-ui/src/media/video_view.rs`, `crates/scn-ui/src/media/mod.rs`
  - Depends: RUN-024, UI-015
  - Done when: the app shows a rendered step clip playing in the canvas area, letterboxed, without tearing at 60 fps (checked by hand on both OSes).
  - Linear: —
- [ ] **RUN-026** · M1 · Runtime setup screen for first run
  - Files: `crates/scn-ui/src/onboarding/runtime_setup.rs`
  - Depends: RUN-014, UI-015
  - Done when: launching with an empty `SCENIMA_HOME` shows per-step progress, then a success screen; a failure shows the step, a hint, and "Copy log".
  - Linear: —
- [ ] **RUN-027** · M1 · Doctor v0: a health report
  - Files: `crates/scn-runtime/src/doctor.rs`
  - Depends: RUN-017
  - Done when: `Doctor::run()` reports the status of Python, Manim, `scenima`, TeX (system or TinyTeX) and the Linux cairo/pango libraries, each with a fix hint; unit tests cover every status.
  - Linear: —

### M2

- [ ] **RUN-030** · M2 · Worker pool with crash recovery
  - Files: `crates/scn-runtime/src/pool.rs`
  - Depends: RUN-017
  - Done when: tests show that N workers serve requests in parallel; that killing a worker mid-request returns `WorkerCrashed` and the pool restores N workers with backoff; and that 5 crashes within 60 s mark the pool unhealthy.
  - Linear: —
- [ ] **RUN-031** · M2 · Timeouts and cancellation (cooperative, then a hard kill)
  - Files: `crates/scn-runtime/src/cancel.rs`, `python/scenima/worker/cancel.py`
  - Depends: RUN-030
  - Done when: an integration test cancels a long clip render, which stops at the next `play()` boundary; a stuck job (`while True`) is killed after 2 s and the worker restarts.
  - Linear: —
- [ ] **RUN-032** · M2 · Worker log capture and per-job logs
  - Files: `crates/scn-runtime/src/logs.rs`, `python/scenima/worker/logging.py`
  - Depends: RUN-030
  - Done when: worker stderr goes to `tracing` with the worker ID; each job's log is kept and can be fetched by job ID; and log files rotate at 10 MB.
  - Linear: —
- [ ] **RUN-033** · M2 · Structured render errors mapped back to the model
  - Files: `python/scenima/worker/errors.py`, `crates/scn-render/src/error.rs`
  - Depends: RUN-020, SYN-005
  - Done when: fixtures with a Python error, a LaTeX error and a timeout each produce a `RenderError` carrying the right `kind`; a Python error points to the object it came from; and a LaTeX error includes a log excerpt.
  - Linear: —
- [ ] **RUN-034** · M2 · TeX detection and the optional TinyTeX install
  - Files: `crates/scn-runtime/src/tex.rs`
  - Depends: RUN-012, RUN-027
  - Done when: unit tests detect a system TeX via `PATH`; an `#[ignore]` integration test installs TinyTeX with checksum verification plus Manim's required packages; and the doctor reflects the result.
  - Linear: —
- [ ] **RUN-035** · M2 · `render_latex` fast path for inspector previews
  - Files: `python/scenima/worker/latex.py`, `crates/scn-render/src/latex.rs`
  - Depends: RUN-030, RUN-021
  - Done when: rendering a cached formula takes < 5 ms and an uncached one < 1.5 s warm (measured); invalid TeX returns `kind: latex` with an excerpt.
  - Linear: —
- [ ] **RUN-036** · M2 · Python `introspect` method for registry generation
  - Files: `python/scenima/worker/introspect.py`
  - Depends: RUN-016
  - Done when: `introspect` on `manim` returns every public Mobject and Animation subclass with parameters, defaults, annotations and docstrings, and a pytest snapshot pins the JSON shape the registry generator relies on.
  - Linear: —
- [ ] **RUN-037** · M2 · Materialise embedded assets for workers
  - Files: `crates/scn-render/src/assets.rs`
  - Depends: RUN-020, DOC-022
  - Done when: assets referenced by a slide are extracted once to `cache/assets/<hash>.<ext>`, jobs receive `assets_dir`, and their hashes feed the cache key.
  - Linear: —
- [ ] **RUN-038** · M2 · Per-object sprite caching and incremental sprite jobs
  - Files: `crates/scn-render/src/sprites.rs`
  - Depends: RUN-021, RUN-030
  - Done when: moving one object re-renders only that object's sprite (the worker is asked for 1 object, not N), checked through a test with an instrumented worker.
  - Linear: —
- [ ] **RUN-039** · M2 · Background verify render (full frame) swapped in after compositing
  - Files: `crates/scn-render/src/verify.rs`
  - Depends: RUN-038
  - Done when: after an edit settles, a full-frame render of the step's end state is produced and published; a test confirms it runs at P2 and is superseded by later edits.
  - Linear: —
- [ ] **RUN-040** · M2 · Golden render test harness and CI job
  - Files: `crates/scn-render/tests/golden.rs`, `.github/workflows/render-golden.yml`
  - Depends: RUN-020, DEV-009
  - Done when: four fixtures (text, shapes, MathTex, transform) render and match reference frames within the tolerance; the job runs nightly and on changes to `crates/scn-render|scn-runtime|python/**`; `UPDATE_GOLDEN=1` refreshes the references.
  - Linear: —
- [ ] **RUN-041** · M2 · Use-my-own-environment override
  - Files: `crates/scn-runtime/src/custom_env.rs`
  - Depends: RUN-027, UI-045
  - Done when: pointing to an interpreter checks the Manim version range, asks before installing `scenima`, switches the runtime id, and the doctor reports "custom env".
  - Linear: —

### M4

- [ ] **RUN-050** · M4 · Encoding profiles: draft and final quality
  - Files: `crates/scn-render/src/quality.rs`, `python/scenima/worker/encode.py`
  - Depends: RUN-018
  - Done when: `ffprobe` checks on rendered fixtures confirm the D-RUN-09 profile (High ≤4.2, yuv420p, even dimensions, faststart, no audio) and draft clips have a keyframe interval ≤ 10.
  - Linear: —
- [ ] **RUN-051** · M4 · Reversed clips
  - Files: `python/scenima/worker/reverse.py`
  - Depends: RUN-050
  - Done when: frame i of the reversed clip equals frame (N-1-i) of the forward clip within the codec tolerance; clips over 10 s are reversed in parallel chunks.
  - Linear: —
- [ ] **RUN-052** · M4 · Clip manifest: posters, loop flag, durations
  - Files: `python/scenima/worker/render.py`, `crates/scn-render/src/clip.rs`
  - Depends: RUN-051, DOC-028
  - Done when: each step's result includes the forward and reverse clips, `first_png` and `last_png`, exact frames and duration, and the `loop`/`auto_next` flags, checked by a round-trip test.
  - Linear: —
- [ ] **RUN-053** · M4 · Priority scheduler with debounce and supersession
  - Files: `crates/scn-render/src/scheduler.rs`
  - Depends: RUN-030, RUN-021
  - Done when: tests with a fake pool show P0 runs before P4; 10 edits within 300 ms produce one job; a newer job cancels an older running job with the same `(slide, kind, quality)`; and unlinked slides run in parallel.
  - Linear: —
- [ ] **RUN-054** · M4 · Viewport and selection priority hints from the UI
  - Files: `crates/scn-render/src/hints.rs`, `crates/scn-ui/src/canvas/render_hints.rs`
  - Depends: RUN-053, UI-017
  - Done when: switching slides moves the newly visible slide's jobs to P0/P1 within one frame (checked by a test of the hint → queue reordering).
  - Linear: —
- [ ] **RUN-055** · M4 · Carry-over chains: key propagation and ordering
  - Files: `crates/scn-render/src/chain.rs`
  - Depends: RUN-053, SYN-034
  - Done when: editing slide 3 in a 3→4→5 chain invalidates 4 and 5 and nothing else, and 4 waits for 3's key before rendering.
  - Linear: —
- [ ] **RUN-056** · M4 · Player: seek and scrub
  - Files: `crates/scn-media/src/player.rs`, `crates/scn-media/src/decoder.rs`
  - Depends: RUN-024, RUN-050
  - Done when: `seek(frame)` lands on the exact frame (test); scrubbing a draft clip back and forth keeps up at ≥ 30 updates/s on reference hardware.
  - Linear: —
- [ ] **RUN-057** · M4 · Sequencer: gapless clip queue, reverse and loop
  - Files: `crates/scn-media/src/sequencer.rs`
  - Depends: RUN-056, RUN-052
  - Done when: tests show the next clip pre-rolled before the current one ends (no dropped frame at the boundary); a loop clip repeats until told to stop and then finishes its current iteration; and reverse plays the reversed file.
  - Linear: —
- [ ] **RUN-058** · M4 · Cache GC: LRU, size cap, "clear cache"
  - Files: `crates/scn-render/src/cache_gc.rs`
  - Depends: RUN-021
  - Done when: a test cache over its cap is trimmed oldest-first down to 90% of the cap; in-use keys (open decks) are never evicted; and `clear()` empties the cache safely while jobs run.
  - Linear: —
- [ ] **RUN-059** · M4 · Render progress and status events
  - Files: `crates/scn-render/src/progress.rs`, `crates/scn-ui/src/status/render_status.rs`
  - Depends: RUN-053, UI-020
  - Done when: the status bar shows queued/running counts and the current slide's progress; clicking a failure opens its error and log.
  - Linear: —

### M5

- [ ] **RUN-060** · M5 · Embedded fonts and theme config in workers
  - Files: `python/scenima/worker/fonts.py`, `python/scenima/worker/config.py`
  - Depends: RUN-037, DOC-032
  - Done when: a fixture deck with an embedded font renders `Text` in that font (golden test), and theme tokens (palette, default font sizes, background, TeX preamble) are applied through config.
  - Linear: —
- [ ] **RUN-061** · M5 · Image and video assets in renders
  - Files: `python/scenima/worker/media_assets.py`
  - Depends: RUN-037, SYN-038
  - Done when: image (PNG/JPG/SVG) and video-asset fixtures render correctly in both sprites and clips (golden), and a video asset's frames advance during its step.
  - Linear: —

### M6

- [ ] **RUN-070** · M6 · Batch final-quality render for present-ready decks and export
  - Files: `crates/scn-render/src/batch.rs`
  - Depends: RUN-053, RUN-052, RUN-050
  - Done when: `render_all(deck, Final)` returns per-slide success or failure with progress, reuses the cache, and can be cancelled; a 10-slide fixture deck completes in CI.
  - Linear: —
- [ ] **RUN-071** · M6 · Execution policy: trust gate, TeX hardening, asset confinement
  - Files: `crates/scn-render/src/policy.rs`, `python/scenima/worker/hardening.py`
  - Depends: RUN-030, PRE-030
  - Done when:
    - The render layer refuses (with `Untrusted`) any job for an untrusted deck that contains custom code.
    - LaTeX always runs with `-no-shell-escape` and `openin_any=p`.
    - File-path parameters resolve only inside `assets_dir`.
    - Tests cover all three.
  - Linear: —

### M9

- [ ] **RUN-090** · M9 · Side-by-side runtime upgrade
  - Files: `crates/scn-runtime/src/upgrade.rs`
  - Depends: RUN-014
  - Done when: a new `runtime.toml` in an app update installs the new runtime id in the background, switches over once it is verified, and deletes the old runtime after a successful launch; a failed upgrade keeps the old runtime.
  - Linear: —
- [ ] **RUN-091** · M9 · `scenima doctor` CLI and the runtime settings panel
  - Files: `crates/scenima/src/cli/doctor.rs`, `crates/scn-ui/src/settings/runtime_panel.rs`
  - Depends: RUN-027, RUN-034, ARC-018, UI-045
  - Done when: both show the doctor report with fix actions (reinstall runtime, install TinyTeX, clear cache, reveal logs).
  - Linear: —
- [ ] **RUN-092** · M9 · Bundle uv and the LGPL FFmpeg libraries into release packages, with license notices
  - Files: `packaging/fetch-uv.sh`, `packaging/ffmpeg/build-lgpl.sh`, `THIRD_PARTY_NOTICES.md`
  - Depends: RUN-002, DEV-023, DEV-024
  - Done when: a DMG or AppImage built on a clean machine installs the runtime with no network access other than the downloads uv makes; `otool -L`/`ldd` shows only the bundled LGPL libavcodec/avformat/avutil/swscale; and the notices list uv, FFmpeg (LGPL) and reveal.js.
  - Linear: —
- [ ] **RUN-093** · M9 · Performance benchmarks against the architecture budgets
  - Files: `crates/scn-render/benches/render.rs`, `crates/scn-media/benches/playback.rs`
  - Depends: RUN-038, RUN-057
  - Done when: the benchmarks report warm single-object sprite latency, worker cold start, cache-hit latency and the decode frame time at 1080p60; the results are recorded in `01-architecture.md` and meet its budgets.
  - Linear: —
