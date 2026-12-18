# walking-skeleton checks

Protected acceptance for the walking-skeleton milestone (`.milestone/plan.toml`). Each check runs the real tool, or a
fake from `fakes/` when an environment variable overrides the command (`WS_SCN_TOOL`, `WS_RUNTIME`, `WS_RENDER`,
`WS_PLAYER`, `WS_APP`, `WS_EXPORT`, `WS_DECK_SOURCE`). `negative_controls.sh` uses the fakes to show that every
check rejects bad output and accepts good output. The checks that look at pixels run in their own pinned
environment (`py/`, Pillow and NumPy), made by `setup.sh`.

Every tool below prints JSON on stdout and nothing else; diagnostics go to stderr. The dev tools are cargo examples:
they are for tests and agents, not for users. Users only see the app and `scenima export`.

## `.scn` v0 (W1)

A `.scn` is one zip file. Entries, in this order:

| Entry | Content |
|---|---|
| `manifest.json` | `{"format": "scn", "version": 0, "deck_id": UUID, "title": STR, "slides": [{"id", "file", "class"}...], "assets": {LOGICAL_PATH: SHA256}}` |
| `theme.toml` | the theme: `[colors]` NAME = "#RRGGBB", `[fonts]` NAME = "Family"; `BG` is the frame background |
| `editor.json` | the editor sidecar (`{}` in v0) |
| `slides/*.py` | slide code, sorted by path |
| `lib/**/*.py` | the deck's own Python modules (drawings, style, figure scripts), sorted by path |
| `assets/SHA256` | asset bytes, named by the SHA-256 of their content (lowercase hex), sorted |

- Slides play in `manifest.slides` order. `id` is unique (lowercase, `[a-z0-9_]+`), `file` is the slide's entry,
  `class` the Python class in it. One file may hold several slides.
- `create` writes this default theme, byte for byte:
  `[colors]\nBG = "#FFFFFF"\nINK = "#14213D"\nTEXT = "#2B2D42"\nMUTED = "#8D99AE"\n\n[fonts]\nBODY = "Avenir Next"\n`.
  The worker draws the frame on `BG` (white when absent) and gives every colour as a module constant of `scenima`.
- Writing is deterministic: every entry is deflated, dated 1980-01-01 00:00:00, mode 0644, no extra fields, and the
  JSON is written with sorted keys and two-space indent. The same deck always gives the same bytes, and
  open-then-save changes no byte.
- Reading rejects, with a non-zero exit and a message: a missing or invalid manifest, a version above 0 ("newer
  format"), an entry outside the table above, a path with `..`, a leading `/` or a backslash, an asset whose bytes do
  not match its name, a manifest asset or slide file with no entry, and a duplicate slide `id`.
- The **executable hash** is SHA-256 over every `slides/` and `lib/` entry, sorted by path, each fed as
  `path`, a NUL byte, the 8-byte little-endian length, then the bytes. The theme, the sidecar and assets are not
  executable content.
- Inside the worker, a deck is a folder with the same layout, plus `assets/` materialised under their logical paths
  (`assets/data/campaign/chen.csv`), and `lib/` on `sys.path` as the package `lib`.

`scn_tool` (`cargo run -p scn-core --example scn_tool --`):

```
scn_tool create OUT.scn --title T                 {"deck_id", "path"}
scn_tool build SRC_DIR OUT.scn [--title T]        {"deck_id", "path"}   SRC_DIR: theme.toml, slides/, lib/, assets/
scn_tool import-slide DECK.scn FILE.py            {"added": [{"id", "file", "class"}...]}   every top-level class X(Slide)
scn_tool set-lib DECK.scn REL_PATH SRC            {"path"}               adds or replaces lib/REL_PATH
scn_tool add-asset DECK.scn LOGICAL SRC           {"logical", "sha256"}
scn_tool info DECK.scn                            {"deck_id", "title", "version", "slides", "lib", "assets", "theme", "executable_hash"}
scn_tool extract DECK.scn DIR                     {"dir"}                the worker folder layout above
scn_tool resave DECK.scn OUT.scn                  {"path"}               open, then save
scn_tool trust DECK.scn --home HOME               {"deck_id", "executable_hash"}   record the deck as created here
```

`build` takes the slide id from the file name and the class from the file's first top-level `class X(Slide)`; a
file with several slide classes gives ids `FILE_2`, `FILE_3`, … for the later ones. `build` keeps the deck id of an
existing OUT.scn, so rebuilding an edited source is the same deck. `import-slide`, `set-lib`, `add-asset` and
`resave` keep the deck id too: only `create` and a `build` to a new path make one.

## Runtime and workers (W2)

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

## Rendering (W3)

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

`order` lists the jobs in the order they finished (`"frame ID STEP"`, `"clips ID"`); with `--visible`, that frame
finishes first.

## Presenting (W3)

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

## App automation (W3, W5)

`scenima --automation SCRIPT.json` runs a list of actions in the real app and prints one JSON event per line, then
exits. Actions: `{"new_deck": PATH, "title": T}`, `{"import_slide": PY}`, `{"open": PATH}`,
`{"select": [SLIDE_ID, STEP_INDEX]}`, `{"present": DISPLAY_ID}`, `{"key": "space"|"right"|"left"|"escape"}`,
`{"wait_for": EVENT_NAME, "timeout_ms": N}`, `{"sleep_ms": N}`, `{"quit": true}`. `scenima --list-displays` prints
`[{"id", "width", "height", "primary"}...]` (as GPUI reports them, in points) and exits. Events:

```
{"event": "deck_opened", "deck_id", "trusted", "slides": [ID...]}
{"event": "worker_started", "pid"}
{"event": "deck_ready"}                       every render of the open deck (final clips, frames, step descriptions) is available
{"event": "frame_shown", "slide", "step", "png"}                    the canvas shows this rendered frame (step: index)
{"event": "untrusted_notice", "deck_id"}                                         the canvas says the deck can't run code
{"event": "present_started", "display", "fullscreen", "width", "height"}
{"event": "step_shown", "slide", "step", "state"}                               as in the player
{"event": "present_refused", "reason"}
{"event": "present_ended"}
{"event": "error", "message"}
```

`SCENIMA_HOME` sets the app's home (runtime, cache, trust store). The trust store is `HOME/trust.json`; a deck
created in the app (`new_deck`, then any `import_slide`) is recorded with its deck id and executable hash. A deck
whose id and hash are not in the store opens view-only: no worker starts, and the canvas shows the notice. The app
installs the runtime only when it first needs a worker for a trusted deck, so an untrusted deck leaves the home
without `runtime/` or `cache/` and never calls `uv`. The cache is `HOME/cache`.

Opening a trusted deck whose renders are all cached starts no worker: its frame shows and `deck_ready` follows within
3 s of `deck_opened`, whatever the number of slides. The app presents with the same rules and `back_to_opening` facts
as the player.

The app draws its interface text (button labels, lists, notices). On macOS that needs gpui_platform's `font-kit`
feature, without which GPUI renders no text at all; the fonts check requires `cargo tree -p scenima -e features`
to show `gpui_platform_macos feature "font-kit"`.

Not checked automatically (owner checks): playback smoothness, full screen on an external display, the app opened
from Finder rendering a deck with LaTeX, and the exported HTML playing in Safari and Chrome (including Back to a
slide's opening picture); the export check inspects the file's structure and videos only.

## HTML export (W4)

`scenima export DECK.scn --html OUT.html [--home H]` writes one self-contained HTML file: every step's final clip as
a `data:video/mp4;base64,` source (in step-table order: slides, then their steps), the step table as JSON in `<script type="application/json" id="scenima-deck">`
(`{"title", "slides": [{"id", "title", "back_to_opening", "steps": [STEP...]}...]}`), and a player with the presenting rules above
(Space and → next, ← back, autoplay, held last frames, full screen with F). No other file, URL or network request.
It prints `{"path", "bytes", "videos"}`. An untrusted deck is refused with a non-zero exit.

Changing steps never flashes: every `<video>` has `preload="auto"`, and the player shows a step's video only once
it has a decoded frame at the position shown (its first frame on entry, its last when held, as reported by
`requestVideoFrameCallback`, `seeked` or `loadeddata`); until then the previous picture stays on screen, so no blank,
black or out-of-place frame appears between steps. The preload check covers the attribute; the rest is an owner
check.
