# 00 · Vision

## Summary

Scenima is a desktop app for building **beautiful, animated presentations powered by Manim**. You design on a visual canvas, choreograph animations on a click-step timeline, and edit the same slide as plain Manim Python whenever you want. Any AI can help, whether through an API key, a subscription or a local model. You present from Scenima itself, or share the deck as HTML, PPTX or Keynote.

It's built in Rust with GPUI. It's open source under a dual Apache-2.0/MIT licence, ships first for macOS and Linux, and saves decks in its own `.scn` format.

## Decisions

- **D-VIS-01 · Persona: technical presenters** (from D1). Our main users are researchers, teachers, engineers and students giving maths, science or technical talks. They want 3Blue1Brown-quality visuals without becoming Manim experts. Code is always available but never required.
  *Why:* this is where Manim's strengths matter most and where today's tools leave the biggest gap.
- **D-VIS-02 · Hybrid authoring, canvas first** (D2, D9). The visual canvas and timeline are the main surface. Every slide is also real, editable Manim code. GUI and code stay in sync in both directions.
  *Why:* visual tools alone hit a ceiling, and code-first tools exclude most presenters. Bidirectional sync serves both.
- **D-VIS-03 · AI-native, provider-agnostic** (D12, D25, D27). Three lanes: API keys for any provider including local ones, subscriptions (Sign in with ChatGPT, or the user's own Claude Code), and external ACP agents. All three edit decks through one MCP tool surface.
  *Why:* users already pay for an AI. Scenima should use whichever one they have.
- **D-VIS-04 · Own format, app as viewer** (D7, D24). `.scn` is the default format. A "present-ready" `.scn` plays in Scenima without Python. HTML, PPTX and Keynote are the export formats (D32).
  *Why:* a structured native format is what makes timeline editing, AI edits and faithful exports possible.
- **D-VIS-05 · Open source, dual Apache-2.0/MIT** (D4). *Why:* it matches the Rust and GPUI ecosystem and makes outside contributions realistic.
- **D-VIS-06 · Platforms: macOS and Linux first, Windows after v1** (D3).
- **D-VIS-07 · Outstanding UI is a feature, not polish** (D22, D23). Our own design system, dark-first, with micro-animations. Decks look beautiful by default thanks to token themes and a template gallery.

## Design

### Product pillars

1. **Beautiful by default.** A new deck already looks good. The defaults for themes, typography and animations come from designers, not engineers.
2. **Visual and code are one thing.** Edit the canvas and the code changes. Edit the code and the canvas changes. Nothing is ever lost.
3. **Animation is first-class.** Click steps, timing, easing and morphs between slides are all editable visually.
4. **Bring your own AI.** Any provider, subscription or local model, with safe edits: one undo step and a change summary.
5. **Present anywhere.** Native presenting with a speaker view, plus exports that keep the animation.

### Positioning

| | Scenima | Manimble | manim-slides | Keynote / PowerPoint |
|---|---|---|---|---|
| Authoring | Canvas + timeline + code, two-way | Canvas patches Python; no animation UI | Code only | Visual only |
| Animation editing | Visual step timeline + code | Code or agent only | Code | Visual, but no Manim |
| Source of truth | Structured model ↔ idiomatic Manim | Python files | Python files | Proprietary |
| AI | API keys + subscriptions + ACP agents via MCP | Terminal running CLI agents | — | Vendor AI |
| Platforms | macOS + Linux (Windows later) | macOS | Cross-platform (Qt) | macOS / Windows |
| Export with animation | HTML, PPTX, Keynote (video steps) | PPTX/Keynote lose animation | HTML, experimental PPTX | Native |
| Viewer without Python | Yes (present-ready `.scn`) | No | No | n/a |

### v1 scope

- Authoring: text, LaTeX, shapes and Manim objects; images and video; plots (Axes/graphs); code blocks (D47).
- Two-way code sync, with raw code regions and eject (D13–D16).
- Click steps with a mini timeline, and carry-over between slides (D18, D19).
- Deck themes and a template gallery (D23). Our own app design system (D22).
- Present mode, speaker view, trust/Restricted mode (D24, D46).
- AI: chat agent, inline actions, all three lanes, external MCP endpoint (D25–D28).
- Export: HTML, PPTX (video steps), Keynote via JXA (D29–D32).
- Signed releases, auto-update, opt-in crash reports (D42, D48).

### After v1

AI visual self-check, AI speaker notes/script/rehearsal, editable PPTX hybrid, 3D scenes, importing PPTX/Beamer/manim-slides, real-time collaboration (CRDT), phone remote, OS sandbox for workers, Windows, localisation. The canonical list is [roadmap.md](roadmap.md#after-v1-backlog).

### Non-goals

- A general vector design tool (Figma) or a video editor (Premiere). Every object on a slide must be something Manim can render.
- Writing `.key` files directly (D31), or PDF/MP4/GIF export in v1 (D32).
- Hosting or cloud sync in v1. Scenima is local-first.
- Routing users' Claude.ai credentials through Scenima (D27). We only drive the user's own Claude Code.
- Usage analytics (D48).

### Success criteria for v1

- A new user installs Scenima, finishes runtime setup and presents a themed, animated three-slide deck in **under 15 minutes** without writing code.
- A Manim user opens a slide's code, edits it and goes back to the canvas **without losing anything**. Round-trip tests enforce this.
- An AI agent (in any lane) builds a ten-slide deck from an outline, and the user can undo it in one step.
- A deck exported to HTML plays with all its animations in a current Chrome, Firefox or Safari on a machine without Scenima.
- The performance budgets in [01-architecture.md](01-architecture.md) hold on a 2022-era laptop.

## Open questions

- Public name/brand assets (logo, icon, colours for the website). Blocks M9.
- Whether to move the repo into a GitHub organisation and make it public before v1 (the org move was deferred when we created the repo). Blocks M9.

## Tasks

### M0

- [ ] **VIS-001** · M0 · Write the root README (pitch, status, screenshots placeholder, build-from-source)
  - Files: `README.md`
  - Depends: —
  - Done when: the README renders on GitHub with the pitch, the "pre-alpha" status, the licence badges and links to `docs/dev/`.
  - Linear: —
- [ ] **VIS-002** · M0 · Record the decisions behind the product pillars as ADR-0001
  - Files: `docs/dev/adr/0001-product-pillars-and-source-of-truth.md`
  - Depends: —
  - Done when: ADR-0001 is Accepted and records D-VIS-01…07 and the two-way sync decision (D9) with the options we considered.
  - Linear: —

### M5

- [ ] **VIS-003** · M5 · Define the starter template set (topics and look for 6–8 templates)
  - Files: `docs/dev/00-vision.md`
  - Depends: DOC-032
  - Done when: this doc lists each template with its purpose, palette and typography intent, and both of us have signed off.
  - Linear: —

### M9

- [ ] **VIS-004** · M9 · Create the user documentation site skeleton (mdBook)
  - Files: `docs/user/book.toml`, `docs/user/src/SUMMARY.md`, `docs/user/src/introduction.md`
  - Depends: —
  - Done when: `mdbook build docs/user` succeeds locally; publishing is handled by DEV-030.
  - Linear: —
- [ ] **VIS-005** · M9 · Write the getting-started guide (install, first deck, present, export)
  - Files: `docs/user/src/getting-started.md`, `docs/user/src/presenting.md`, `docs/user/src/exporting.md`
  - Depends: VIS-004
  - Done when: a new tester follows the guide and presents a deck in under 15 minutes.
  - Linear: —
- [ ] **VIS-006** · M9 · Write the guides for AI setup and code editing
  - Files: `docs/user/src/ai.md`, `docs/user/src/code-editing.md`
  - Depends: VIS-004
  - Done when: both guides cover every AI lane and the raw-code-region and eject behaviour, with screenshots.
  - Linear: —
- [ ] **VIS-007** · M9 · Update the README for v1 (real screenshots, install instructions, feature list)
  - Files: `README.md`
  - Depends: VIS-005
  - Done when: the README shows v1 screenshots and Homebrew/AppImage/Flatpak install commands that work.
  - Linear: —
- [ ] **VIS-008** · M9 · Check the v1 success criteria and write up the results
  - Files: `docs/dev/00-vision.md`
  - Depends: VIS-005, VIS-006
  - Done when: each success criterion above is marked met or not met, with evidence linked.
  - Linear: —
