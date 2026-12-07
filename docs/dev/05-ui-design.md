# 05 · UI & design

## Summary

This doc covers everything the user sees and touches while editing a deck:

- the app's own design system (tokens, components and the component gallery)
- the app shell: window, command palette, menus, settings and welcome screen
- the dock layout and workspace presets
- the slide navigator, canvas, inspector, step list with its mini timeline, and code editor panel
- the asset library, the deck theme editor and the template gallery
- the plot and code-block editors
- the UI surfaces of the AI features
- accessibility

All views live in `scn-ui`, which builds on gpui-kit (gpui-component plus `gpui-pre`). No other crate depends on GPUI. Present mode UI is specified in `06-presenting.md`, and AI behaviour in `07-ai.md`. This doc only covers the widgets.

## Decisions

- **D-UI-01: our own token design system, dark first.** (D22) Every colour, size, radius, shadow and motion value comes from one token set in `scn-ui::theme::tokens`. We map those tokens onto gpui-component's theme instead of using its stock look. There are two themes, dark (the default) and light. *Why:* an "outstandingly good interface" needs one consistent visual voice, and stock component looks read as generic.
- **D-UI-02: gpui-kit pinned, behind our own crate.** (D11) `scn-ui` is the only crate that imports `gpui`, `gpui-component` or `gpui-kit`. Versions are pinned exactly in the workspace `Cargo.toml`. A thin `scn-ui::kit` module re-exports what we use, so moving to the official `gpui` crate later touches one module plus whatever API drift there is. *Why:* GPUI is pre-1.0 and its official crate isn't published yet.
- **D-UI-03: dockable panels with workspace presets.** (D21) We use gpui-component's dock: navigator on the left, canvas in the centre, inspector on the right, step timeline at the bottom, and AI chat and code editor as dockable panels or tabs. There are four presets (Design, Animate, Code, Review) on `⌘1`–`⌘4`. Each user's layouts are stored in the app config dir, not in the `.scn`. *Why:* different tasks need different panels, and layout is personal.
- **D-UI-04: the canvas composites Manim sprites under a native overlay.** (D10) Every object is drawn from a transparent PNG sprite that the worker renders, placed at the model's transform. Handles, guides, snapping, selection and the safe area are drawn natively by GPUI on top. While a sprite is re-rendering, the old one stays visible, transformed, with a subtle "stale" mark. *Why:* what you see matches Manim's output, and interaction stays at 60 fps.
- **D-UI-05: a generic inspector driven by the registry, with overrides.** (D17) The inspector reads parameter types from `scn-registry` and picks a field widget for each type. Hand-written overrides (in `crates/scn-registry/data/overrides/`) group parameters, rename them, hide them, or swap in better widgets such as sliders or the colour-token picker. *Why:* a new Manim version means regenerating the registry, not writing new UI.
- **D-UI-06: a step list with a mini timeline per step.** (D19) The bottom panel shows the slide's click steps as a horizontal strip. The selected step expands into a track view: one row per animation, bars for delay and duration, a group toggle for parallel or sequential, lag ratio, and an easing editor. *Why:* this matches how Manim plays animations (`self.play` and `AnimationGroup`) and how presenters think about clicks.
- **D-UI-07: the code editor is gpui-component's editor with live sync.** (D13–D16) Syntax highlighting uses tree-sitter-python, the same parse the lifter uses. The gutter shows sync state and lifter diagnostics, and raw code regions are tinted. *Why:* we reuse a production-grade editor, and every user can see which parts of the code are visual.
- **D-UI-08: keyboard first, accessible.** (Defaults) Every action is reachable from the command palette and has a shortcut that can be rebound. Focus order is explicit. AccessKit is enabled through gpui-kit. Every token pair meets a WCAG AA contrast ratio. *Why:* power users of technical tools expect this, and it is the right thing to do.
- **D-UI-09: Lucide icons.** We use the Lucide icon set as SVG assets (ISC licence), which gpui-component already uses. Custom Manim-specific glyphs (MathTex, Axes, step, carry-over) are drawn in the same 24px, 1.5px-stroke style. *Why:* one consistent, open-licensed icon language.
- **D-UI-10: Inter for the UI, JetBrains Mono for code, embedded in the app binary.** Both fonts are under the OFL. Deck fonts are a separate matter and are set by deck themes (D23). *Why:* the app looks the same on every platform, and the fonts are excellent at small sizes.
- **D-UI-11: token-based deck themes and a template gallery.** (D23) The theme editor edits the deck theme tokens stored in `scn-model`. The template gallery ships starter decks as `.scn` files bundled with the app. *Why:* decks look beautiful by default, and themes can be shared.
- **D-UI-12: English-only strings, kept in one place.** (Defaults) Every user-visible string goes through `scn-ui::strings` (a `t!("key")`-style lookup backed by an English table), so we can add localisation after v1. *Why:* translating later costs almost nothing extra now.

## Design

### Design tokens (`crates/scn-ui/src/theme/tokens.rs`)

**Colour primitives.** Each scale has 12 steps, in the style of Radix: 1–2 for backgrounds, 3–5 for interactive surfaces, 6–8 for borders, 9–10 for solid fills, and 11–12 for text. The scales are:

- `gray` (slightly cool)
- `accent` (an electric indigo; it can be swapped)
- `green`, `amber`, `red`, `blue` (for status)
- `manim` (Manim's default blue, used for render and Manim cues)

Each scale has a dark and a light variant, defined in OKLCH and converted to `Hsla` at build time.

**Semantic roles.** Components only ever use these roles:

| Role | Use |
|---|---|
| `bg.app`, `bg.panel`, `bg.raised`, `bg.overlay`, `bg.canvas` | surfaces from back to front; `bg.canvas` is the neutral area around the slide |
| `fg.default`, `fg.muted`, `fg.subtle`, `fg.on_accent` | text |
| `border.default`, `border.strong`, `border.focus` | lines and the focus ring |
| `accent.solid`, `accent.hover`, `accent.soft` | primary actions and selection |
| `status.ok/warn/error/info` + `.soft` | render state, diagnostics, toasts |
| `canvas.selection`, `canvas.guide`, `canvas.snap`, `canvas.safe_area`, `canvas.stale` | canvas overlays |
| `sync.visual`, `sync.raw`, `sync.error` | code editor gutter and region tints |

**Typography.** The UI uses Inter with `font-feature-settings: "cv11", "ss01"`. The scale is 11/12/13 (base)/14/16/20/24/32 px, with line heights 16/16/20/20/24/28/32/40. Weights are 400, 500 and 600. Code uses JetBrains Mono at 12 and 13.

**Spacing.** A 4px base: 0, 2, 4, 6, 8, 12, 16, 20, 24, 32, 40, 48, 64.

**Radii.** `xs`=3, `sm`=5, `md`=7 (the default control), `lg`=10 (panels and popovers), `xl`=14 (dialogs), and `full`.

**Elevation.** Four levels, `e0`–`e3`. Each combines a shadow (offset, blur, alpha per theme) with a 1px inner highlight on dark surfaces.

**Motion.** Durations are `instant` 0, `fast` 120 ms, `base` 180 ms and `slow` 280 ms. Easings are `standard` (0.2, 0, 0, 1), `emphasized` (0.3, 0, 0, 1) and `exit` (0.4, 0, 1, 1). If the OS asks for reduced motion, every duration becomes 0.

**Mapping onto gpui-kit.** `theme/kit_bridge.rs` builds a `gpui_component::Theme` (or whatever theme structure is current) from our semantic roles. Our own widgets read tokens directly through `cx.theme_tokens()`. Changing the theme at runtime re-applies both.

### Component gallery

There is a `--gallery` flag on the `scenima` binary, available in debug builds only, plus a "Gallery" item in the developer menu. It opens a story-book window with every component in each state (default, hover, active, disabled, error) and in both themes, along with a page listing the tokens. It is our visual regression surface. Headless GPUI tests render selected stories and compare structural snapshots.

### App shell

```mermaid
flowchart LR
  Start[Welcome window<br/>recent · templates · open] -->|open/new| Win[Deck window]
  Start -->|first run| Onb[Runtime setup<br/>?RUN onboarding]
  Win --> Dock[Dock layout]
  Win --> Pal[Command palette ⌘K]
  Win --> Set[Settings window ⌘,]
  Win --> Present[Present mode → 06]
```

- **Window.** There is one window per deck. On macOS the title bar is custom, with traffic lights inset; on Linux it uses client-side decorations through GPUI. The title bar shows: the deck name and dirty dot, a breadcrumb (deck › slide › step), the workspace preset switcher, render status (a worker-pool spinner and queue count), a trust badge (from `06`), a Present button and an AI button.
- **Command palette (`⌘K`).** A fuzzy search over a central `ActionRegistry`: every action has an id, a label, a shortcut, a context predicate and a handler. It also searches slides and objects (by id), and goes to a slide (`#3`).
- **Shortcuts.** The default keymap lives in `crates/scn-ui/assets/keymap-default.json`. Users override it in `keymap.json` in the config dir. Each keymap context (canvas, timeline, editor, navigator) is checked against focus.
- **Menus.** On macOS this is the native menu bar through GPUI's `cx.set_menus`. On Linux the menu sits in the title bar as a hamburger menu. The menus are File, Edit, View, Insert, Slide, Arrange, Present, AI and Help, and every item maps to an `ActionRegistry` action.
- **Settings window.** Settings are grouped into sections: General, Appearance (theme, density), Keymap, Runtime (Python path, workers, TeX, owned by `RUN-041`), AI (providers, owned by 07), Privacy, and Advanced. Settings are stored as TOML in the config dir. The settings window is generic: each settings struct declares its fields, and the UI renders them.
- **Welcome window.** It offers: recent decks with thumbnails, New from template (the template gallery), Open…, and a short "What's new". On first run, if the runtime isn't ready, it shows the onboarding card from RUN; the UI only provides the card and the progress view.

### Dock layout & presets

| Preset | Left | Centre | Right | Bottom |
|---|---|---|---|---|
| Design `⌘1` | Navigator | Canvas | Inspector | Steps (collapsed) |
| Animate `⌘2` | Navigator | Canvas | Inspector (animation tab) | Steps + timeline (expanded) |
| Code `⌘3` | Navigator (narrow) | Code editor ‖ Canvas split | — | Diagnostics |
| Review `⌘4` | Navigator (large thumbs) | Canvas (preview playback) | AI chat | — |

Layouts are saved as gpui-component dock state JSON, one per preset, in `config/layouts/<preset>.json`. "Reset layout" restores the built-in default.

### Slide navigator

- A virtualised vertical list of thumbnails (the first frame of the last rendered step, or a sprite composite as a fallback). Each shows the slide number and title, and badges for render state, raw code (`</>`), ejected slides, and carry-over (a chain icon linking a slide to the one before it).
- Drag to reorder. Multi-select with ⇧ and ⌘. Context menu: duplicate, delete, eject, toggle "continue from previous", skip in presentation.
- Each of these emits ops through `DOC-012`.

### Canvas

**Layers, from bottom to top:**

1. Canvas background (`bg.canvas`).
2. The slide frame, at the deck's aspect ratio (16:9 by default).
3. The slide background: the theme backdrop sprite.
4. Object sprites in z-order.
5. Raw code region sprites, with a dashed outline when hovered.
6. Overlays: safe area, guides, snap lines, selection boxes, handles, marquee.
7. HUD: zoom level, render status for each object, and toasts.

**Sprite compositing.** `CanvasView` keeps a `SpriteCache` keyed by `(object_id, sprite_hash)`. It gets frames from `RUN-020`, which returns a PNG plus a bounding box in Manim units. A view transform (zoom and pan) maps Manim units to pixels: Manim's frame is 14.22 × 8 units at 16:9. While a drag is in progress, the sprite moves under a local transform. On release, a `Transform` op is committed, and a background re-render is requested only if the sprite's hash changed. Pure moves don't change the hash.

**Interaction:**

- **Selection:** click, ⇧ to extend, ⌘-click to toggle, marquee drag, Esc to clear, Tab to cycle.
- **Handles:** 8 resize handles plus a rotate handle. Hold ⇧ to keep proportions and ⌥ to resize from the centre.
- **Snapping:** to the slide edges and centre, to other objects' edges and centres, to equal spacing, and to the Manim grid (0.5 units, toggleable). Snapping is off while ⌘ is held. Smart guides show the distance in Manim units.
- **Align and distribute:** six align actions and two distribute actions, on multi-selections, from the toolbar and the Arrange menu.
- **Zoom and pan:** pinch or ⌘-scroll to zoom, space-drag or two-finger scroll to pan. `⌘0` fits, `⌘1` is 100% (the preset keys move to `⌃1`–`⌃4` when the canvas has focus). Zoom ranges from 10% to 800%.
- **Rulers** (toggle) are in Manim units. **The safe area** (toggle) is a 5% inset.
- **Render status for each object:** a small corner dot. No dot means fresh, a pulsing `status.info` dot means rendering, a `canvas.stale` hatch means stale, and `status.error` with a tooltip means a failed render (the tooltip shows the worker's error).
- **Raw code regions** are selectable as one unit. They can be moved, scaled and animated as a group, but not edited inside. Double-clicking one jumps to its lines in the code editor.
- **Text editing** happens inline, with a native caret overlay, then re-renders on commit (Enter or blur). LaTeX objects open a popover with a TeX field and a live preview sprite.

### Inspector

The inspector has tabs: **Object**, **Animation** (when a step animation is selected), **Slide** and **Deck**.

The widget for each field comes from the registry's parameter type:

| Registry type | Widget |
|---|---|
| `bool` | toggle |
| `int`/`float` with range | slider + number field (drag-to-scrub label) |
| `float` unbounded | number field with unit (`u` Manim units, `s`, `°`) |
| `str` | text field; `tex` subtype → TeX field with preview |
| `Color`/`ManimColor` | colour-token picker (theme tokens first, then custom OKLCH/hex) |
| `Vector3`/point | x/y(/z) fields + "pick on canvas" |
| `enum`/`Literal` | segmented control (≤4 options) or select |
| `rate_func` | easing picker (presets + curve editor) |
| `Mobject` ref | object picker (from the canvas or a list) |
| `list[...]` | repeatable rows |
| unknown | read-only text + "edit in code" link |

Overrides (`data/overrides/*.toml`) can set groups, order, labels, hidden fields, a widget kind, ranges and units. When several objects are selected, the inspector shows the fields they share, and fields with different values show as "Mixed".

### Step list & mini timeline

```
┌ Steps ─────────────────────────────────────────────────────────────┐
│ [0 Enter] [1 Write eq] [2 Transform] [+]          ⟲ loop  → auto  │
├ Step 2 ────────────────────────────────────────────────────────────┤
│ ▸ Group: parallel ▾     lag 0.2                         0s ─── 2.4s│
│   TransformMatchingTex  eq1 → eq2    ███████████████░░░             │
│   FadeOut               title          ░░░████████                  │
└────────────────────────────────────────────────────────────────────┘
```

- Step chips can be reordered by dragging, renamed, and given loop and auto-next flags (the manim-slides semantics in `DOC-028`). Each step has a "play from here" preview.
- Tracks: drag a bar to change its delay, drag its right edge to change its duration, nest groups, and switch a group between sequential and parallel.
- The easing editor is a cubic-bezier editor plus Manim's named `rate_functions`. Named functions that aren't a bezier show as a sampled curve and are read-only.
- Preview: the playhead scrubs the rendered step clip through `RUN-056`. If the clip is stale, it shows "Rendering…" over the last frame.

### Code editor panel

- It shows the slide's code from `SYN-023`. Edits are debounced by 300 ms and then lifted.
- Gutter markers: green bar for regions mapped to the model, purple for raw code regions, red for parse or lift errors (with a diagnostic on hover).
- The cursor and the canvas selection stay in sync both ways (the object under the cursor is selected, and selecting an object reveals its lines).
- Ejected slides show a banner, "This slide is code-only", with a button to re-lift (only when the whole slide can be lifted).
- The panel is read-only, with a "Trust deck to run code" notice, when the deck is in Restricted mode (`06`).

### Asset library

A panel or popover that lists the deck's embedded assets: images, videos, fonts. It shows a thumbnail, size and usage count for each. You can drag an asset onto the canvas, replace it, find where it's used, and remove unused assets. Imports go through `DOC-022`.

### Deck theme editor & template gallery

- **Theme editor** (Inspector › Deck › Theme, or the Theme dialog): palette tokens with contrast checks, heading/body/math fonts, the size scale, the background (solid, gradient or image), the default animation style (enter/exit animations and duration), and the LaTeX preamble. Changes preview live on the current slide's sprites, which re-render in batch. There are actions to save the theme as a `.scntheme` file and to import one.
- **Template gallery**: a grid of bundled `.scn` templates (6–10 at v1, for example *Lecture*, *Paper talk*, *Minimal dark*, *Chalkboard*, *Blueprint*, *Keynote-esque*), with search, filters (light or dark, use case) and a hover preview that plays the first step. "Use template" copies the template into a new deck.

### Plot & code-block editors (M5)

- **Plot editor**: axes ranges, ticks, labels, then a list of function rows (the expression goes through `SYN-011`, plus colour and domain), and points or data from CSV paste. It edits the plot object's model, and each row maps to a registry type.
- **Code-block editor**: source text, language, theme style, line numbers, and highlighted ranges. It renders with Manim `Code`.

### AI UI surfaces (behaviour in 07)

- **Chat panel**: messages with streaming text, tool-call chips you can expand ("add_object · eq3"), the provider and model picker, a token and cost counter, Stop and Retry buttons, and attachments (files, the current slide, the current selection).
- **Change-summary card**: shown after each AI transaction. It lists the slides and objects touched, each with a jump link, and has "Undo all" and "Keep" buttons. In review mode it becomes a proposal list with a ✓/✗ for each change and an "Apply selected" button.
- **Inline action popover**: `⌘J` on a selection opens actions that depend on what's selected (Animate this, Fix LaTeX, Clean up layout, Explain code, Custom…), and the result streams into the same card UI.

### Accessibility

- Focus order: title bar → navigator → canvas → inspector → bottom panel → side panels. `F6` cycles between regions.
- Every canvas object is exposed to AccessKit with its role, name (object id and kind) and bounds. Arrow keys nudge the selection (⇧ for larger steps).
- Every token pair is checked for contrast by a unit test (≥ 4.5:1 for text, ≥ 3:1 for UI glyphs).
- Reduced motion, focus rings drawn with `border.focus`, and all hit targets at least 24px.

### Testing

- **Headless GPUI tests** (`gpui::TestAppContext`): action dispatch, dock preset switching, selection logic, inspector widget mapping, timeline drag maths, navigator reorder → emitted ops.
- **Pure logic is kept out of views** (`canvas/geometry.rs`, `timeline/layout.rs`) and is unit-tested and property-tested (snapping, hit testing).
- The gallery stories are used as snapshot fixtures.

### Performance budgets (UI)

- Canvas interaction at ≥ 60 fps with 200 objects.
- Inspector update in < 16 ms after a selection change.
- Navigator scrolling at 60 fps with 300 slides (virtualised).
- Cold start to the welcome window in < 800 ms on an M1 or a recent Linux laptop.

## Open questions

- **Exact gpui-kit theming surface**: does our token bridge replace gpui-component's `Theme` struct or extend it? The M0 spike UI-001 answers this. *Blocks M1.*
- **Thumbnail source**: the worker renders the last frame, or we composite sprites on the Rust side. We'll decide after measuring cost in M2. *Blocks M2 (UI-030).*
- **Native menu bar on Linux**: whether to support the GTK global menu. Not planned for v1. *Blocks M9 polish only.*
- **Custom title bar on Linux Wayland compositors without server-side decorations**: needs testing. *Blocks M1.*
- **The easing curve editor for non-bezier rate functions**: read-only is fine for v1. Editable custom curves would need codegen support (`?SYN`). *Blocks M4.*

## Tasks

### M0

- [ ] **UI-001** · M0 · Spike: gpui-kit window with dock, theme override and an image element
  - Files: `spikes/ui-gpui-kit/src/main.rs`, `spikes/ui-gpui-kit/Cargo.toml`
  - Depends: ARC-001
  - Done when: the spike opens a window on macOS and Linux with a three-panel dock, a custom theme colour applied through the gpui-component theme API, and a PNG rendered in the centre panel. The finding (API surface, pain points, how to override the theme) is written under "Spike findings" in this doc.
  - Linear: —
- [ ] **UI-002** · M0 · Spike: measure the cost of compositing 200 transformed PNG sprites in GPUI
  - Files: `spikes/ui-gpui-kit/src/sprites.rs`
  - Depends: UI-001
  - Done when: a frame-time measurement while dragging 200 sprites is recorded in this doc, along with a recommended approach (`img` elements or a custom `Element` that paints images).
  - Linear: —
- [ ] **UI-003** · M0 · Create the `scn-ui` crate with the `kit` re-export module and pinned dependencies
  - Files: `crates/scn-ui/Cargo.toml`, `crates/scn-ui/src/lib.rs`, `crates/scn-ui/src/kit.rs`
  - Depends: UI-001, ARC-001
  - Done when: `cargo build -p scn-ui` passes, the gpui-kit version is pinned with `=`, and no other crate depends on gpui.
  - Linear: —

### M1

- [ ] **UI-010** · M1 · Design tokens: primitive scales and semantic roles (dark and light)
  - Files: `crates/scn-ui/src/theme/tokens.rs`, `crates/scn-ui/src/theme/mod.rs`
  - Depends: UI-003
  - Done when: both themes define every semantic role, and a unit test checks contrast (text ≥ 4.5:1, UI ≥ 3:1) for every fg/bg pair listed.
  - Linear: —
- [ ] **UI-011** · M1 · Typography, spacing, radii, elevation and motion tokens, plus the embedded fonts
  - Files: `crates/scn-ui/src/theme/scale.rs`, `crates/scn-ui/src/theme/fonts.rs`
  - Depends: UI-010
  - Done when: Inter and JetBrains Mono load from embedded bytes, and a test window renders the full type scale.
  - Linear: —
- [ ] **UI-012** · M1 · Bridge tokens onto the gpui-kit theme, and switch theme at runtime
  - Files: `crates/scn-ui/src/theme/kit_bridge.rs`
  - Depends: UI-010, UI-011
  - Done when: switching between dark and light updates both gpui-component widgets and our own widgets, checked by a headless test that asserts the theme colours.
  - Linear: —
- [ ] **UI-013** · M1 · Central `ActionRegistry` and the default keymap
  - Files: `crates/scn-ui/src/actions.rs`, `crates/scn-ui/assets/keymap-default.json`
  - Depends: UI-003
  - Done when: actions register with an id, label, shortcut and context. A headless test dispatches a key binding and the handler runs.
  - Linear: —
- [ ] **UI-014** · M1 · String table (`t!` lookup) with an English table
  - Files: `crates/scn-ui/src/strings.rs`, `crates/scn-ui/assets/strings/en.toml`
  - Depends: UI-003
  - Done when: `t!("menu.file")` resolves, a missing key panics in debug and falls back to the key in release, and a test checks that the table has no unused keys.
  - Linear: —
- [ ] **UI-015** · M1 · Deck window shell with a custom title bar
  - Files: `crates/scn-ui/src/shell/window.rs`, `crates/scn-ui/src/shell/title_bar.rs`
  - Depends: UI-012, UI-013
  - Done when: a deck window opens on macOS (inset traffic lights) and on Linux (client-side decorations), showing the deck name and dirty dot.
  - Linear: —
- [ ] **UI-016** · M1 · Minimal dock: navigator stub, canvas and inspector stub
  - Files: `crates/scn-ui/src/shell/dock.rs`
  - Depends: UI-015
  - Done when: the three panels render, resize and collapse inside the deck window.
  - Linear: —
- [ ] **UI-017** · M1 · Canvas v0: slide frame, view transform and sprite drawing
  - Files: `crates/scn-ui/src/canvas/view.rs`, `crates/scn-ui/src/canvas/geometry.rs`, `crates/scn-ui/src/canvas/sprite_cache.rs`
  - Depends: UI-016, UI-002, RUN-020, DOC-004
  - Done when: opening a v0 deck shows its text and MathTex sprites at the positions from the model, the slide letterboxes at 16:9, and geometry has unit tests for converting Manim units to pixels.
  - Linear: —
- [ ] **UI-018** · M1 · Welcome window: open, new blank deck, and recent decks
  - Files: `crates/scn-ui/src/shell/welcome.rs`, `crates/scn-ui/src/shell/recents.rs`
  - Depends: UI-015, DOC-005, DOC-006
  - Done when: you can create, open and reopen a deck from the recents list, and recents persist across restarts.
  - Linear: —
- [ ] **UI-019** · M1 · Onboarding card and progress view for runtime install
  - Files: `crates/scn-ui/src/shell/onboarding.rs`
  - Depends: UI-018, RUN-014
  - Done when: on a machine with no runtime, the welcome window shows the card, streams progress from the RUN events, and enables "New deck" once install finishes.
  - Linear: —
- [ ] **UI-020** · M1 · Render-status indicator in the title bar
  - Files: `crates/scn-ui/src/shell/render_status.rs`
  - Depends: UI-015, RUN-020
  - Done when: the queue count and spinner reflect the worker pool, checked by a headless test with a fake event stream.
  - Linear: —

### M2

- [ ] **UI-030** · M2 · Slide navigator: virtualised thumbnail list with selection
  - Files: `crates/scn-ui/src/navigator/view.rs`, `crates/scn-ui/src/navigator/thumbs.rs`
  - Depends: UI-016, RUN-039
  - Done when: 300 slides scroll at 60 fps, clicking a slide selects it on the canvas, and thumbnails update after a render.
  - Linear: —
- [ ] **UI-031** · M2 · Navigator: reorder, multi-select, context menu and badges
  - Files: `crates/scn-ui/src/navigator/view.rs`, `crates/scn-ui/src/navigator/menu.rs`
  - Depends: UI-030, DOC-012
  - Done when: dragging emits a `MoveSlide` op that can be undone; duplicate, delete and skip emit ops; badges show for raw code, ejected and carry-over slides. A headless test checks the emitted ops.
  - Linear: —
- [ ] **UI-032** · M2 · Canvas selection model: click, shift, cmd, marquee and Tab cycling
  - Files: `crates/scn-ui/src/canvas/selection.rs`, `crates/scn-ui/src/canvas/hit_test.rs`
  - Depends: UI-017
  - Done when: unit tests cover hit testing (by z-order and bounding box) and every selection gesture.
  - Linear: —
- [ ] **UI-033** · M2 · Canvas handles: move, resize and rotate, committing ops
  - Files: `crates/scn-ui/src/canvas/handles.rs`, `crates/scn-ui/src/canvas/drag.rs`
  - Depends: UI-032, DOC-007
  - Done when: a drag previews at 60 fps and commits one op when released; ⇧ and ⌥ modifiers work; pure moves don't trigger a sprite re-render.
  - Linear: —
- [ ] **UI-034** · M2 · Snapping and smart guides
  - Files: `crates/scn-ui/src/canvas/snap.rs`, `crates/scn-ui/src/canvas/overlay.rs`
  - Depends: UI-033
  - Done when: property tests check snapping to edges, centres, equal spacing and the grid; guides draw with distance labels; ⌘ turns snapping off.
  - Linear: —
- [ ] **UI-035** · M2 · Align and distribute actions, Arrange menu and toolbar
  - Files: `crates/scn-ui/src/canvas/arrange.rs`, `crates/scn-ui/src/shell/toolbar.rs`
  - Depends: UI-033, UI-013
  - Done when: the 6 align and 2 distribute actions emit a single grouped op; unit tests cover the maths.
  - Linear: —
- [ ] **UI-036** · M2 · Zoom, pan, fit, rulers and safe area
  - Files: `crates/scn-ui/src/canvas/viewport.rs`, `crates/scn-ui/src/canvas/rulers.rs`
  - Depends: UI-017
  - Done when: pinch and scroll zoom between 10% and 800% around the cursor, fit works with `⌘0`, and rulers and the safe area can be toggled.
  - Linear: —
- [ ] **UI-037** · M2 · Render state for each object on the canvas (fresh, rendering, stale, error)
  - Files: `crates/scn-ui/src/canvas/render_badges.rs`
  - Depends: UI-017, RUN-038
  - Done when: the four states show correctly with a fake render service, and the error tooltip shows the worker's message.
  - Linear: —
- [ ] **UI-038** · M2 · Inline text editing and the LaTeX popover
  - Files: `crates/scn-ui/src/canvas/text_edit.rs`, `crates/scn-ui/src/canvas/tex_popover.rs`
  - Depends: UI-033, RUN-035
  - Done when: double-clicking text edits it in place and commits an op; the TeX popover shows a live preview sprite and reports TeX errors inline.
  - Linear: —
- [ ] **UI-039** · M2 · Generic inspector frame: tabs, mapping field type to widget, multi-select "Mixed"
  - Files: `crates/scn-ui/src/inspector/view.rs`, `crates/scn-ui/src/inspector/field_map.rs`
  - Depends: UI-016, DOC-017
  - Done when: selecting any registry object lists its fields grouped by the overrides; a unit test maps each registry type to the right widget kind.
  - Linear: —
- [ ] **UI-040** · M2 · Inspector widgets: toggle, number/slider (drag-scrub), text, enum, vector
  - Files: `crates/scn-ui/src/inspector/widgets/basic.rs`, `crates/scn-ui/src/inspector/widgets/vector.rs`
  - Depends: UI-039
  - Done when: every widget edits the model through ops and shows units; drag-scrub on the label works; a headless test edits a float field.
  - Linear: —
- [ ] **UI-041** · M2 · Inspector widgets: colour-token picker, object ref picker and list rows
  - Files: `crates/scn-ui/src/inspector/widgets/color.rs`, `crates/scn-ui/src/inspector/widgets/refs.rs`
  - Depends: UI-039, DOC-003
  - Done when: the colour picker offers custom OKLCH/hex, and the ref picker can pick an object on the canvas. Theme-token suggestions are added once DOC-033 lands (M5).
  - Linear: —
- [ ] **UI-042** · M2 · Asset library panel (images, videos, fonts)
  - Files: `crates/scn-ui/src/assets/library.rs`
  - Depends: UI-016, DOC-022
  - Done when: you can import an asset, drag it onto the canvas to create an object, see its usage count, and remove unused assets, all through ops.
  - Linear: —
- [ ] **UI-043** · M2 · Command palette (`⌘K`) over actions, slides and objects
  - Files: `crates/scn-ui/src/shell/palette.rs`
  - Depends: UI-013
  - Done when: fuzzy search runs actions; `#3` jumps to slide 3; a headless test runs an action from the palette.
  - Linear: —
- [ ] **UI-044** · M2 · Menus: native on macOS, title-bar hamburger on Linux
  - Files: `crates/scn-ui/src/shell/menus.rs`
  - Depends: UI-013
  - Done when: every menu item is an action, the menus enable and disable by context, and they match the keymap labels.
  - Linear: —
- [ ] **UI-045** · M2 · Settings window: generic sections from settings structs, TOML persistence
  - Files: `crates/scn-ui/src/settings/window.rs`, `crates/scn-ui/src/settings/store.rs`
  - Depends: UI-040
  - Done when: General and Appearance work end to end (changing the theme persists across restarts), and other crates can register sections.
  - Linear: —

### M3

- [ ] **UI-050** · M3 · Code editor panel: gpui-component editor with Python tree-sitter highlighting
  - Files: `crates/scn-ui/src/code/panel.rs`
  - Depends: UI-016, SYN-023
  - Done when: the panel shows the slide's code with highlighting, and edits are debounced by 300 ms and sent to the lifter.
  - Linear: —
- [ ] **UI-051** · M3 · Gutter sync markers and lifter diagnostics
  - Files: `crates/scn-ui/src/code/gutter.rs`, `crates/scn-ui/src/code/diagnostics.rs`
  - Depends: UI-050, SYN-016, SYN-018
  - Done when: visual, raw and error regions are tinted and diagnostics show on hover; a test with a fixed region map checks the markers.
  - Linear: —
- [ ] **UI-052** · M3 · Two-way cursor ↔ selection sync between the code editor and the canvas
  - Files: `crates/scn-ui/src/code/selection_sync.rs`
  - Depends: UI-051, UI-032
  - Done when: moving the caret into `eq1 = MathTex(...)` selects eq1, and selecting eq1 on the canvas reveals and highlights its lines.
  - Linear: —
- [ ] **UI-053** · M3 · Raw code region display on the canvas, and jump to code
  - Files: `crates/scn-ui/src/canvas/raw_region.rs`
  - Depends: UI-052, SYN-015
  - Done when: a raw region renders as a single sprite with a dashed hover outline, moves as a group, and double-clicking opens its lines.
  - Linear: —
- [ ] **UI-054** · M3 · Eject and re-lift UI: navigator action, banner in the code panel, confirmation
  - Files: `crates/scn-ui/src/code/eject.rs`
  - Depends: UI-050, UI-031, SYN-026
  - Done when: ejecting shows the banner and badge; re-lift is offered only when the whole slide lifts cleanly; both can be undone.
  - Linear: —
- [ ] **UI-055** · M3 · Code preset (`⌘3`): split editor and canvas
  - Files: `crates/scn-ui/src/shell/presets.rs`
  - Depends: UI-050
  - Done when: `⌘3` shows the editor and canvas side by side, and edits on either side update the other live.
  - Linear: —

### M4

- [ ] **UI-060** · M4 · Step strip: chips, add, reorder, rename, loop and auto-next flags
  - Files: `crates/scn-ui/src/timeline/steps.rs`
  - Depends: UI-016, DOC-028
  - Done when: every step operation emits an op and can be undone; a headless test reorders steps.
  - Linear: —
- [ ] **UI-061** · M4 · Mini timeline layout maths: groups, delay, duration and lag ratio to bars
  - Files: `crates/scn-ui/src/timeline/layout.rs`
  - Depends: UI-060
  - Done when: unit tests confirm the bar positions for nested parallel and sequential groups with lag ratio match the timing rules of Manim's `AnimationGroup`.
  - Linear: —
- [ ] **UI-062** · M4 · Timeline track view: drag to retime, resize duration, toggle group type
  - Files: `crates/scn-ui/src/timeline/tracks.rs`, `crates/scn-ui/src/timeline/drag.rs`
  - Depends: UI-061, DOC-028
  - Done when: dragging a bar commits a `SetTiming` op, it snaps to 0.1 s, and the parallel/sequential toggle updates the code.
  - Linear: —
- [ ] **UI-063** · M4 · Easing picker and cubic-bezier curve editor
  - Files: `crates/scn-ui/src/timeline/easing.rs`
  - Depends: UI-062, DOC-028
  - Done when: named Manim rate functions show as sampled curves, and a custom bezier can be edited and is saved as an op.
  - Linear: —
- [ ] **UI-064** · M4 · Animation inspector tab (from the animation registry)
  - Files: `crates/scn-ui/src/inspector/animation_tab.rs`
  - Depends: UI-039, UI-062, DOC-017
  - Done when: selecting an animation bar shows its parameters (target, `run_time`, `rate_func`, specific arguments) through the generic widgets.
  - Linear: —
- [ ] **UI-065** · M4 · Preview playback: scrub the playhead, play a step, play from here
  - Files: `crates/scn-ui/src/timeline/playhead.rs`, `crates/scn-ui/src/canvas/playback_layer.rs`
  - Depends: UI-062, RUN-056
  - Done when: scrubbing shows clip frames on the canvas within 50 ms, a stale clip shows "Rendering…", and Space plays or pauses.
  - Linear: —
- [ ] **UI-066** · M4 · Carry-over toggle and indicator in the navigator and Slide inspector
  - Files: `crates/scn-ui/src/inspector/slide_tab.rs`
  - Depends: UI-031, DOC-030
  - Done when: turning on "continue from previous" shows the chain badge and draws the inherited objects ghosted on the canvas.
  - Linear: —
- [ ] **UI-067** · M4 · Workspace presets (Design, Animate, Code, Review) and saved layouts
  - Files: `crates/scn-ui/src/shell/presets.rs`, `crates/scn-ui/src/shell/layout_store.rs`
  - Depends: UI-055, UI-060
  - Done when: `⌘1`–`⌘4` switch presets, each preset's layout persists in the config dir, and "Reset layout" works.
  - Linear: —

### M5

- [ ] **UI-070** · M5 · Component gallery window (`--gallery`) with token pages and stories
  - Files: `crates/scn-ui/src/gallery/mod.rs`, `crates/scn-ui/src/gallery/stories.rs`
  - Depends: UI-012
  - Done when: every custom component shows each state in both themes, and headless tests snapshot five key stories.
  - Linear: —
- [ ] **UI-071** · M5 · Visual polish pass: micro-animations (panel open, hover, selection) using motion tokens
  - Files: `crates/scn-ui/src/theme/motion.rs`
  - Depends: UI-070
  - Done when: the transitions use the motion tokens, reduced motion sets every duration to 0, and both of you sign off a review checklist.
  - Linear: —
- [ ] **UI-072** · M5 · Icon set: bundle Lucide plus the custom Manim glyphs
  - Files: `crates/scn-ui/src/theme/icons.rs`, `crates/scn-ui/assets/icons/README.md`
  - Depends: UI-003
  - Done when: an `Icon` enum covers every icon we use, the custom glyphs (MathTex, Axes, step, carry-over) match Lucide's style, and the licences are recorded.
  - Linear: —
- [ ] **UI-073** · M5 · Deck theme editor: palette, fonts, sizes and background
  - Files: `crates/scn-ui/src/theme_editor/view.rs`, `crates/scn-ui/src/theme_editor/palette.rs`
  - Depends: UI-041, DOC-032
  - Done when: editing a token updates the sprites live (batched re-render), contrast warnings show, and every change can be undone.
  - Linear: —
- [ ] **UI-074** · M5 · Theme editor: default animation style, LaTeX preamble, `.scntheme` import and export
  - Files: `crates/scn-ui/src/theme_editor/advanced.rs`
  - Depends: UI-073, DOC-035
  - Done when: export then import round-trips a theme, and the preamble change re-renders TeX objects.
  - Linear: —
- [ ] **UI-075** · M5 · Template gallery: grid, search, filters and hover preview
  - Files: `crates/scn-ui/src/templates/gallery.rs`
  - Depends: UI-018, UI-065, DOC-032
  - Done when: "New from template" creates a deck from any bundled template, and hovering plays the first step.
  - Linear: —
- [ ] **UI-076** · M5 · Design the 6–10 bundled starter templates
  - Files: `templates/README.md` (the `.scn` files themselves are generated assets)
  - Depends: UI-073, UI-075
  - Done when: every template renders without errors, passes contrast checks and is approved by both of you.
  - Linear: —
- [ ] **UI-077** · M5 · Plot editor: axes ranges and ticks, function rows, data paste
  - Files: `crates/scn-ui/src/editors/plot.rs`
  - Depends: UI-039, DOC-036, SYN-011
  - Done when: a plot of `sin(x)` with labelled axes can be built without touching code and renders correctly.
  - Linear: —
- [ ] **UI-078** · M5 · Code-block editor: source, language, style, highlighted lines
  - Files: `crates/scn-ui/src/editors/code_block.rs`
  - Depends: UI-039, DOC-036
  - Done when: editing the source re-renders the Manim `Code` sprite, and highlighted ranges show.
  - Linear: —
- [ ] **UI-079** · M5 · Insert menu and toolbar: shapes, text, TeX, image, video, plot, code
  - Files: `crates/scn-ui/src/shell/insert.rs`
  - Depends: UI-077, UI-078, UI-042
  - Done when: every insertable kind creates a default object at the centre of the view, and the action is undoable.
  - Linear: —

### M6

- [ ] **UI-085** · M6 · Trust badge in the deck window title bar
  - Files: `crates/scn-ui/src/shell/trust_badge.rs`
  - Depends: UI-015, PRE-030
  - Done when: the badge shows the trust state and opens the "Review & trust" dialog. The banner and dialog themselves are built in PRE-032.
  - Linear: —
- [ ] **UI-086** · M6 · Present entry points: title-bar button, Present menu, "present from current slide"
  - Files: `crates/scn-ui/src/shell/present_entry.rs`
  - Depends: UI-044, PRE-017
  - Done when: each entry point opens present mode at the right slide.
  - Linear: —

### M7

- [ ] **UI-090** · M7 · AI chat panel: message list, streaming text, composer
  - Files: `crates/scn-ui/src/ai/chat_panel.rs`, `crates/scn-ui/src/ai/composer.rs`
  - Depends: UI-016, AI-040
  - Done when: a fake agent stream renders token by token, Stop cancels it, and attachments (slide, selection, file) are added as chips.
  - Linear: —
- [ ] **UI-091** · M7 · Tool-call chips and the provider/model picker with token and cost counter
  - Files: `crates/scn-ui/src/ai/tool_chips.rs`, `crates/scn-ui/src/ai/model_picker.rs`
  - Depends: UI-090, AI-012
  - Done when: tool calls show as chips you can expand (arguments and result), and the picker lists the models of configured providers with live usage.
  - Linear: —
- [ ] **UI-092** · M7 · Change-summary card and review-mode proposal list
  - Files: `crates/scn-ui/src/ai/change_card.rs`
  - Depends: UI-090, AI-031
  - Done when: after a transaction the card lists the changes with jump links, "Undo all" reverts it in one step, and in review mode the per-change ✓/✗ applies only the selected changes.
  - Linear: —
- [ ] **UI-093** · M7 · Inline action popover (`⌘J`) on selection
  - Files: `crates/scn-ui/src/ai/inline_popover.rs`
  - Depends: UI-092, AI-050
  - Done when: the actions depend on the selection kind, the result streams into the change card, and Esc cancels.
  - Linear: —
- [ ] **UI-094** · M7 · AI settings section: providers, keys, sign-in buttons, agent detection, MCP endpoint toggle
  - Files: `crates/scn-ui/src/ai/settings.rs`
  - Depends: UI-045, AI-013, AI-021, AI-024, AI-063
  - Done when: you can add an API-key provider (saved to the keychain), sign in with ChatGPT, see the detected `claude` binary and ACP agents, and toggle the external endpoint.
  - Linear: —

### M9

- [ ] **UI-100** · M9 · Accessibility pass: AccessKit tree for canvas objects, F6 regions, focus rings
  - Files: `crates/scn-ui/src/a11y/canvas_nodes.rs`, `crates/scn-ui/src/a11y/regions.rs`
  - Depends: UI-032, UI-067
  - Done when: VoiceOver (macOS) and Orca (Linux) announce panel regions and canvas objects; the whole deck flow can be completed with the keyboard only.
  - Linear: —
- [ ] **UI-101** · M9 · Performance pass against the UI budgets
  - Files: `crates/scn-ui/benches/canvas.rs`
  - Depends: UI-065, UI-030
  - Done when: the benches show ≥ 60 fps with 200 objects, inspector updates under 16 ms, and cold start under 800 ms; results are recorded in this doc.
  - Linear: —
- [ ] **UI-102** · M9 · User keymap overrides and a keymap settings page
  - Files: `crates/scn-ui/src/settings/keymap.rs`
  - Depends: UI-045, UI-013
  - Done when: rebinding an action in settings writes `keymap.json` and takes effect immediately, and conflicts are flagged.
  - Linear: —
- [ ] **UI-103** · M9 · Welcome window "What's new" and first-run tour
  - Files: `crates/scn-ui/src/shell/whats_new.rs`
  - Depends: UI-018, UI-075
  - Done when: "What's new" shows after an update, the 4-step tour can be skipped and replayed from Help.
  - Linear: —

## Spike findings

_Fill in when UI-001 and UI-002 are done._
