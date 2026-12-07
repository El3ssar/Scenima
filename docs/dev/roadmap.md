# Roadmap

The order is a **walking skeleton first**: one thin path through the whole system (M1), and then each milestone widens one area. Milestones map to Linear projects. We plan inside each milestone with two-week Linear cycles.

A milestone is **done** when all of its exit criteria hold on `main`, CI is green, and its tasks are ticked or explicitly moved to a later milestone (with a note in the task).

## Milestones

### M0: Foundations
**Goal**: a repo that two people can work in productively, and early answers on the riskiest technology.
**Exit criteria**
- The Cargo workspace builds with every crate stubbed. CI runs fmt, clippy and tests on macOS and Linux.
- CONTRIBUTING.md, the issue and PR templates, labels, branch protection and the Linear↔GitHub integration all work.
- Every M0 spike has its finding written in its area doc: gpui-kit window, ffmpeg frames in GPUI, a uv-managed Python worker, tree-sitter lifting, Keynote movie autoplay.

### M1: Walking skeleton
**Goal**: open a deck, see one slide containing text and an equation, render it with Manim, present it and export it to HTML.
**Exit criteria**
- `.scn` v0 can be read and written, with a model holding text and `MathTex`.
- First run installs the Python and Manim runtime with uv. The worker answers JSON-RPC.
- Codegen v0 produces runnable Manim code. Sprites appear on the canvas, and a one-step clip renders.
- A basic present mode plays the clip full screen. HTML export v0 opens in a browser.

### M2: Document core & editing
**Goal**: real editing with undo, safe autosave and a complete inspector.
**Exit criteria**
- Every edit goes through the operation log: undo and redo work, autosave runs, and the app recovers after a crash.
- The Manim registry is generated from Manim CE, and a generic inspector edits any object from the registry.
- The slide navigator works. The canvas supports select, move, resize, snapping and guides.
- Images, fonts and videos are embedded in the `.scn` and deduplicated by hash.

### M3: Two-way code sync
**Goal**: the GUI and the code are interchangeable ways to edit the same slide.
**Exit criteria**
- The code editor panel stays live and in sync with the canvas.
- The tree-sitter lifter maps the supported subset back into the model. Anything else becomes a raw code region and is never lost.
- Canvas edits produce minimal text patches that keep comments and formatting.
- A slide can be ejected to code. Round-trip property tests pass.

### M4: Animation
**Goal**: author click steps and animations visually.
**Exit criteria**
- The step list and the per-step mini timeline are in place: parallel or sequential animations, duration, delay, lag ratio and easing.
- The animation registry is wired to the inspector.
- A slide can continue from the end state of the previous slide.
- The render scheduler renders clips in parallel and caches them. Reversed clips are generated, and preview playback can scrub.

### M5: Design & content
**Goal**: the app looks outstanding and decks look beautiful by default.
**Exit criteria**
- The design-system tokens and the component gallery are complete, with dark and light themes polished.
- Deck themes are built from tokens, and a starter template gallery exists.
- Images, video, plots and code blocks can be authored visually.

### M6: Present & view
**Goal**: give the talk from Scenima, and let anyone open a `.scn` safely.
**Exit criteria**
- Speaker view works on a second display: notes, next step and timer. Clicker and keyboard both work, and going back plays the step reversed.
- "Save for presenting" embeds clips, and a present-ready deck plays without Python.
- Restricted (trust) mode protects users from untrusted decks.

### M7: AI
**Goal**: any provider, subscription or local agent can build and edit decks.
**Exit criteria**
- The MCP tool server covers the deck API.
- The chat panel and inline actions work. AI transactions undo in one step and come with a change summary.
- Lane 1 works: API keys for any provider plus OpenAI-compatible local endpoints, with keys in the keychain.
- Lane 2 works: Sign in with ChatGPT, and the user's installed Claude Code.
- Lane 3 works: ACP agents. An external local MCP endpoint is available, off by default.

### M8: Export
**Goal**: share decks with people who don't have Scenima.
**Exit criteria**
- HTML export is complete: self-contained, with steps, loops, notes and reverse.
- The PPTX writer embeds autoplaying clips, poster frames and notes.
- Keynote export works through JXA on macOS.

### M9: Release v1.0
**Goal**: a public v1 that installs and updates cleanly.
**Exit criteria**
- The macOS DMG is signed and notarized. Linux ships as an AppImage and a Flatpak. Nightly builds and a Homebrew cask exist.
- Auto-update works. Opt-in crash reports work. First-run onboarding is polished.
- The performance budgets in `01-architecture.md` are met. User docs are published.

## After v1 (backlog)

- AI visual self-check loop (the agent looks at rendered frames)
- Speaker notes, script and rehearsal feedback generated by AI
- Editable PPTX hybrid (native shapes and text, with video only for animated parts)
- 3D scenes
- Import from PPTX, Beamer and manim-slides projects
- Real-time collaboration (CRDT)
- Phone remote for presenting
- OS-level sandbox for Python workers
- Windows support
- Localisation

## Progress roll-up

<!-- Update in each PR that ticks tasks. Format: done/total. Struck tasks are not counted. 366 active tasks as of 2026-12-07. -->

| Area | M0 | M1 | M2 | M3 | M4 | M5 | M6 | M7 | M8 | M9 |
|---|---|---|---|---|---|---|---|---|---|---|
| VIS | 0/2 | — | — | — | — | 0/1 | — | — | — | 0/5 |
| ARC | 0/17 | 0/4 | 0/3 | — | 0/1 | — | 0/1 | 0/1 | — | 0/4 |
| DOC | — | 0/7 | 0/16 | 0/3 | 0/4 | 0/6 | 0/4 | 0/3 | — | 0/2 |
| SYN | 0/2 | 0/4 | — | 0/21 | 0/6 | 0/5 | — | 0/1 | — | 0/2 |
| RUN | 0/2 | 0/18 | 0/12 | — | 0/10 | 0/2 | 0/2 | — | — | 0/4 |
| UI | 0/3 | 0/11 | 0/16 | 0/6 | 0/8 | 0/10 | 0/2 | 0/5 | — | 0/4 |
| PRE | — | 0/2 | — | — | — | — | 0/18 | — | — | 0/2 |
| AI | — | — | 0/1 | 0/1 | 0/1 | — | — | 0/41 | — | 0/2 |
| EXP | 0/1 | 0/4 | — | — | — | — | — | — | 0/21 | 0/2 |
| DEV | 1/18 | — | 0/3 | — | — | — | — | — | — | 0/9 |
| **Total** | **1/45** | **0/50** | **0/51** | **0/31** | **0/30** | **0/24** | **0/27** | **0/51** | **0/21** | **0/36** |
