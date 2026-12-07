# 02 · Document model

## Summary

This doc covers the canonical data behind every deck:

- the **scene model** (deck, slides, steps, objects)
- the **deck theme** data
- the **operation log** that every edit goes through
- the **Manim registry** that describes which classes and parameters exist
- the physical **`.scn` container**

The model lives in `scn-model`, the registry in `scn-registry` and the container in `scn-format`. None of these crates depend on UI, Python or rendering.

## Decisions

- **D-DOC-01 · The structured model is canonical; code is an equal editing surface** (D9). The model is the single source of truth that we persist. Slide code is produced from it by codegen and folded back into it by the lifter (see `03-code-sync.md`). Either surface can edit any slide.
- **D-DOC-02 · Two identities per object** (D13, D35). Each object has an immutable internal `ObjectId` (a ULID) and a user-facing `name` that must be a valid Python identifier and is unique within its slide. The name becomes the variable name in code. Renaming changes `name` and keeps `ObjectId`, so ops, source maps and a future CRDT always point at the same object.
- **D-DOC-03 · One shape for Manim objects, driven by the registry** (D17). A Manim object is stored as `{ class, args, kwargs }`, with values validated against the registry. We don't write one Rust struct per Manim class. New Manim classes therefore only need a registry update, not model code.
- **D-DOC-04 · Every edit is a typed op in one log** (D35, D26). GUI, code and AI edits all produce `Op`s. A transaction groups ops into one undo step. AI transactions also carry a summary. The log is journalled to disk for crash recovery.
- **D-DOC-05 · CRDT-ready, not CRDT now** (D35). Ops refer to stable IDs and never to positions in arrays: ordering uses fractional indices. Ops are small and close to commutative, so we could later replay them on automerge or yrs without changing the model's public API.
- **D-DOC-06 · The registry is generated, versioned and overridable** (D17). The Python worker introspects Manim CE with `inspect` and produces `registry-<manim-version>.json`. Hand-written overrides in `overrides.toml` add UI hints. Both are committed. Regenerating the registry is a scripted step done on every Manim upgrade.
- **D-DOC-07 · `.scn` is a zip container with JSON inside** (D7, D36). It holds a manifest, slide models, slide code, the theme, assets addressed by hash, and optional renders. Writing it is deterministic (sorted entries, fixed timestamps), so the same deck always produces the same bytes.
- **D-DOC-08 · Assets are content-addressed** (D36). Assets are stored as `assets/<sha256>.<ext>` and referenced by hash. Identical assets are stored once. Renders are embedded only for present-ready saves or when "include renders" is toggled on.
- **D-DOC-09 · The file format has an explicit version with forward migrations** (D7). `manifest.formatVersion` is an integer. Each step `vN → vN+1` is a pure function with snapshot tests. A newer file opened by an older app is opened read-only, with a warning.
- **D-DOC-10 · Styles reference theme tokens** (D23). Colours, fonts, sizes and animation defaults are either a token reference (`@accent`, `@font.heading`) or a literal. Changing the theme updates every object that uses tokens.
- **D-DOC-11 · Trust is not stored in the file** (D46). The `.scn` records `authorId` and a hash of its custom code. Trust decisions live in the user's local app data, keyed by deck ID plus that hash, so editing the code takes trust away again.

## Design

### Core types (`scn-model`)

```rust
pub struct Deck {
    pub id: DeckId,                 // ULID, stable across saves
    pub meta: DeckMeta,             // title, authors, created/modified, authorId
    pub theme: DeckTheme,           // see Theme section
    pub slides: OrderedMap<SlideId, Slide>, // fractional-index ordering
    pub assets: AssetTable,         // hash -> AssetMeta
    pub settings: DeckSettings,     // resolution, fps, aspect, manim/scenima versions
}

pub struct Slide {
    pub id: SlideId,
    pub name: Ident,                // Python class name, e.g. `Slide03Intro`
    pub mode: SlideMode,            // Model | Ejected { code: String }
    pub carry_over: bool,           // start from previous slide's end state (D18)
    pub background: Option<StyleValue<Background>>,
    pub objects: OrderedMap<ObjectId, Object>,   // z-order = order
    pub steps: OrderedMap<StepId, Step>,         // click steps (D19)
    pub notes: String,              // speaker notes (Markdown)
    pub code_layout: CodeLayout,    // user ordering/comments preserved by scn-sync
}

pub struct Object {
    pub id: ObjectId,
    pub name: Ident,
    pub kind: ObjectKind,
    pub transform: Transform,       // position (Manim units), scale, rotation, z-index
    pub style: Style,               // fill, stroke, opacity, font... each StyleValue<T>
    pub group: Option<ObjectId>,    // parent group (VGroup)
    pub initially_visible: bool,    // added before first step vs. introduced by an animation
}

pub enum ObjectKind {
    Mobject { class: ClassRef, args: Vec<Value>, kwargs: BTreeMap<String, Value> }, // Text, MathTex, Circle, Axes…
    Image   { asset: AssetHash },
    Video   { asset: AssetHash, loop_: bool, muted: bool },
    Plot    { axes: AxesSpec, series: Vec<PlotSeries> },       // M5
    Code    { language: String, source: String, theme: Option<String> }, // M5, Manim `Code`
    Group   { children: Vec<ObjectId> },
    Raw     { region: RawRegionId, bounds: Option<Rect> },     // see 03-code-sync.md
}

pub struct Step {
    pub id: StepId,
    pub label: Option<String>,
    pub items: Vec<AnimItem>,       // timeline entries for this click
    pub auto_next: bool,
    pub loop_: bool,                // loop this step until next click (manim-slides semantics)
}

pub struct AnimItem {
    pub id: AnimId,
    pub animation: ClassRef,        // Write, FadeIn, Transform, TransformMatchingTex…
    pub targets: Vec<ObjectId>,     // or (from, to) for transforms via kwargs
    pub kwargs: BTreeMap<String, Value>,
    pub start: f64,                 // seconds from step start (mini timeline)
    pub duration: f64,
    pub lag_ratio: Option<f64>,
    pub rate_func: Option<String>,  // easing name from registry
}

pub enum Value { Null, Bool(bool), Int(i64), Float(f64), Str(String),
                 Vec3([f64;3]), Color(ColorValue), Token(TokenRef),
                 ObjectRef(ObjectId), List(Vec<Value>), Expr(String) /* unevaluated, from lifter */ }
```

- **`Ident`** is a newtype that checks its value is a valid Python identifier, not a keyword, and not a name reserved by `scenima` or `manim`.
- **`OrderedMap`** is an `IndexMap` sorted by fractional-index keys. Moving an item rewrites one key and leaves the others alone (D-DOC-05).
- **`StyleValue<T>`** is `Literal(T)` or `Token(TokenRef)`.
- **`AnimItem.start` and `duration`** let codegen choose between a plain `self.play(a, b)`, an `AnimationGroup` with `lag_ratio`, and `Succession`. The mapping is defined in `03-code-sync.md`.

### Deck theme

```rust
pub struct DeckTheme {
    pub id: String, pub name: String, pub version: u32,
    pub palette: BTreeMap<String, Color>,    // bg, fg, accent, accent2, muted, …
    pub fonts: BTreeMap<String, FontRef>,    // heading, body, mono, math
    pub sizes: BTreeMap<String, f64>,        // title, h2, body, caption
    pub backgrounds: Vec<Background>,
    pub anim_defaults: AnimDefaults,         // default intro/outro animation, run_time, rate_func
    pub latex_preamble: String,
    pub layouts: Vec<LayoutPreset>,          // title, title+content, two-column… (placement presets, not masters)
}
```

A theme can be stored in its own `.scntheme` file (the same zip layout, holding only `theme.json` and fonts) so it can be shared. `scn-sync` turns the theme into `scenima.theme` constants plus `manim.cfg`.

### Operation log

```rust
pub enum Op {
    InsertSlide { id, at: FracIndex, slide: Slide }, DeleteSlide { id }, MoveSlide { id, to: FracIndex },
    SetSlideField { id, field: SlideField, value: Json },
    InsertObject { slide, id, at, object: Object }, DeleteObject { slide, id },
    MoveObject { slide, id, to: FracIndex }, RenameObject { slide, id, name: Ident },
    SetTransform { slide, id, transform: Transform }, SetStyle { slide, id, key, value: Option<StyleValue> },
    SetKwarg { slide, id, key, value: Option<Value> }, SetArgs { slide, id, args: Vec<Value> },
    InsertStep { .. }, DeleteStep { .. }, MoveStep { .. }, SetStepField { .. },
    InsertAnim { .. }, DeleteAnim { .. }, SetAnimField { .. },
    SetTheme { patch: ThemePatch }, AddAsset { hash, meta }, // assets are never deleted by ops; GC on save
    SetRawRegion { slide, region, code: String }, EjectSlide { id, code: String },
}

pub struct Transaction {
    pub id: TxId, pub origin: Origin,          // Gui | Code | Ai { agent, model } | Import | Migration
    pub ops: Vec<Op>, pub inverse: Vec<Op>,     // inverse computed when the transaction is applied
    pub summary: Option<String>,               // required for Origin::Ai (D26)
    pub timestamp: Timestamp,
}
```

- **Applying a transaction** checks every op against the current model and the registry. If any op fails, the whole transaction is rejected.
- **Undo** applies the transaction's `inverse`. **Redo** applies `ops` again. Typing and dragging are merged into one transaction when the ops have the same origin and target and arrive less than 500 ms apart.
- **Change subscribers**: `scn-sync`, `scn-render` and `scn-ui` are notified with `(TxId, &[Op])` so they can update only what changed.
- **Journal**: every committed transaction is appended to `<appdata>/journal/<deckId>.jsonl` and flushed with fsync. Autosave writes the full `.scn` to a temporary file and renames it over the original, every 30 s or on idle, then truncates the journal. On startup, if a journal is newer than its deck, the app offers to recover by replaying it.
- **Persisted history**: by default the last N=200 transactions are stored in `history.jsonl` inside the `.scn`, so undo keeps working after the file is reopened. This can be turned off for files you share.

### Registry (`scn-registry`)

Generated JSON (`crates/scn-registry/data/registry-<manim>.json`):

```json
{ "manimVersion": "0.22.1", "generatedAt": "…", "classes": {
  "MathTex": { "kind": "mobject", "bases": ["SingleStringMathTex","…"], "module": "manim.mobject.text.tex_mobject",
    "params": [ { "name": "tex_strings", "kind": "var_positional", "type": "str", "default": null },
                { "name": "arg_separator", "kind": "keyword", "type": "str", "default": " " }, … ],
    "doc": "first paragraph of the docstring" },
  "Write": { "kind": "animation", "params": [ … ] } },
  "rateFuncs": ["linear","smooth","there_and_back", …], "colors": { "BLUE": "#58C4DD", … }, "constants": { "UP": [0,1,0], … } }
```

- **Generation**: a worker RPC method `registry.introspect` walks `manim.__all__` and uses `inspect.signature`, type hints and the class hierarchy to produce the JSON. Run it with `scenima registry generate`.
- **Type mapping** (Python hint → registry type): `str`, `float`, `int`, `bool`, `Vector3D`/`Point3D`, `ParsableManimColor`, `Mobject` (an object reference), `Callable` (rate functions only), `Sequence[T]`, `Literal[…]` (an enum). Any hint we can't map becomes `unknown`. Those parameters can still be edited, but only as code expressions (`Value::Expr`).
- **Overrides** in `crates/scn-registry/data/overrides.toml` hold everything the introspection can't infer: UI hints, groups, inspector order and which classes are hidden.

  ```toml
  [MathTex]
  category = "Text & Math"; icon = "sigma"; primary = ["tex_strings", "color", "font_size"]
  [MathTex.params.font_size] widget = "slider"; min = 8; max = 144
  [Circle] category = "Shapes"
  [hidden] classes = ["Mobject", "VMobject", "OpenGLMobject"]
  ```
- **Loading**: the registry is embedded at compile time with `include_str!`. The registry for the user's installed Manim version is used, falling back to the closest older one. If the deck's `settings.manimVersion` differs from the user's, a banner explains the mismatch.

### `.scn` container (`scn-format`)

```
deck.scn (zip, deflate; renders stored uncompressed)
├── manifest.json        # formatVersion, deckId, appVersion, manimVersion, scenimaPyVersion,
│                        # presentReady, includesRenders, authorId, customCodeHash, slideOrder
├── deck.json            # DeckMeta + DeckSettings
├── theme/theme.json     # DeckTheme
├── theme/fonts/<hash>.ttf
├── slides/<slideId>.json   # Slide model (objects, steps, notes, code_layout)
├── slides/<slideId>.py     # generated or ejected code; for model-mode slides it is regenerated on open (verified: hash matches)
├── assets/<sha256>.<ext>   # images, videos, fonts
├── renders/<slideId>/<stepId>.mp4 (+ .rev.mp4, poster .png)   # only when presentReady/includesRenders
├── renders/index.json      # render hashes for cache validation
└── history.jsonl           # optional persisted undo history
```

- **Reading** checks the zip with these limits: no `..` paths, at most 4 GB uncompressed, at most 100k entries. It checks `formatVersion`, runs migrations, verifies asset hashes, and returns the `Deck` plus warnings.
- **Writing** builds the archive in memory or a temporary file with entries sorted and a fixed mtime, then renames it into place atomically. Assets no longer referenced by any object are garbage-collected at this point.
- **`.py` files** are stored so the deck can be read and diffed without Scenima, and so that ejected slides have their code. If a model-mode slide's `.py` was edited outside Scenima (its hash no longer matches what the model would generate), the file is lifted on open (`03-code-sync.md`).
- **Present-ready** means `renders/` covers every step of every slide, with matching render hashes. `scn-render` and `PRE` decide when to build it.
- **Unpacked/folder mode** (D7 mentioned a git-friendly variant) is not in v1. The layout above unzips into a readable folder, so `scenima unpack`/`pack` CLI commands are cheap to add later.

### Validation

`scn-model::validate(&Deck, &Registry) -> Vec<Diagnostic>` checks:

- names are unique per slide and none is reserved
- object references inside kwargs and animations resolve
- every asset hash is in the asset table
- every step animation targets an object that exists, or is introduced earlier in the slide
- `carry_over` is not set on the first slide
- kwargs match the registry types

Ops are validated before they are applied. Full validation runs on load and before export.

### Edge cases

- **Deleting an object that animations target**: the same transaction also deletes or edits those `AnimItem`s. The summary lists them.
- **Carry-over chains**: if slide N carries over from N-1, which carries over from N-2, they form a render dependency chain (see `RUN`). Deleting slide N-1 asks whether to turn off N's carry-over or link it to N-2.
- **Unknown classes in a file** (made with a newer registry): they are kept as `Mobject` with `ClassRef::Unknown(name)` and are read-only on the canvas until the registry catches up.
- **Large assets**: anything over 200 MB triggers a warning. Videos are never re-encoded on import.

## Open questions

- **OQ-DOC-1**: Store `history.jsonl` by default, or only when the user opts in? It affects file size and privacy, because old content stays in the file. *Blocks M2.*
- **OQ-DOC-2**: Should slide-level `Transform` units be Manim units or pixels? Our draft is Manim units, with pixel conversion only in the UI. *Blocks M1.*
- **OQ-DOC-3**: Font licensing when fonts are embedded in shared decks: warn on non-embeddable fonts? *Blocks M5.*
- **OQ-DOC-4**: Folder (unpacked) mode for git users: post-v1 or M9? *Blocks M9.*

## Tasks

### M0

- [ ] ~~**DOC-001** · M0 · Stub `scn-model`, `scn-registry` and `scn-format` crates, with workspace wiring and crate docs~~ (Struck: duplicate of ARC-003, ARC-004 and ARC-005.)
  - Files: `crates/scn-model/src/lib.rs`, `crates/scn-registry/src/lib.rs`, `crates/scn-format/src/lib.rs`
  - Depends: ARC-001
  - Done when: `cargo build -p scn-model -p scn-registry -p scn-format` passes, and each crate has a top-of-file doc comment linking to this file.
  - Linear: —

### M1

- [ ] **DOC-002** · M1 · ID types (`DeckId`, `SlideId`, `ObjectId`, `StepId`, `AnimId`), the `Ident` newtype, and fractional index
  - Files: `crates/scn-model/src/ids.rs`, `crates/scn-model/src/ident.rs`, `crates/scn-model/src/frac_index.rs`
  - Depends: ARC-004
  - Done when: unit tests cover ULID round-trip through serde, `Ident` rejecting keywords and invalid or reserved names, and fractional indices always producing a key between two neighbours (property test).
  - Linear: —
- [ ] **DOC-003** · M1 · `Value`, `Transform` and `Style` (literal values only for now) with serde
  - Files: `crates/scn-model/src/value.rs`, `crates/scn-model/src/transform.rs`, `crates/scn-model/src/style.rs`
  - Depends: DOC-002
  - Done when: JSON snapshot tests (insta) pin down the serialized form of every `Value` variant, and of `Transform` and `Style`.
  - Linear: —
- [ ] **DOC-004** · M1 · Model v0: `Deck`, `Slide` and `Object` with the kinds `Mobject` (Text, MathTex) and `Group`
  - Files: `crates/scn-model/src/deck.rs`, `crates/scn-model/src/slide.rs`, `crates/scn-model/src/object.rs`
  - Depends: DOC-003
  - Done when: a test builds a one-slide deck containing a `Text` title and a `MathTex` equation, serializes it, deserializes it, and gets an identical value.
  - Linear: —
- [ ] **DOC-005** · M1 · `.scn` v0 writer: manifest, `deck.json`, `slides/*.json`, deterministic zip
  - Files: `crates/scn-format/src/manifest.rs`, `crates/scn-format/src/write.rs`
  - Depends: DOC-004
  - Done when: writing the same deck twice produces byte-identical files (test), and `unzip -l` shows the layout described in Design.
  - Linear: —
- [ ] **DOC-006** · M1 · `.scn` v0 reader with safety limits and a format-version check
  - Files: `crates/scn-format/src/read.rs`, `crates/scn-format/src/limits.rs`
  - Depends: DOC-005
  - Done when: write→read round-trips. Fixture tests reject zip-slip paths, oversized archives and unknown future versions (read-only flag set).
  - Linear: —
- [ ] **DOC-007** · M1 · Minimal `Op` set (insert/delete object, set transform, set kwarg) and `Document::apply` without undo
  - Files: `crates/scn-model/src/op.rs`, `crates/scn-model/src/document.rs`
  - Depends: DOC-004
  - Done when: tests apply each op to a v0 deck and check the result. An invalid op (unknown ID) returns an error and leaves the deck unchanged.
  - Linear: —
- [ ] **DOC-008** · M1 · `scenima` CLI: `scenima new <file.scn>` creates a sample deck (title + equation)
  - Files: `crates/scenima/src/cli/new.rs`
  - Depends: DOC-006, ARC-018
  - Done when: `scenima new demo.scn` creates a file that the reader opens without warnings.
  - Linear: —

### M2

- [ ] **DOC-009** · M2 · Transactions: grouping, inverse computation, `Origin`
  - Files: `crates/scn-model/src/transaction.rs`, `crates/scn-model/src/document.rs`
  - Depends: DOC-007
  - Done when: a property test applies random op sequences and then their inverses, and gets back the original deck.
  - Linear: —
- [ ] **DOC-010** · M2 · Undo/redo stack, plus merging of continuous drags and typing
  - Files: `crates/scn-model/src/history.rs`
  - Depends: DOC-009
  - Done when: tests show that 50 drag ops under 500 ms apart undo as one step, and that redo after undo restores the exact state.
  - Linear: —
- [ ] **DOC-011** · M2 · Change subscription API (`subscribe(|tx, ops|)`)
  - Files: `crates/scn-model/src/events.rs`, `crates/scn-model/src/document.rs`
  - Depends: DOC-009
  - Done when: a test subscriber receives every committed transaction in order, and rejected transactions are never delivered.
  - Linear: —
- [ ] **DOC-012** · M2 · Complete the op set: slides (insert/delete/move/fields), rename, move object, style, args, raw region, eject
  - Files: `crates/scn-model/src/op.rs`, `crates/scn-model/src/apply.rs`
  - Depends: DOC-009
  - Done when: every `Op` variant has an apply test and an inverse test.
  - Linear: —
- [ ] **DOC-013** · M2 · Crash-recovery journal: append and fsync per transaction, replay on startup
  - Files: `crates/scn-model/src/journal.rs`
  - Depends: DOC-011
  - Done when: a test writes 10 transactions, simulates a crash (drops the document without saving), replays the journal and gets the same deck.
  - Linear: —
- [ ] **DOC-014** · M2 · Autosave: atomic write of temp file then rename, every 30 s or on idle; truncate the journal afterwards
  - Files: `crates/scn-format/src/autosave.rs`
  - Depends: DOC-013, DOC-006
  - Done when: a test triggers autosave and confirms the file opens and the journal is empty. Killing the process mid-write leaves the old file intact (temp file never renamed).
  - Linear: —
- [ ] **DOC-015** · M2 · Persisted history (`history.jsonl`, last N transactions) behind a setting
  - Files: `crates/scn-format/src/history.rs`
  - Depends: DOC-010, DOC-006
  - Done when: save, reopen and undo restores the previous state. With the setting off, no `history.jsonl` is written.
  - Linear: —
- [ ] **DOC-016** · M2 · Worker RPC `registry.introspect`: walks `manim.__all__` and emits classes, params, types, rate functions, colours and constants
  - Files: `python/scenima/introspect.py`, `python/scenima/worker.py`
  - Depends: RUN-017
  - Done when: `pytest` checks that `MathTex`, `Circle`, `Write` and `Transform` appear with correct parameter kinds, and that the output validates against the JSON schema.
  - Linear: —
- [ ] **DOC-017** · M2 · Registry JSON schema and Rust types, plus `include_str!` loading
  - Files: `crates/scn-registry/src/types.rs`, `crates/scn-registry/src/load.rs`, `crates/scn-registry/data/registry.schema.json`
  - Depends: ARC-004
  - Done when: the committed `registry-0.22.1.json` loads, and lookups `class("MathTex")` and `param("MathTex","font_size")` work in tests.
  - Linear: —
- [ ] **DOC-018** · M2 · `scenima registry generate` CLI command; commit the first generated registry
  - Files: `crates/scenima/src/cli/registry.rs`
  - Depends: DOC-016, DOC-017
  - Done when: running the command against the managed runtime writes `crates/scn-registry/data/registry-<ver>.json` (generated, exempt from the file count), and CI checks that it is up to date.
  - Linear: —
- [ ] **DOC-019** · M2 · `overrides.toml` format, merge logic, and the first overrides for core classes (Text, MathTex, Tex, shapes, Arrow, NumberPlane)
  - Files: `crates/scn-registry/src/overrides.rs`, `crates/scn-registry/data/overrides.toml`
  - Depends: DOC-017
  - Done when: the merged view exposes widget hints, categories and the hidden list. A test fails if an override names a parameter that doesn't exist in the registry.
  - Linear: —
- [ ] **DOC-020** · M2 · Version selection: pick the registry for the installed Manim version, fall back to the closest older one, report a mismatch diagnostic
  - Files: `crates/scn-registry/src/select.rs`
  - Depends: DOC-017
  - Done when: tests cover an exact match, an older fallback, and a newer-deck warning.
  - Linear: —
- [ ] **DOC-021** · M2 · `validate(&Deck, &Registry)` with diagnostics (names, references, kwarg types)
  - Files: `crates/scn-model/src/validate.rs`
  - Depends: DOC-012, DOC-017
  - Done when: one fixture deck per rule produces exactly the expected diagnostic.
  - Linear: —
- [ ] **DOC-022** · M2 · Asset table and `Image`/`Video` object kinds; content-addressed import (sha256)
  - Files: `crates/scn-model/src/asset.rs`, `crates/scn-model/src/object.rs`
  - Depends: DOC-012
  - Done when: importing the same PNG twice creates one asset, and the object kinds serialize as snapshotted.
  - Linear: —
- [ ] **DOC-023** · M2 · Read and write `assets/` in `.scn`, with hash verification and garbage collection of unreferenced assets on save
  - Files: `crates/scn-format/src/assets.rs`, `crates/scn-format/src/write.rs`
  - Depends: DOC-022, DOC-006
  - Done when: a round-trip keeps referenced assets, drops unreferenced ones, and a corrupted asset produces a load warning.
  - Linear: —
- [ ] **DOC-024** · M2 · Migration framework (`vN → vN+1` functions) plus a no-op v0→v1 with snapshot tests
  - Files: `crates/scn-format/src/migrate.rs`
  - Depends: DOC-006
  - Done when: a v0 fixture loads through the migration chain, and the migrated JSON matches its snapshot.
  - Linear: —

### M3

- [ ] **DOC-025** · M3 · `Raw` object kind plus `RawRegionId`, and `SlideMode::Ejected`, with apply/inverse support
  - Files: `crates/scn-model/src/object.rs`, `crates/scn-model/src/slide.rs`
  - Depends: DOC-012
  - Done when: a deck with a raw region and an ejected slide round-trips through `.scn`, and its ops undo correctly.
  - Linear: —
- [ ] **DOC-026** · M3 · Store `slides/<id>.py` in `.scn`, and detect code edited outside Scenima (hash mismatch → needs lift)
  - Files: `crates/scn-format/src/code_files.rs`
  - Depends: DOC-025, SYN-005
  - Done when: editing the `.py` inside the zip by hand sets the `needs_lift` flag on load (test).
  - Linear: —
- [ ] **DOC-027** · M3 · `CodeLayout` model (statement order, comments and blank-line anchors that scn-sync preserves)
  - Files: `crates/scn-model/src/code_layout.rs`
  - Depends: DOC-025
  - Done when: the type serializes, and a slide with comments keeps them across save and load (snapshot).
  - Linear: —

### M4

- [ ] **DOC-028** · M4 · `Step` and `AnimItem` model with ops (insert/delete/move/set field)
  - Files: `crates/scn-model/src/step.rs`, `crates/scn-model/src/op.rs`, `crates/scn-model/src/apply.rs`
  - Depends: DOC-012
  - Done when: steps and animations round-trip, and every new op has an apply test and an inverse test.
  - Linear: —
- [ ] **DOC-029** · M4 · Animation validation: targets exist or are introduced earlier, transform pairs are valid, rate function names come from the registry
  - Files: `crates/scn-model/src/validate.rs`
  - Depends: DOC-028, DOC-021
  - Done when: fixtures cover each rule.
  - Linear: —
- [ ] **DOC-030** · M4 · Carry-over link: `Slide.carry_over`, chain resolution (`end_state_source(slide)`), and a delete-slide policy hook
  - Files: `crates/scn-model/src/carry_over.rs`
  - Depends: DOC-028
  - Done when: tests resolve chains A→B→C, reject carry-over on the first slide, and deleting B offers both resolutions.
  - Linear: —
- [ ] **DOC-031** · M4 · Deleting an object cascades to its animation items inside the same transaction
  - Files: `crates/scn-model/src/apply.rs`
  - Depends: DOC-028
  - Done when: deleting a target also removes its animation items, and undo restores both.
  - Linear: —

### M5

- [ ] **DOC-032** · M5 · `DeckTheme` model (palette, fonts, sizes, backgrounds, animation defaults, LaTeX preamble, layout presets)
  - Files: `crates/scn-model/src/theme.rs`
  - Depends: DOC-004
  - Done when: the default theme serializes as snapshotted.
  - Linear: —
- [ ] **DOC-033** · M5 · Token references in styles (`StyleValue::Token`) plus resolution against the theme
  - Files: `crates/scn-model/src/style.rs`, `crates/scn-model/src/theme.rs`
  - Depends: DOC-032
  - Done when: `resolve(style, theme)` returns literals, changing the theme changes the resolved values, and a missing token produces a diagnostic.
  - Linear: —
- [ ] **DOC-034** · M5 · `SetTheme` op with a patch, and theme fonts stored in `theme/fonts/`
  - Files: `crates/scn-model/src/op.rs`, `crates/scn-format/src/theme_io.rs`
  - Depends: DOC-033, DOC-023
  - Done when: a theme change undoes in one step, and fonts round-trip through `.scn`.
  - Linear: —
- [ ] **DOC-035** · M5 · `.scntheme` file: export and import a theme on its own
  - Files: `crates/scn-format/src/theme_file.rs`
  - Depends: DOC-034
  - Done when: export from deck A, import into deck B and the token values are equal (test).
  - Linear: —
- [ ] **DOC-036** · M5 · `Plot` and `Code` object kinds (axes spec, series, language and source)
  - Files: `crates/scn-model/src/object.rs`, `crates/scn-model/src/plot.rs`
  - Depends: DOC-012
  - Done when: both kinds round-trip and validate. Plot series support function expressions and inline data.
  - Linear: —
- [ ] **DOC-037** · M5 · Overrides for the M5 content classes (Axes, NumberPlane, FunctionGraph, BarChart, Code, ImageMobject)
  - Files: `crates/scn-registry/data/overrides.toml`
  - Depends: DOC-019
  - Done when: the inspector categories for these classes show up in the merged registry test.
  - Linear: —

### M6

- [ ] **DOC-038** · M6 · Present-ready manifest flags, a `renders/` layout and index, and a `RenderSet` read/write API
  - Files: `crates/scn-format/src/renders.rs`, `crates/scn-format/src/manifest.rs`
  - Depends: DOC-006, RUN-021
  - Done when: a deck with renders round-trips. `is_present_ready()` is true only when every step has a clip whose hash matches.
  - Linear: —
- [ ] **DOC-039** · M6 · Read a present-ready deck without Python (renders + model only; no codegen or runtime needed)
  - Files: `crates/scn-format/src/read.rs`
  - Depends: DOC-038
  - Done when: a test with the runtime crate absent from the dependency graph (feature `viewer-only`) opens a present-ready fixture.
  - Linear: —
- [ ] **DOC-040** · M6 · Trust metadata: `authorId`, `customCodeHash` in the manifest; local trust store keyed by deckId+hash
  - Files: `crates/scn-format/src/trust.rs`
  - Depends: DOC-038
  - Done when: editing custom code changes the hash, so the deck is untrusted again. Your own `authorId` gives automatic trust (tests).
  - Linear: —
- [ ] **DOC-046** · M6 · Rehearsal timings in deck metadata (per slide and per step, last run plus best run)
  - Files: `crates/scn-model/src/deck.rs`, `crates/scn-format/src/manifest.rs`
  - Depends: DOC-004, DOC-024
  - Done when: timings round-trip through `.scn` and are optional (older decks without timings still load), with a snapshot test.
  - Linear: —

### M7

- [ ] **DOC-041** · M7 · `Origin::Ai { agent, model }` with a required summary, plus a typed change list for the summary card
  - Files: `crates/scn-model/src/transaction.rs`, `crates/scn-model/src/change_summary.rs`
  - Depends: DOC-010
  - Done when: an AI transaction without a summary is rejected. `change_summary(tx)` lists slides and objects added, changed and removed (snapshot).
  - Linear: —
- [ ] **DOC-042** · M7 · Proposal mode: stage a transaction without committing it, then accept or reject each op group
  - Files: `crates/scn-model/src/proposal.rs`
  - Depends: DOC-041
  - Done when: accepting a subset applies only those ops, and rejecting everything leaves the deck untouched (tests).
  - Linear: —
- [ ] **DOC-043** · M7 · JSON schema for the model and ops, exported for MCP tool definitions
  - Files: `crates/scn-model/src/schema.rs`
  - Depends: DOC-012, DOC-028
  - Done when: `scenima schema dump` writes the JSON schemas (generated), and a test validates sample ops against them.
  - Linear: —

### M9

- [ ] **DOC-044** · M9 · Fuzz tests for the `.scn` reader and the op application (cargo-fuzz targets)
  - Files: `fuzz/fuzz_targets/scn_read.rs`, `fuzz/fuzz_targets/apply_ops.rs`
  - Depends: DOC-024, DOC-012
  - Done when: both targets run 10 minutes in CI nightly without a panic.
  - Linear: —
- [ ] **DOC-045** · M9 · Freeze `.scn` format v1: write the format spec page and lock the snapshot fixtures
  - Files: `docs/dev/02-document-model.md`, `crates/scn-format/tests/fixtures/README.md`
  - Depends: DOC-024
  - Done when: the format version is 1, fixtures for every object kind are committed, and the spec matches the code (reviewed).
  - Linear: —
