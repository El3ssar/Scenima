# sharing checks

Protected acceptance for the sharing milestone (`.milestone/plan.toml`): fast checks (S1), stored renders (S2) and
opening decks without a trust gate (S3), plus the walking-skeleton behaviours they keep protected. Each check runs the
real tool, or a fake from `fakes/` when an environment variable overrides the command (`SH_SCN_TOOL`, `SH_RUNTIME`,
`SH_RENDER`, `SH_PLAYER`, `SH_PLAYER_FFMPEG`, `SH_APP`, `SH_EXPORT`, `SH_CARGO_TREE`, `SH_DECK_SOURCE`,
`SH_MINI_SOURCE`, `SH_TREE_ROOT`). `negative_controls.sh` uses the fakes to show that every check rejects bad output
and accepts good output.

Every tool below prints JSON on stdout and nothing else; diagnostics go to stderr. The dev tools are cargo examples:
they are for tests and agents, not for users. Users only see the app and `scenima export`.

## How the checks run (S1)

Every check is `sh tests/sharing/run.sh NAME` (absolute `/bin/sh`, so Foreman can close its inputs). There is no
readiness step: each check prepares what it needs itself, idempotently and quickly, and Foreman may skip a check whose
inputs are unchanged.

- **Projection.** Foreman runs each check (except `tree`, `linear` and `negative`, which read the whole checkout or
  `.milestone/`) in a folder holding only the files listed for it in `[execution] sources`, and reuses a passing
  result in the same run when those files, the command, the environment and the closed inputs
  (`.milestone/closed-inputs.json`: the uv and FFmpeg binaries, by their paths on the owner's Mac; where they are
  missing a check simply runs) are unchanged. `tree`, `linear` and `negative` are reused only for the same commit.
  Final acceptance always runs fresh. A check never writes into its folder.
- **The checks cache** (`SCENIMA_CHECKS`, default `~/Library/Caches/scenima-checks` on macOS,
  `$XDG_CACHE_HOME/scenima-checks` on Linux) holds what outlives a check:
  - `py/`: the check environment (`py/`: Python 3.12, NumPy, Pillow, PyYAML), made by `uv sync --frozen` from uv's
    cache on every run (a no-op when it is current).
  - `bin/`, `clippy/`, `test/`: one Rust build folder each (`bin/` also has `target-ffmpeg/` for the FFmpeg
    player), with its own lock, a copy of the projection's Rust inputs
    (`ws/`: `Cargo.toml`, `Cargo.lock`, `rust-toolchain.toml`, `crates/`, `python/`, and for `test`
    `tests/walking-skeleton/fixtures/`) and `target/`. Under the lock a check brings `ws/` to the projection's exact
    bytes (only changed files are rewritten, so cargo rebuilds only what changed), builds, and copies the tools it
    runs to its own temporary folder before releasing the lock. The three kinds build in parallel.
  - `home/`: the shared Scenima home. Its runtime is installed once per runtime VERSION and its render cache stays
    warm. The cache is content-addressed (code, theme, lib, assets and runtime VERSION are in every key), so a stale
    entry is never used. Checks that look at home-local files (`known.json`) use a private home whose `runtime/` and
    `cache/` link to the shared ones.
- **Exactly one check renders the ported deck cold:** `cold`, from an empty home. `render` renders the small mini deck
  in private caches (cache behaviour needs cold renders); `app` and `notice` render a slide with a unique comment, so
  a worker really runs. Everything else reads the warm cache.
- **Parallel.** `parallel = 10` (the owner's Mac has 10 cores), every check independent, admitted longest first in
  acceptance order. Weights reserve units for the CPU-heavy checks: `negative` 3 (about 750 CPU-seconds of fake
  renders), `cold` 2 (installs and renders cold), `test` and `clippy` 2 (a `Cargo.lock` change rebuilds their
  dependencies). App windows may open at once (the automation drives the app from inside, not through the OS
  keyboard), so the GUI checks weigh 1; full-screen presenting is one at a time instead: the checks that present
  (`app`, `back`, `notice`, `stored`) hold the checks cache's `screen.lock` while they present. A weight on them would
  stall the weighted FIFO admission behind them for their whole run.
- **Rust tests** may read only files under `crates/`, `python/` and `tests/walking-skeleton/fixtures/`. No task adds
  or removes a file under `crates/` or `python/` except the ones the plan names (the projections list exact files).
- **Warm-up.** Before the first run on a machine, or after the runtime VERSION or `Cargo.lock` changes, run
  `sh tests/sharing/run.sh warm` (network; `check_warm.py`): it builds the three Rust folders, installs the runtime in
  the shared home, renders the ported deck there and fills the negative controls' fake media. Without it the first
  checks still pass, but slower than the timing below.
- **Before open-decks.** The Rust sources of every projection already leave out `crates/scn-core/src/trust.rs`,
  which open-decks deletes (a projection must list exactly the files of every tree it runs on). So a Rust check run on
  a tree before open-decks fails to compile; no task before open-decks runs one (ci-filters runs only `ci`).

`--check-timeout 600`: twice the five-minute target, so a cold build after a `Cargo.lock` change or a runtime VERSION
change (one cold render per check that needs the ported deck) is not killed, while a hung check still stops long
before a task's round would.

## `.scn` v1 (W1, S2)

A `.scn` is one zip file. Entries, in this order:

| Entry | Content |
|---|---|
| `manifest.json` | `{"format": "scn", "version": 1, "deck_id": UUID, "title": STR, "slides": [{"id", "file", "class"}...], "assets": {LOGICAL_PATH: SHA256}}` |
| `theme.toml` | the theme: `[colors]` NAME = "#RRGGBB", `[fonts]` NAME = "Family"; `BG` is the frame background |
| `editor.json` | the editor sidecar (`{}` in v1) |
| `slides/*.py` | slide code, sorted by path |
| `lib/**/*.py` | the deck's own Python modules (drawings, style, figure scripts), sorted by path |
| `assets/SHA256` | asset bytes, named by the SHA-256 of their content (lowercase hex), sorted |
| `renders/NAME` | stored renders (below), sorted by path |

- Slides play in `manifest.slides` order. `id` is unique (lowercase, `[a-z0-9_]+`), `file` is the slide's entry,
  `class` the Python class in it. One file may hold several slides.
- `create` writes this default theme, byte for byte:
  `[colors]\nBG = "#FFFFFF"\nINK = "#14213D"\nTEXT = "#2B2D42"\nMUTED = "#8D99AE"\n\n[fonts]\nBODY = "Avenir Next"\n`.
  The worker draws the frame on `BG` (white when absent) and gives every colour as a module constant of `scenima`.
- Writing is deterministic: every entry is dated 1980-01-01 00:00:00, mode 0644, no extra fields; `renders/` entries
  are stored (method 0, uncompressed), every other entry is deflated; the JSON is written with sorted keys and
  two-space indent. Writers always write version 1. The same deck always gives the same bytes, and open-then-save
  changes no byte of a v1 file.
- **Stored renders.** `NAME` is a file's path in the render cache (README "Rendering"): `KEY.json` (a slide's step
  descriptions), `KEY.png` (a frame), or `KEY.clips/FILE` with FILE `KEY.mp4` (a step's clip), `opening.png` or
  `same_start.json`; every KEY is 64 lowercase hex digits. They are not executable content and not part of the worker
  folder. Saving copies them as bytes: a renders entry is never decompressed, compressed, re-encoded or rendered again
  for a save (its data bytes are copied and its CRC reused, under the normalised header above), so saving stays fast;
  open-then-save keeps them byte for byte.
- Reading accepts versions 0 (walking-skeleton files, which have no renders) and 1, and rejects, with a non-zero exit
  and a message: a missing or invalid manifest, a version above 1 ("newer format"), an entry outside the table above
  (including a `renders/` name of another form), a path with `..`, a leading `/` or a backslash, an asset whose bytes
  do not match its name, a manifest asset or slide file with no entry, and a duplicate slide `id`.
- The **executable hash** is SHA-256 over every `slides/` and `lib/` entry, sorted by path, each fed as
  `path`, a NUL byte, the 8-byte little-endian length, then the bytes. The theme, the sidecar, assets and renders are
  not executable content.
- Inside the worker, a deck is a folder with the same layout without `renders/`, plus `assets/` materialised under
  their logical paths (`assets/data/campaign/chen.csv`), and `lib/` on `sys.path` as the package `lib`.

`scn_tool` (`cargo run -p scn-core --example scn_tool --`):

```
scn_tool create OUT.scn --title T                 {"deck_id", "path"}
scn_tool build SRC_DIR OUT.scn [--title T]        {"deck_id", "path"}   SRC_DIR: theme.toml, slides/, lib/, assets/
scn_tool import-slide DECK.scn FILE.py            {"added": [{"id", "file", "class"}...]}   every top-level class X(Slide)
scn_tool set-lib DECK.scn REL_PATH SRC            {"path"}               adds or replaces lib/REL_PATH
scn_tool add-asset DECK.scn LOGICAL SRC           {"logical", "sha256"}
scn_tool info DECK.scn                            {"deck_id", "title", "version", "slides", "lib", "assets", "theme", "executable_hash", "renders"}
scn_tool extract DECK.scn DIR                     {"dir"}                the worker folder layout above
scn_tool resave DECK.scn OUT.scn                  {"path"}               open, then save
```

`build` takes the slide id from the file name and the class from the file's first top-level `class X(Slide)`; a
file with several slide classes gives ids `FILE_2`, `FILE_3`, … for the later ones. `build` keeps the deck id of an
existing OUT.scn, so rebuilding an edited source is the same deck; it writes no renders. `import-slide`, `set-lib`,
`add-asset` and `resave` keep the deck id and the stored renders as they are: only `create` and a `build` to a new path
make a deck id. In `info`, `version` is the version read, `lib` lists entry paths (`lib/helpers/shapes.py`), `theme` is
the text of `theme.toml` and `renders` lists the stored NAMEs. There is no `trust` subcommand.

## Runtime and workers (W2, kept)

The runtime is the pinned environment in `python/runtime` (`pyproject.toml`, `uv.lock`, `.python-version`:
Python 3.12, Manim CE 0.22.1, matplotlib, pandas, NumPy). The `scenima` package (`python/scenima/scenima/`) is not
installed into it: the app embeds the three runtime files and the package's sources, writes them to
`HOME/runtime/VERSION/`, runs `uv sync --frozen` there (environment in `HOME/runtime/VERSION/venv`), and starts
workers with `PYTHONPATH=HOME/runtime/VERSION/src`. HOME is `SCENIMA_HOME` or the OS app-data folder; VERSION is
the first 16 hex digits of the SHA-256 of everything it embeds. `uv` is `SCENIMA_UV` or the first `uv` on the login
`PATH` below.

Workers get the user's login `PATH`, so an app opened from Finder or the Dock (whose `PATH` is only
`/usr/bin:/bin:/usr/sbin:/sbin`) still finds `uv`, `latex`, `dvisvgm` and the rest. The runtime runs
`"$SHELL" -l -c 'printf %s "$PATH"'` at most once per process, with a 5 s timeout; the login `PATH` is that output
followed by the inherited `PATH`'s entries not already in it. `uv` is looked up on it, and `uv sync` and the workers
run with it. When `SHELL` is unset, or the shell fails, times out or prints nothing, the inherited `PATH` is used. This
holds for the app and for `scenima export`, including a first run that installs the runtime.

Workers run `python -m scenima.worker` from that environment and speak JSON-RPC 2.0, one message per line on
stdin and stdout. Every worker answers:

| Method | Params | Result |
|---|---|---|
| `ping` | – | `{"python", "manim", "scenima", "pid"}` |
| `debug.sleep` | `{"seconds"}` | `{}` after sleeping (for deadline tests) |
| `debug.exit` | `{"code"}` | the worker exits at once without answering (for crash tests) |
| `debug.garbage` | – | prints one non-JSON-RPC line on stdout (for protocol tests) |
| `shutdown` | – | `{}`, then the worker exits |
| `deck.load` | `{"dir"}` | `{"slides": [{"id", "class", "title", "steps": [STEP...], "notes": {STEP_NAME: TEXT}}...]}` |
| `render_frame` | `{"dir", "slide", "step", "out"}` | `{"png", "width": 1920, "height": 1080, "objects": [{"name", "visible", "x", "y", "w", "h"}...]}` |
| `render_clips` | `{"dir", "slide", "quality": "draft"\|"final", "out_dir"}` | `{"clips": [{"step", "file", "frames", "seconds"}...], "opening": PNG}` |

`opening` is a PNG in `out_dir` of the first step's clip's first frame (the slide's opening picture), always
1920 × 1080 whatever the quality (like `render_frame`), written from the rendered frame handed to the encoder (not decoded from the clip), so it compares with
`render_frame` PNGs without codec noise. `STEP` is `{"name", "seconds", "autoplay", "loop", "transition", "transition_seconds", "animated"}`; the first step
is named `start`, and `transition` is `null` for a cut. Steps are addressed by index (0 is `start`) in
`render_frame`, `render --visible`, the automation's `select` and `frame_shown`; events that report a presenting
state (the player's events, `step_shown`) give the step's name. Object bounds are in px on the 1920 × 1080 frame, `x, y` the top-left
corner. Errors are JSON-RPC errors with a message, and the worker keeps serving.

`runtime` (`cargo run -p scn-runtime --example runtime --`):

```
runtime install --home H                                  {"installed": BOOL, "version", "venv", "python", "manim", "scenima", "ms"}
runtime ping --home H --workers N --requests M            {"answers", "pids": [...], "ms"}
runtime deadline --home H --seconds S --deadline D        {"timed_out", "replaced", "answers_after", "ms"}
runtime crash --home H                                    {"crashed", "replaced", "answers_after"}
runtime call --home H METHOD PARAMS_JSON                  the result object
```

```
runtime protocol --home H                                 {"broken", "replaced", "answers_after"}   a worker prints a non-JSON line (debug.garbage)
runtime drop --home H --workers N                         {"pids": [...]}   starts N workers, drops the pool, prints their pids
```

`debug.garbage` (no params) makes a worker print one line that is not JSON-RPC on stdout. `installed` is false when
the same VERSION was already installed (nothing is downloaded or rebuilt). In
`deadline`, `ms` runs from sending the request to receiving its timeout error. In `info`, `lib` lists entry paths
(`lib/helpers/shapes.py`) and `theme` is the text of `theme.toml`.

## Rendering (W3, kept)

Frames are 1920 × 1080 px PNG on the theme background. Clips are one per step: H.264, `yuv420p`, `+faststart`,
30 fps, 1920 × 1080 (final) or 960 × 540 (draft). A step's clip starts at the previous step's last frame (the
first step's at the slide's empty frame) and ends at the step's last frame, which equals `render_frame` at that
step. A step with `transition: "dissolve"` begins with a cross-fade of `transition_seconds`. A step with nothing
animated has a clip of its transition, or of one frame. "Back" needs no clip: it shows the last frame of the
previous step.

Renders are cached by the SHA-256 of the slide's id and code, every `lib/` file, every asset, the theme, the
runtime VERSION, the kind (frame or clips), the step and the quality. A slide's step descriptions (`deck.load`'s
`title` and `steps` for that slide) are cached under the same key with kind `steps`, so a deck whose renders are all
cached needs no worker: the renderer starts one only for a job that is not cached.

Two pictures are **the same** when no 80 × 80 px tile of the 1920 × 1080 frame (tiles from the top-left corner) has a
mean absolute RGB difference above 2 (on 0–255). A whole-frame mean would not do: the ported zero_input slide's
opening and held pictures differ by about 1.5 over the frame, and by about 50 in their worst tile. When it renders every slide (no `--slide`), the renderer reports for each slide `back_to_opening`: true when
the slide's opening picture (`render_clips`' `opening`) differs from its first step's frame and, unless it is the
first slide, from the previous slide's last step frame (manifest order). Only the slide's own parts are cached with
its clips (the opening PNG, and whether it is the same as the start's frame); the comparison with the previous slide
is made each time the report is built, from the cached opening and the previous slide's cached last frame, so editing
or reordering slides never leaves a stale fact.

`render` (`cargo run -p scn-runtime --example render --`):

```
render --home H --cache C DECK.scn [--slide ID] [--quality draft|final] [--visible ID:STEP]
  {"slides": [{"id", "back_to_opening", "steps": [{"name", "frame", "clip", "frame_cached", "clip_cached"}...]}...],
   "order": [JOB...], "ms"}
```

`back_to_opening` is present (true or false) on every slide when no `--slide` is given.

```
render --cache C --store OUT.scn DECK.scn         {"path", "renders": [NAME...], "ms"}
render --cache C --restore DECK.scn               {"copied": [NAME...], "ms"}
```

`--store` saves DECK.scn to OUT.scn exactly as the app saves (README "Stored renders"), with the final-quality
renders C holds for DECK's current slides; it renders nothing and needs no home. `--restore` copies into C the
renders stored in DECK.scn that belong to its current slides and that C lacks, and lists what it copied.

`order` lists the jobs in the order they finished (`"frame ID STEP"`, `"clips ID"`); with `--visible`, that frame
finishes first.

## Stored renders (S2)

Every save, in the app (New deck, Import slide, File > Save) and by `render --store`, writes the deck with its stored
renders: for each current slide (manifest order), the files its final-quality render-cache keys name that the cache
holds complete: the step descriptions (`KEY.json`), each step's frame (`KEY.png`), and the clips folder
(`KEY.clips/`, all its files, only when every step's clip, `opening.png` and `same_start.json` are there). A save never
renders or waits for rendering: it stores what is there. A render the cache does not hold but the deck already stores
under a current key is kept. Renders of slides that changed are not stored again, because their keys changed.

Opening a deck (the app's open, `scenima export`, `render --restore`) first copies into HOME/cache every
stored render of a current slide that the cache lacks (a clips folder as a whole, atomically, like a render). Keys
cover the slide's code, every lib file, every asset, the theme and the runtime VERSION, so a stored render made from
other code, or by another runtime, is simply never copied or used, and that slide renders as usual.

So a deck saved on one Mac and opened on another, with an empty home, shows its first frame and says `deck_ready`
within 3 s of `deck_opened`, presents and exports HTML without a worker, without installing the runtime and without
calling `uv`.

## Presenting (W3, kept)

Slides play in manifest order. The state is (slide, step, phase), phase `first`, `playing` or `held`.

- **Enter** a step: `playing` if it has `autoplay` or nothing animated, otherwise `first` (its clip's first frame).
- **Clip ends:** `playing` becomes `held` (its clip's last frame).
- **Next:** `first` → `playing`; `playing` → `held` (jump to the end); `held` → enter the next step, or the next
  slide's `start`; on the last step of the last slide nothing changes.
- **Back:** from a later step, the previous step, `held`. From a `start` that is `playing` or `held`, on a slide
  with `back_to_opening`: the same `start`, `first` (its opening picture). Otherwise from a `start`: the previous
  slide's last step, `held`; on the first slide nothing changes. So Back shows a slide's opening picture only when it
  looks different from what was on screen before and after it, and never takes a press that changes nothing.
- Presenting begins by entering the first slide's `start`. Keys: Space and → next, ← back, Esc leaves.

`model.py` here is this rule set in Python; the checks compare against it. A slide without `back_to_opening`
counts as false there.

`player` (`cargo run -p scn-media --example player --`):

```
player --home H --cache C DECK.scn --keys "wait,next,back,..." --dump DIR [--backend avf|ffmpeg]
  {"events": [{"key", "slide", "step", "state": "first"|"playing"|"held", "frame"}...]}
```

No window and no real time. The first event has key `open` (entering the first `start`); then one event per key,
`next`, `back` or `wait` (the clip in play ends), giving the state right after it. It decodes the real final clips;
`frame` is a PNG in DIR of the frame on screen (for `playing`, any frame of the clip).

## App automation (W3, S2, S3)

`scenima --automation SCRIPT.json` runs a list of actions in the real app and prints one JSON event per line, then
exits. Actions: `{"new_deck": PATH, "title": T}`, `{"import_slide": PY}`, `{"open": PATH}`, `{"save": true}`,
`{"select": [SLIDE_ID, STEP_INDEX]}`, `{"present": DISPLAY_ID}`, `{"key": "space"|"right"|"left"|"escape"}`,
`{"dismiss_notice": true}`, `{"wait_for": EVENT_NAME, "timeout_ms": N}`, `{"sleep_ms": N}`, `{"quit": true}`.
`scenima --list-displays` prints `[{"id", "width", "height", "primary"}...]` (as GPUI reports them, in points) and
exits. Events:

```
{"event": "deck_opened", "deck_id", "slides": [ID...]}
{"event": "code_notice", "deck_id", "text"}          the first open of a deck this home has not seen (README "Opening decks")
{"event": "notice_dismissed"}                         the notice's Dismiss button (or dismiss_notice) closed it
{"event": "deck_saved", "path", "renders": N}         after every save; N is the number of renders/ entries written
{"event": "worker_started", "pid"}
{"event": "deck_ready"}                               every render of the open deck (final clips, frames, step descriptions) is available
{"event": "frame_shown", "slide", "step", "png"}      the canvas shows this rendered frame (step: index)
{"event": "present_started", "display", "fullscreen", "width", "height"}
{"event": "step_shown", "slide", "step", "state"}     as in the player
{"event": "present_refused", "reason"}                only for a deck with no slides
{"event": "present_ended"}
{"event": "error", "message"}
```

`dismiss_notice` with no notice showing is an error. File > Save (Cmd+S) saves the open deck to its path with its
stored renders (README "Stored renders"); New deck and Import slide save the same way. `SCENIMA_HOME` sets the app's
home (runtime, cache, `known.json`). The cache is `HOME/cache`. The app installs the runtime only when it first needs a
worker.

Opening a deck whose renders are all cached, or stored in it, starts no worker: its frame shows and `deck_ready`
follows within 3 s of `deck_opened`, whatever the number of slides. The app presents with the same rules and
`back_to_opening` facts as the player.

The app draws its interface text (button labels, lists, notices). On macOS that needs gpui_platform's `font-kit`
feature, without which GPUI renders no text at all; the fonts check requires `cargo tree -p scenima -e features`
to show `gpui_platform_macos feature "font-kit"`.

## Opening decks (S3)

A deck's code runs like your own: there is no trust gate and no sandbox (Manimble's model). Any deck opens, starts
workers, renders, presents, imports slides and exports. There is no trust store, no `trust.json`, no view-only mode,
no `Untrusted` export error and no `scn_tool trust`.

`HOME/known.json` is a JSON array of the deck ids this home created or opened, sorted, without duplicates, written
atomically (written by the app only). New deck adds its id. Opening a deck whose id is not listed shows a one-time
notice, adds the id, and emits `code_notice` with the text, exactly:

> This deck runs Python code on this Mac. Open decks only from people you trust.

The notice is a non-blocking banner over the editor with a Dismiss button; the deck renders, presents and imports while
it shows. It never shows again for that deck id in that home, even after the deck's code changed elsewhere.
`scenima export` shows no notice and leaves `known.json` alone.

## HTML export (W4)

`scenima export DECK.scn --html OUT.html [--home H]` writes one self-contained HTML file: every step's final clip as
a `data:video/mp4;base64,` source (in step-table order: slides, then their steps), the step table as JSON in `<script type="application/json" id="scenima-deck">`
(`{"title", "slides": [{"id", "title", "back_to_opening", "steps": [STEP...]}...]}`), and a player with the presenting rules above
(Space and → next, ← back, autoplay, held last frames, full screen with F). No other file, URL or network request.
It prints `{"path", "bytes", "videos"}`. It exports any deck. It uses the deck's stored renders (README "Stored
renders") and renders only what is missing.

Changing steps never flashes: every `<video>` has `preload="auto"`, and the player shows a step's video only once
it has a decoded frame at the position shown (its first frame on entry, its last when held, as reported by
`requestVideoFrameCallback`, `seeked` or `loadeddata`); until then the previous picture stays on screen. The export
check covers the attribute; the rest is an owner check.

## CI (S1)

`.github/workflows/ci.yml` keeps one job on `macos-latest` and `ubuntu-latest` that runs exactly
`cargo fmt --all --check`, `cargo clippy --workspace --all-targets -- -D warnings` and `cargo test --workspace` with a
cargo cache (the toolchain from `rust-toolchain.toml`, the Linux packages and the macOS Metal step as today). It runs on
pull requests and on pushes to `main`, except when every changed file is documentation or check specification:
`docs/**`, any `*.md`, `.milestone/**`, or check specs under `tests/` (`tests/sharing/**`, `tests/foundation/**`,
`tests/risk-spikes/**`, and walking-skeleton's scripts, fakes and negative controls). A change to anything else runs
it, including `tests/walking-skeleton/fixtures/**` (the Rust tests read them). Use `paths-ignore` or `paths` on both
triggers. A top-level `concurrency` group names the workflow and the branch or pull request
(`github.head_ref || github.ref`) and cancels a superseded run (`cancel-in-progress`). On cache hits a run stays
within 5 minutes (owner check).

## Timing (S1)

Measured on the owner's Mac (10 cores) on 2026-12-18 against main's code (with the trust gate switched off, as after
open-decks), each check in a Foreman-style projection (`[execution] sources`) or full copy with a private TMPDIR,
admitted in acceptance order with `parallel = 10` and the plan's weights, the checks cache warm (`run.sh warm` took
about 5 minutes from nothing: three Rust build folders, the runtime, the ported deck's renders; the negative
controls' fake media take 2 more minutes the first time). Seconds of wall time:

| Check | Final acceptance (all 20 at once) | A task's set after a change to scn-core |
|---|---|---|
| back | 94 | 70 |
| app | 72 | 47 |
| cold | 65 | 45 |
| render | 65 | 32 |
| language | 61 | – |
| negative | 58 | – |
| player | 53 | – |
| export | 14 | 18 |
| test | 5 to 9 * | 9 * |
| runtime | 5 | – |
| cached | 3 | 3 |
| clippy, fmt, fonts, format, ci, tree, linear | under 2 each | under 2 each |
| **wall time of the whole set** | **94** | **70** |

The task's set was `fmt clippy test app back render cold export cached fonts` after a comment was added to
`crates/scn-core/src/lib.rs`, which rebuilt every crate in all three build folders (clippy 1.5 s, the test build
3.6 s, the tools a few seconds). \* main's own `canvas` unit test fails once the trust gate is off; with
`--no-fail-fast` every test binary still built and ran within 9 s.

`notice`, `stored` and `format` test behaviour main does not have yet, so they were not timed to completion. From their
parts (an app start is 2-3 s, a cold render of the one-slide hello deck about 10 s, a warm export about 15 s), `notice`
(six app runs, two cold hello renders, one export) and `stored` (two app runs, a short present, three render-tool
calls, one export) should each take about 40 s and `format` about 15 s, in parallel with the rest. Estimates for the
sets: final acceptance about 2 minutes; ci-filters (`ci`) 1 s; open-decks about 75 s; scn-renders about 20 s;
stored-renders about 100 s. All are within the 5-minute target, with room for a cold Rust rebuild after a `Cargo.lock`
change (about 3 minutes for the three build folders at once).

The machine's own load matters. A first measurement ran while other projects kept the load average above 100 (Xcode
and Lean builds) and before the fake media were cached: the same final acceptance took 524 s, with `back` at 323 s and
`negative` at 524 s. With a load average around 15 and cold fake media it took 173 s. The target assumes the checks are
the main load on the machine.

## Owner checks (not automated)

- Before approval: create the four Linear issues (team SCE, milestone "sharing"), replace the `SCE-TBD-<task>`
  placeholders in `linear_issues.toml` with their ids, commit, and run the design review again. Until then the
  `linear` check fails by design.
- The notice banner reads well in the app window, and Dismiss closes it (S3).
- A deck saved here and copied to another Mac with an empty home presents at once (S2).
- A docs-only pull request starts no CI run, and a CI run with a warm cargo cache finishes within 5 minutes (S1).
- The run's report (`milestone status`) shows every task's check set and the final acceptance within 5 minutes, and
  checks reused when their inputs did not change (S1).
- Kept from walking-skeleton: playback smoothness, full screen on an external display, the app opened from Finder
  rendering a deck with LaTeX, and the exported HTML playing in Safari and Chrome with no flash between steps and Back
  to a slide's opening picture.
