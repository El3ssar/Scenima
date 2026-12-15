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
- **Animation:** click steps, a per-step timeline, loop steps, reverse playback on "back", and carry-over between slides.
- **Look:** deck themes built from tokens, a template gallery, and an outstanding app UI in dark and light.
- **Presenting:** a speaker view, clicker support and rehearsal timing. A present-ready `.scn` plays without Python.
- **Safety:** decks from other people can't run code until you trust them.
- **AI:** one tool surface, offered through a built-in chat, your own Claude Code or Codex, or an opt-in local endpoint.
- **Export:** HTML and PPTX, both video-based.
- **Release:** signed macOS builds, Linux packages, auto-update and opt-in crash reports.

### Later

Keynote export, ACP agents, Sign in with ChatGPT, Windows, an AI visual self-check, import from PPTX or Beamer, and localisation.

### Never

- Editing inside PPTX. PPTX is an export only, and editing happens in Scenima.
- PDF export.
- Usage analytics.
- Routing anyone's Claude.ai credentials through Scenima.

## Core decisions

### D1 · The slide is Manim code; the GUI edits that code

Each slide is stored as Manim CE Python that uses a small `scenima` helper library: `Slide`, `next_step()`, theme tokens and layout helpers.

- **Reading.** The GUI parses the code (Rust, `tree-sitter-python`) into objects, steps and properties.
- **Writing.** Every GUI or AI edit becomes a precise text patch. Comments, formatting and order are kept.
- **Code the GUI can't read** appears as a locked *code block* object. It still renders, and it can still be moved and scaled through a wrapper. Nothing is ever lost or rewritten behind the user's back.

*Why:* there is only one truth, so nothing can drift, and the worst case is "less editable", never "wrong". Agents already write Manim well.

*Status:* recommended. The owner confirms it when the editing milestone starts. The risk-spikes milestone measures how much real code the reader understands, using about 20 real scenes.

### D2 · Everything that affects the slide lives in the code

Speaker notes, step settings and loops are written in code, for example `self.next_step(notes="…", loop=True)`. Only editor-only state goes in a sidecar file inside the `.scn`: guides, locks and view state.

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

A step is everything between two `next_step()` markers. Inside a step, `play()` calls run in order. The timeline edits each animation's duration, delay, easing and lag, and can group animations so they run together. A loop step repeats until the next click. Going back plays the step reversed, from a pre-rendered reversed clip.

### D6 · `.scn` is a single zip file

A `.scn` holds:

- a manifest with a format version and forward migrations
- each slide's code
- the theme
- the editor sidecar
- assets, stored by content hash
- optionally, the final-quality renders

A deck that includes its renders is *present-ready*: it plays in Scenima without Python. Writing is deterministic, so the same deck always produces the same bytes.

### D7 · Python runs in an app-managed runtime, out of process

The app bundles `uv`. On first run it installs a pinned CPython and pinned Manim CE plus the `scenima` package, all versioned in step with the app.

- TeX is optional: the app uses the system TeX, or offers to download TinyTeX.
- Advanced users can point Scenima at their own environment.
- Workers form a pool and speak JSON-RPC over stdio. Cancellation is cooperative first, then a hard kill.

*Why:* a Manim crash never takes down the app, and there is no PyO3 packaging.

### D8 · Rendering and cache

Clips are cut per step with Manim sections, and each step also gets a reversed clip. Renders are cached by a content hash of the slide code, the assets, the theme and the runtime. A priority scheduler serves the visible step first.

The clip format is fixed: H.264 `yuv420p` with `+faststart`, in draft and final qualities.

### D9 · Playback in GPUI

Clips are decoded into GPUI frames, with gapless step changes and scrubbing. The decoder is chosen by the risk-spikes milestone: the platform decoder (AVFoundation or GStreamer) or a minimal LGPL FFmpeg build.

### D10 · App stack

- **UI.** Rust with GPUI and gpui-component, pinned exactly and imported in a single UI crate. The UI is dark-first and built on our own design tokens.
- **Code editor.** gpui-component's editor. If it can't take programmatic patches cleanly, heavy code editing falls back to external editors with a file watcher.
- **Crates.** The workspace starts minimal, and crates are added when a milestone needs them.
- **Engineering conventions.** `thiserror` in libraries, `anyhow` in the app, `tracing` for logs, and secrets never logged.

### D11 · Trust

- A deck runs Python only if it is trusted.
- Trust lives only in the user's local trust store, never in the file.
- Trust is keyed by deck ID plus a hash of **all** executable content. Any change to the code asks for trust again.
- An untrusted deck can still be viewed and presented from its embedded renders.
- AI tools refuse to run code in an untrusted deck.

### D12 · AI: one tool surface, three ways in

Scenima defines its deck tools once: read, add, edit, steps, theme and render. Each agent turn runs as one transaction, so it is one undo step with a change summary. The tools are offered three ways:

1. **Built-in chat**, with API keys for any provider (through `genai`) or a local OpenAI-compatible endpoint. Keys are stored in the OS keychain.
2. **Your own Claude Code or Codex**, launched by Scenima with its MCP server attached. This is how subscriptions are used.
3. **An opt-in localhost MCP endpoint**, protected by a per-session token, for any other agent.

External agents keep their own shell and file tools, and the docs say so plainly. Chat history stays on the user's machine and never goes into the `.scn`.

### D13 · Export is video-based

- **HTML:** self-contained and offline. Each step plays as a video, with the same step, loop and reverse behaviour as presenting.
- **PPTX:** one slide per step, with an autoplaying video, a poster frame and notes. It must open and play in PowerPoint and Keynote. We write the OOXML ourselves.
- **CLI:** both exporters are available from the command line.

### D14 · Process

- **Plan.** Foreman runs the plan: capability map, then roadmap, then a Q&A and plan per milestone, then the run.
- **Linear.** Linear holds only the current milestone's tasks. They are created after that milestone's Q&A. When the milestone completes, Linear is emptied and the next milestone's tasks are added.
- **GitHub.** Trunk-based development with squash merges and Conventional Commits. PRs link their Linear issue.
- **CI.** fmt, clippy (`-D warnings`) and tests on macOS and Linux.

## Open questions

- **D1:** confirm that code is canonical, after the reader-coverage spike.
- **D9:** the decoder choice.
- **Brand:** name assets, icon and app ID. Needed by the release milestone.
- **Repo:** whether to move the repo into a GitHub organisation. Needed by the release milestone.
