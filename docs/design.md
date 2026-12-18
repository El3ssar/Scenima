# Scenima design

Scenima is a desktop app for making high-quality presentations with Manim. You can build a slide on a visual canvas, edit it as Manim Python code, or have an AI agent build it. All three edit the same slide. You present from Scenima and export to HTML or PPTX.

This document describes the **current** design only. When a decision changes, rewrite it here and explain why in the PR. The work plan lives in Foreman (`.milestone/`), and the tasks for the current milestone live in Linear.

## Product

- **Who it's for.** Technical presenters who want 3Blue1Brown-quality slides: researchers, teachers, engineers and students. Non-coders can do everything from the GUI. Coders and AI agents can do everything from the code. Neither group is second-class.
- **What it should become.** Our standard tool for presentations.
- **Platforms.** macOS and Linux for v1. Windows comes later.
- **Licence.** Open source under a dual Apache-2.0/MIT licence. The repo is public.

### In v1

- **Authoring:** text, LaTeX, shapes and any Manim object; images, video, plots, code blocks, lists and tables.
- **Editing:** a canvas, an inspector, an in-app code editor, plus edits from external editors and agents.
- **Animation:** click steps, a per-step timeline, loop steps, "back" to the previous step's last frame, and carry-over between slides.
- **Look:** deck themes built from tokens, a template gallery, and an outstanding app UI in dark and light.
- **Presenting:** a speaker view, clicker support and rehearsal timing. A `.scn` carries its renders, so it plays without Python.
- **Safety:** a deck's code runs like your own code, as in Manimble. The first time you open a deck made elsewhere, Scenima says once that it runs Python on your Mac and that you should open decks only from people you trust.
- **AI:** one tool surface, offered through a built-in chat, your own Claude Code or Codex, or an opt-in local endpoint.
- **Export:** HTML and PPTX, both video-based.
- **Release:** signed macOS builds, Linux packages, auto-update and opt-in crash reports.

### Later

Keynote export, a public extension registry, ACP agents, Sign in with ChatGPT, Windows, an AI visual self-check, import from PPTX or Beamer, and localisation.

### Never

- Editing inside PPTX. PPTX is an export only, and editing happens in Scenima.
- PDF export.
- Usage analytics.
- Routing anyone's Claude.ai credentials through Scenima.

## Core decisions

### D1 · The slide is code in the Scenima slide language; the GUI edits that code

Each slide is a Python class in the Scenima slide language, a layer over Manim CE modelled on the owner's thesis defense deck (`tests/fixtures/defense`). A slide has four parts:

- `objects()`: what is on the slide, for example `formula(...)`, `text(...)` and `plot(...)`. Formulas have named parts, so a morph can carry pieces across.
- `layout()`: size, colour and place, for example `look(x, at=(120, 230), color=RED)` in px on 1920 × 1080, plus relations such as `right_of(a, b, 60)`.
- `script()`: what happens, in named clicks, for example `self.click("largest")` followed by `self.play(show(a), morph(b, c))`.
- `speaker_notes()`: what you say, by click name.

Raw Manim is allowed anywhere, through `custom(...)` or plain code.

- **Reading.** The GUI parses the code (Rust, `tree-sitter-python`) into objects, steps and properties.
- **Writing.** Every GUI or AI edit becomes a precise text patch. Comments, formatting and order are kept.
- **Three tiers.**
  - Vocabulary with literal values is fully editable.
  - Vocabulary with computed values is editable as a relation or shown read-only. Dragging an object placed `right_of(a, b, 60)` changes the 60.
  - Anything else is a locked *code block* object. It still renders, and it can still be moved and scaled through a wrapper.
- **Nothing is lost.** Nothing is ever lost or rewritten behind the user's back.

**GUI-code parity.** The goal is that anything the vocabulary can express, the GUI can do, and the GUI writes the code a person would write. Arbitrary Python can't have a GUI, so we keep growing the vocabulary (D15) until hand-written code rarely needs to leave it. The AI covers the rest from a description.

*Why:* there is only one truth, so nothing can drift, and the worst case is "less editable", never "wrong". A structured slide language is far easier to read and patch than free-form Manim. The owner already uses this structure.

*Status:* recommended, and the reader spike backs it (`docs/spikes/s1-reader.md`). Of the defense deck's 1,609 slide statements, 61% are literal vocabulary, 14% computed and 24% locked, so 76% are editable. The Manim CE gallery reaches 57%, so the structured slide language matters. Half of the locked statements are assignments, mostly tuple assignments, and most of the rest are the deck's own drawing helpers. So the locked tier shrinks fastest by supporting assignments first and moving repeated helpers into extensions (D15). The owner confirms D1 when the editing milestone starts.

### D2 · Everything that affects the slide lives in the code

Speaker notes, click settings (autoplay, loop, transitions, length) and timing are written in code, for example `self.click("largest", seconds=1.8, autoplay=False)` and `self.notes(largest="…")`. Only editor-only state goes in a sidecar file inside the `.scn`: guides, locks and view state.

*Why:* the code fully describes the deck, so agents and people edit it the same way.

### D3 · The canvas shows the real rendered frame

The Python worker renders the actual frame at the selected step and returns each object's bounding box (and, if needed, a hit mask). The app shows that frame and draws native selection handles, guides and snapping on top. While you drag, a cached snapshot of the object moves at full frame rate. When you release, the slide re-renders.

*Why:* what you see is exactly what Manim produces, with correct overlaps, blending and z-order.

### D4 · Edits apply at the selected step

- At step 0, an edit changes the object's starting state.
- At a later step, an edit becomes an animation in that step, for example `self.play(c.animate.move_to(RIGHT * 2))`.
- `.animate`, `Transform` and `ReplacementTransform` are supported from the start.
- Carry-over starts the next slide from the previous slide's final objects.

*Why:* this is the "Magic Move" mental model, and it gives the canvas a clear meaning at every step.

### D5 · Click steps

A step is a click: everything from one `self.click(...)` (or the slide's `self.start(...)`) to the next. Inside a step, `play()` calls run in order. Times inside a `play()` can be fractions of a given total, as in the defense deck. The timeline edits each animation's duration, delay, easing and lag, and can group animations so they run together. A loop step repeats until the next click. Going back shows the last frame of the previous step at once, with no reverse animation. That is the intended final behaviour, so there are no reversed clips.

### D6 · `.scn` is a single zip file

A `.scn` holds:

- a manifest with a format version and forward migrations
- each slide's code
- the theme
- the editor sidecar
- assets, stored by content hash
- the final-quality renders, stored on every save

Every save stores the renders the deck already has, under their content-addressed cache names (D8), uncompressed and copied as bytes, so saving stays fast and never waits for rendering. Opening a deck copies them into the local render cache. A render made from other code, another theme or asset, or another runtime has another key, so it is never used and that slide renders again. A deck you send therefore opens and presents at once on another Mac, without Python. Writing is deterministic, so the same deck always produces the same bytes. Readers still open older format versions.

### D7 · Python runs in an app-managed runtime, out of process

The app bundles `uv`. On first run it installs a pinned CPython and pinned Manim CE plus the `scenima` package, all versioned in step with the app.

- TeX is optional: the app uses the system TeX, or offers to download TinyTeX.
- Advanced users can point Scenima at their own environment.
- Workers form a pool and speak JSON-RPC over stdio. Cancellation is cooperative first, then a hard kill. Every request has a deadline, after which the worker is killed and replaced. A slide that never returns must not freeze the app.
- Measured in the worker spike (`docs/spikes/s3-worker.md`): a cold worker takes about 2.6 s to its first frame, and a warm one renders the frame at a step in about 60 ms, without rendering video.

*Why:* a Manim crash never takes down the app, and there is no PyO3 packaging.

### D8 · Rendering and cache

Clips are cut per step with Manim sections. Renders are cached by a content hash of the slide code, the assets, the theme and the runtime. A priority scheduler serves the visible step first.

The clip format is fixed: H.264 `yuv420p` with `+faststart`, in draft and final qualities.

### D9 · Playback in GPUI

Clips are decoded into GPUI frames, with gapless step changes and scrubbing.

- **macOS:** AVFoundation. It needs no bundled codecs.
- **Linux:** FFmpeg as replaceable, dynamically linked LGPL libraries, built without GPL or non-free parts. Pacing on Linux hardware is checked before release.

The decode spike (`docs/spikes/s4-decode.md`) measured both at 1080p60 on macOS. Each decoded far faster than real time, showed no late frames, and dropped at most a few frames in 5 s. The deck itself renders at 30 fps. Homebrew's FFmpeg is a GPL build, so it is only for local testing.

### D10 · App stack

- **UI.** Rust with GPUI and gpui-component, pinned exactly and imported in a single UI crate. The UI is dark-first and built on our own design tokens.
- **Code editor.** gpui-component's editor. The editor spike (`docs/spikes/s2-editor.md`) showed that it takes programmatic patches as one undo step and keeps the cursor. Its own undo history doesn't restore the author's cursor after an agent edit, so Scenima keeps its own edit history over it (D12).
- **Crates.** The workspace starts minimal, and crates are added when a milestone needs them.
- **Engineering conventions.** `thiserror` in libraries, `anyhow` in the app, `tracing` for logs, and secrets never logged.

### D11 · Deck code runs like your own

- A deck's Python runs like code you wrote. There is no trust gate, no view-only mode and no sandbox. This is Manimble's model.
- The first time a machine opens a deck it didn't create, Scenima shows a one-time, non-blocking notice: the deck runs Python code on this Mac, so open decks only from people you trust. It has a Dismiss button, and the deck renders at once anyway.
- Scenima records the IDs of decks created or opened on this machine in a small local store, so the notice shows once per deck. Nothing about this goes into the file.
- AI tools run a deck's code the same way.

*Why:* a deck is code, so it is shared like code. A trust gate only made shared decks look broken: they opened blank until you trusted them, and trust had to be renewed after every edit. Real protection would need a sandbox around Python and Manim, which is far out of scope. One honest notice, plus renders stored in the file (D6), makes a shared deck open and present at once.

### D12 · AI: one tool surface, three ways in

Scenima defines its deck tools once: read, add, edit, steps, theme and render. Each agent turn runs as one transaction, so it is one undo step with a change summary. Undo and redo go through Scenima's own edit history, which restores the author's selection. The editor's built-in history doesn't do that. The tools are offered three ways:

1. **Built-in chat**, with API keys for any provider (through `genai`) or a local OpenAI-compatible endpoint. Keys are stored in the OS keychain.
2. **Your own Claude Code or Codex**, launched by Scenima with its MCP server attached. This is how subscriptions are used.
3. **An opt-in localhost MCP endpoint**, protected by a per-session token, for any other agent.

External agents keep their own shell and file tools, and the docs say so plainly. Chat history stays on the user's machine and never goes into the `.scn`.

### D13 · Export is video-based

- **HTML:** self-contained and offline. Each step plays as a video, with the same step, loop and back behaviour as presenting.
- **PPTX:** one slide per step, with an autoplaying video, a poster frame and notes. It must open and play in PowerPoint and Keynote. We write the OOXML ourselves.
- **CLI:** both exporters are available from the command line.

### D14 · Process

- **Plan.** Foreman runs the plan: capability map, then roadmap, then a Q&A and plan per milestone, then the run.
- **Linear.** Linear holds only the current milestone's tasks. They are created after that milestone's Q&A. When the milestone completes, Linear is emptied and the next milestone's tasks are added.
- **GitHub.** Trunk-based development with Conventional Commits. PRs link their Linear issue. Ordinary PRs are squash-merged. Foreman milestone PRs are merged with a merge commit, because Foreman counts a milestone as landed only when its audited commit is in `main`'s history.
- **CI.** fmt, clippy (`-D warnings`) and tests on macOS and Linux. Runs whose changes are only docs or check specs are skipped, and a newer push cancels the running one.
- **Checks.** Every check run (a task's checks, a milestone's acceptance, CI) finishes within 5 minutes. Checks run in parallel over shared, content-addressed caches, and a check whose inputs are unchanged is not run again.

### D15 · Extensions

An extension adds object types and animation verbs to the slide language. Each one declares typed parameters, which drive the inspector and the timeline. It may add canvas handles, such as dragging graph nodes or axis ranges, and it brings its own render code. Code that uses an extension is fully editable in the GUI instead of locked.

- **Built-in extensions:** matplotlib plots and scripted movies, graphs and networks, and 3D scenes. We use the mechanism ourselves first.
- **Third-party extensions:** they run code like any deck code (D11).
- **Later:** a public extension registry.

*Why:* this is how the locked tier shrinks, and it gives others a standard for new ways to draw and animate.

### D16 · Benchmark

The owner's thesis defense deck (about 49 slides and 144 clicks, originally built as Manim clips inside Keynote) is the benchmark. The release milestone rebuilds all of it in Scenima, and the owner presents it.

## Open questions

- **D1:** confirm that code is canonical, after the reader spike measures the tiers.
- **Brand:** name assets, icon and app ID. Needed by the release milestone.
- **Repo:** whether to move the repo into a GitHub organisation. Needed by the release milestone.
