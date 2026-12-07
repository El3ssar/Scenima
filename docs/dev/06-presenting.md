# Presenting & viewing

## Summary

Scenima is also the viewer and presenter for `.scn` files. This area covers:

- **Present mode**: full-screen slides on a chosen display, plus a **speaker view** with notes, a preview of the next step, a timer, a clock and progress.
- **Input**: keyboard and clickers, blackout, jumping to a slide.
- **Step playback semantics**: what next, back and jump do.
- **Viewer mode**: playing a present-ready deck without the Python runtime.
- **"Save for presenting"**.
- **Restricted (trust) mode**: protects users from untrusted custom code.
- **Rehearsal basics**.

Most UI code lives in `crates/scn-ui/src/present/` and `crates/scn-ui/src/trust/`. Navigation logic is a pure module tested on its own. The trust store lives in `scn-runtime`, because trust gates execution.

## Decisions

- **D-PRE-01 · Presenting happens in the same app, and playback needs no Python** (from D24). A present-ready deck plays entirely from embedded clips through `scn-media`. Editing still needs the runtime.
- **D-PRE-02 · Step semantics** (from D19 and D24):
  - **Next** while a clip is playing jumps to its last frame. Next while holding plays the next step.
  - A **loop** step repeats until next is pressed, then finishes its current iteration and advances (press next twice to cut immediately).
  - An **auto-next** step starts the following step as soon as it finishes.
  - **Back** plays the current step's reversed clip and lands on the end state of the previous step. Back at step 0 goes to the previous slide's **end state** without animating.
  - **Jump** (overview, typing a number + Enter) lands on the target slide's end state by default. A setting can make it land on the slide's start instead.
  - *Why:* clickers send only next and back, so a presenter must always be able to recover with a single press.
- **D-PRE-03 · Two windows** (from D24). One is the full-screen *audience* window on the presentation display. The other is the *speaker view* window on a second display. With only one display, `S` swaps between them. Display choice is remembered for each display configuration.
- **D-PRE-04 · Clicker-compatible input map.**

  | Action | Keys |
  |---|---|
  | Next | `→`, `↓`, `Space`, `PageDown`, `Enter`, `N` |
  | Back | `←`, `↑`, `PageUp`, `Backspace`, `P` |
  | Black / white screen (PowerPoint conventions) | `B` / `.`, and `W` / `,` |
  | Overview | `G` |
  | Jump to slide | number + `Enter` |
  | Swap views | `S` |
  | Exit | `Esc` |
  | Pause / reset timer | `T` / `R` |
- **D-PRE-05 · "Save for presenting" embeds final-quality clips** (from D36). It renders the whole deck at final quality (forward and reversed clips plus posters) and embeds the result into the `.scn`. The deck is present-ready when every step's current render key has an embedded clip. Any content change invalidates only the steps it affects.
- **D-PRE-06 · VS Code-style trust** (from D46).
  - A deck counts as *trusted* if it was created on this machine, or if the user clicked "Trust this deck".
  - Trust is stored per deck UUID, together with the hash of the deck's **custom code** (raw code regions and ejected slides).
  - If someone else changes the custom code (the hash differs from the last version this app saved), trust is asked for again.
  - Model-generated code is always allowed to run. Only custom code needs trust.
- **D-PRE-07 · What Restricted mode blocks.** For an untrusted deck that contains custom code: no worker jobs for that deck; the deck can't be edited, but it can be viewed and presented from embedded renders; and no AI tool call can trigger a render. A persistent banner explains why and offers "Review & trust". Hardening that applies to *every* deck lives in RUN-071: TeX without shell escape, and asset paths confined to the deck's assets.
- **D-PRE-08 · Rehearsal is basic in v1.** Rehearse mode records time per slide and per step, and stores the most recent run in the deck's metadata. The speaker view then shows that time against the current run. AI rehearsal feedback comes after v1 (D25).
- **D-PRE-09 · Keep the display awake.** While presenting, the app prevents display sleep and screen savers: an IOPMAssertion on macOS, and the `org.freedesktop.ScreenSaver` inhibit call on Linux.

## Design

### Navigation state machine (pure, `present/nav.rs`)

```mermaid
stateDiagram-v2
  [*] --> Holding: open at slide s, step 0 start (or end state on jump)
  Holding --> Playing: next (has next step)
  Playing --> Holding: clip finished & !loop & !auto_next
  Playing --> Holding: next (skip to last frame)
  Playing --> Playing: clip finished & auto_next (start next step)
  Playing --> Looping: clip finished & loop
  Looping --> Finishing: next
  Finishing --> Playing: iteration finished (start next step)
  Finishing --> Holding: next again (cut, hold last frame of loop)
  Holding --> Reversing: back (step > 0)
  Playing --> Reversing: back
  Reversing --> Holding: reversed clip finished (end of previous step)
  Holding --> Holding: back at step 0 → previous slide end state
  Holding --> Holding: jump(slide) → end state (or start, by setting)
```

- The state is `(slide_idx, step_idx, phase)`. The machine emits commands (`PlayForward(step)`, `PlayReverse(step)`, `ShowPoster(slide, step, Start|End)`, `StartLoop(step)`, `FinishLoop`) that the `scn-media` sequencer carries out. Media events (`ClipFinished`) are fed back into it.
- Steps marked "hold" at slide start: before the first step's animation, a slide shows its **step-0 start poster** (`first_png` of step 0).
- Moving forward past the last step of a slide enters the next slide's start state, which plays immediately if its first step is `auto_next`.
- The deck's last step is a hard stop. The speaker view shows "End of deck".

### Clip sources

```mermaid
flowchart LR
  N[nav commands] --> S[Sequencer scn-media]
  S --> CS{ClipSource}
  CS -->|editing| C[render cache<br/>final quality]
  CS -->|present-ready / viewer| E[embedded renders in .scn<br/>extracted once to cache by hash]
  CS -->|missing| P[poster or placeholder<br/>+ "not rendered" badge]
```

`ClipSource` resolves `(slide, step, Forward|Reverse)` to a file path in this order: **embedded → cache → missing**. Embedded entries are extracted lazily to `cache/embedded/<hash>.mp4`, because seeking directly inside a zip entry is unreliable.

### Speaker view layout

```
┌──────────────────────────────┬───────────────────┐
│                              │  NEXT (step/slide)│
│        CURRENT (live)        │   poster preview  │
│                              ├───────────────────┤
│                              │  12:41  ⏱ 08:15   │
├──────────────────────────────┤  slide 7/24 ▮▮▮▯  │
│ NOTES (scroll, A−/A+)        │  rehearsal: 07:50 │
└──────────────────────────────┴───────────────────┘
```

- Notes show the slide's notes followed by the current step's notes (?DOC defines where notes live).
- The next preview shows the next step's end poster. At a slide boundary it shows the next slide's start poster.

### Trust store

- The file is `<config>/trust.json` (`~/Library/Application Support/Scenima/trust.json` on macOS, `$XDG_CONFIG_HOME/scenima/trust.json` on Linux). Each entry is `{deck_uuid, custom_code_hash, trusted_at, origin: "local"|"user"}`.
- On save, a locally created deck updates its entry with the new hash, so your own edits never trigger a prompt.
- If an opened deck contains custom code and has no entry, or its stored hash ≠ the file's hash, it opens in Restricted mode.
- A deck with **no** custom code is always unrestricted.

### Edge cases

- **The second display is unplugged during a talk.** The audience window moves to the remaining display, and the speaker view is hidden. Plugging it back in restores the remembered layout.
- **A missing clip while presenting.** Show the end poster with a subtle badge, and the speaker view warns about it. Navigation never blocks.
- **A present-ready deck opened on a machine without the runtime.** It opens straight into the viewer; edit actions explain that a runtime install is needed.
- **Next pressed rapidly ×5.** The presses are queued and coalesced: each press completes the current clip instantly, so 5 presses = 5 steps forward, with no animation backlog.
- **Very large decks.** Only the current ±2 steps are decoded and pre-rolled.

## Open questions

- Should jumping land on the end state (current default) or the start state? Gather presenter feedback during M6 dogfooding. **Blocks M6** (setting default only).
- Where do notes live: per slide, per step, or both? Coordinate with DOC. **Blocks M6**.
- Does GPUI expose enough display hot-plug events on Linux (X11 and Wayland) for D-PRE-03? **Blocks M6**; check in PRE-011.
- Should Restricted decks allow *editing* of the model without rendering, instead of being read-only? **Blocks M6**.

## Tasks

### M1

- [ ] **PRE-001** · M1 · Navigation state machine v0 (forward and back between steps, no loops or reverse)
  - Files: `crates/scn-ui/src/present/nav.rs`
  - Depends: DOC-004
  - Done when: table-driven unit tests cover next and back across steps and slides, the end of the deck, and next-while-playing skipping to the last frame.
  - Linear: —
- [ ] **PRE-002** · M1 · Present window v0: full screen on the current display, playing step clips
  - Files: `crates/scn-ui/src/present/mod.rs`, `crates/scn-ui/src/present/window.rs`
  - Depends: PRE-001, RUN-025, UI-015
  - Done when: the "Present" command opens a full-screen window that plays the walking-skeleton deck's clips with `→`/`←`, holds the last frame, and closes with `Esc`.
  - Linear: —

### M6

- [ ] **PRE-010** · M6 · Full navigation state machine: loops, auto-next, reverse, jump
  - Files: `crates/scn-ui/src/present/nav.rs`
  - Depends: PRE-001, DOC-028
  - Done when: unit tests cover every transition in the Design diagram, including coalescing rapid presses and the jump setting (end or start state).
  - Linear: —
- [ ] **PRE-011** · M6 · Display enumeration, selection and hot-plug
  - Files: `crates/scn-ui/src/present/displays.rs`
  - Depends: PRE-002
  - Done when: the presentation and speaker displays can be chosen and are remembered for each display configuration; unplugging falls back as described in Edge cases (checked by hand on macOS and Linux, and the finding is noted here).
  - Linear: —
- [ ] **PRE-012** · M6 · Gapless playback wired to the sequencer
  - Files: `crates/scn-ui/src/present/playback.rs`
  - Depends: PRE-010, RUN-057
  - Done when: stepping through a 20-step fixture deck shows no black frames between clips (frame capture check), and back plays the reversed clips.
  - Linear: —
- [ ] **PRE-013** · M6 · Speaker view window and layout
  - Files: `crates/scn-ui/src/present/speaker_view.rs`
  - Depends: PRE-011, DOC-004
  - Done when: the speaker view shows the live current frame, the next poster, notes (scrollable, A−/A+) and progress; `S` swaps views on a single display.
  - Linear: —
- [ ] **PRE-014** · M6 · Timer and clock
  - Files: `crates/scn-ui/src/present/timer.rs`
  - Depends: PRE-013
  - Done when: elapsed time with pause and reset (`T`/`R`), wall clock, and an optional countdown target (with a colour change in the last 2 min) are tested against a mock clock.
  - Linear: —
- [ ] **PRE-015** · M6 · Input map: clickers, blackout and whiteout, jump to a slide number
  - Files: `crates/scn-ui/src/present/input.rs`
  - Depends: PRE-010
  - Done when: every D-PRE-04 binding is covered by a test of the key → action mapping; and a USB clicker (PageUp/PageDown) plus blackout are checked by hand.
  - Linear: —
- [ ] **PRE-016** · M6 · Slide overview grid (`G`)
  - Files: `crates/scn-ui/src/present/overview.rs`
  - Depends: PRE-015
  - Done when: a grid of slide posters opens; keyboard and mouse selection jump using the configured state, and `Esc` returns to where you were.
  - Linear: —
- [ ] **PRE-017** · M6 · Present polish: start from the current slide or the beginning, hide the cursor when idle, keep the display awake
  - Files: `crates/scn-ui/src/present/window.rs`, `crates/scn-ui/src/present/inhibit_sleep.rs`
  - Depends: PRE-012
  - Done when: "Present from current" and "Present from start" both work; the cursor hides after 2 s still; and during a 10-minute present the display does not sleep on macOS and Linux (checked by hand).
  - Linear: —
- [ ] **PRE-020** · M6 · `ClipSource`: embedded → cache → missing
  - Files: `crates/scn-render/src/clip_source.rs`
  - Depends: RUN-052, DOC-038
  - Done when: tests resolve clips from an embedded-only deck, a cache-only deck and a deck with missing steps; embedded clips are extracted once, by hash.
  - Linear: —
- [ ] **PRE-021** · M6 · Present-readiness check and badges
  - Files: `crates/scn-render/src/readiness.rs`, `crates/scn-ui/src/present/readiness_badge.rs`
  - Depends: PRE-020
  - Done when: `readiness(deck)` returns ready, or a list of the stale or missing steps; the editor toolbar shows it; and presenting a non-ready deck warns and offers "Render now".
  - Linear: —
- [ ] **PRE-022** · M6 · "Save for presenting" command
  - Files: `crates/scn-ui/src/commands/save_for_presenting.rs`, `crates/scn-render/src/embed.rs`
  - Depends: RUN-070, PRE-021, DOC-038
  - Done when: the command renders everything at final quality with progress and cancel, then writes clips, reversed clips and posters into the `.scn`; reopening on a machine with no runtime (`SCENIMA_HOME` empty) presents fully.
  - Linear: —
- [ ] **PRE-023** · M6 · Viewer entry points: `scenima present`, and opening a deck straight into the viewer
  - Files: `crates/scenima/src/cli/present.rs`, `crates/scn-ui/src/viewer/mod.rs`
  - Depends: PRE-022, ARC-018
  - Done when: `scenima present deck.scn [--from N]` starts presenting directly; opening a present-ready deck without a runtime shows a viewer screen with a big "Present" button and an explanation of why editing is disabled.
  - Linear: —
- [ ] **PRE-030** · M6 · Trust store
  - Files: `crates/scn-runtime/src/trust.rs`
  - Depends: DOC-002
  - Done when: unit tests cover local auto-trust on create and save, user trust, re-prompting when the hash changes, and atomic writes to `trust.json`.
  - Linear: —
- [ ] **PRE-031** · M6 · Custom-code inventory and hash
  - Files: `crates/scn-model/src/custom_code.rs`
  - Depends: SYN-015, SYN-026
  - Done when: `custom_code(deck)` lists the raw regions and ejected slides with their source, and gives a stable hash that is unaffected by model-only edits (property test).
  - Linear: —
- [ ] **PRE-032** · M6 · Restricted-mode banner and "Review & trust" dialog
  - Files: `crates/scn-ui/src/trust/banner.rs`, `crates/scn-ui/src/trust/dialog.rs`
  - Depends: PRE-030, PRE-031
  - Done when: an untrusted deck with custom code shows the banner; edit and render actions are disabled with a tooltip; the dialog lists every custom-code block with syntax-highlighted source; and accepting trusts the deck and starts renders.
  - Linear: —
- [ ] **PRE-033** · M6 · End-to-end trust enforcement test
  - Files: `crates/scenima/tests/trust_e2e.rs`
  - Depends: PRE-032, RUN-071
  - Done when: opening an untrusted deck with custom code submits zero worker jobs (instrumented pool); after trusting, it renders; and editing the custom code externally triggers the prompt again.
  - Linear: —
- [ ] **PRE-034** · M6 · Rehearse mode (timings per slide and step)
  - Files: `crates/scn-ui/src/present/rehearsal.rs`
  - Depends: PRE-014, DOC-046
  - Done when: rehearsing records the timings into the deck metadata (undoable as one op); the speaker view shows the previous run next to the live one; and a summary screen appears at the end.
  - Linear: —
- [ ] **PRE-035** · M6 · Accessibility of present mode and the speaker view
  - Files: `crates/scn-ui/src/present/a11y.rs`
  - Depends: PRE-013, UI-015
  - Done when: speaker-view elements have AccessKit labels; the slide position is announced on change; and every action is reachable from the keyboard (checked with VoiceOver).
  - Linear: —

### M9

- [ ] **PRE-090** · M9 · Opening `.scn` files from the OS (double-click, "Open with")
  - Files: `crates/scenima/src/open_files.rs`
  - Depends: PRE-023, DEV-023, DEV-024
  - Done when: double-clicking a `.scn` in Finder or a Linux file manager opens it (in the viewer if Restricted or present-ready without a runtime, otherwise in the editor), whether or not the app was already running.
  - Linear: —
- [ ] **PRE-091** · M9 · Presenting latency budget
  - Files: `crates/scn-ui/tests/present_latency.rs`
  - Depends: PRE-012, RUN-093
  - Done when: an automated test measures keypress → first new frame < 100 ms (p95) and steady 60 fps playback on the reference machines; the results are recorded in `01-architecture.md`.
  - Linear: —
