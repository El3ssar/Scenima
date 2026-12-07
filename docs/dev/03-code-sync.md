# 03 · Code sync

## Summary

Every model-mode slide can be edited from either the canvas or the code. Both edit the same slide, and the two stay in sync. `scn-sync` owns four pieces:

- **Codegen** turns the model into idiomatic Manim CE code that uses the `scenima` helper.
- **The lifter** parses Python with tree-sitter and turns it back into model ops.
- **The patcher** turns model ops into *minimal* text edits that keep the user's formatting.
- **Raw code regions** keep any code the lifter doesn't understand, exactly as written.

The model is canonical (D9). The code is an equal editing surface, never a read-only view.

```mermaid
flowchart LR
  GUI[Canvas / inspector / AI] -- ops --> M[(Model + op log)]
  M -- ops --> P[Patcher] -- minimal text edits --> B[Code buffer]
  B -- debounced 300 ms --> L[Lifter: tree-sitter → eval → classify] -- diff → ops (Origin::Code) --> M
  M -- full slide --> G[Codegen] -- new/ejected/reset slide --> B
  B --> W[Python worker renders]
```

## Decisions

- **D-SYN-01 · Generated code is plain Manim CE plus a small `scenima` helper** (D13). It starts with `from manim import *` and `from scenima import *`. Each slide is `class <Name>(Slide)`, `self.pause()` marks a step boundary, and theme tokens are written as `theme.color.accent`. Variable names are the objects' `name`s. The file runs outside Scenima once `scenima` is installed with pip.
- **D-SYN-02 · Unrecognised code becomes a raw code region** (D14). Unrecognised statements, or a contiguous run of them, are kept byte for byte. They appear as an opaque `Raw` object, and the names they assign are exported so the rest of the slide can still animate them. The lifter never rewrites or drops text.
- **D-SYN-03 · The patcher makes minimal edits, not regenerations** (D15). A GUI or AI op changes only the text spans its source map points to. Comments, blank lines, statement order and formatting stay untouched. Codegen writes a whole slide only when the slide is created, reset, or the patcher's fallback kicks in.
- **D-SYN-04 · The lifter runs in Rust on tree-sitter** (D16). It uses `tree-sitter` + `tree-sitter-python` with incremental parsing. Errors are isolated to the statement they occur in, so half-typed code never wipes the model. Literals, constants, vector arithmetic and token references are evaluated in Rust. Anything else stays as `Value::Expr`.
- **D-SYN-05 · Lifting is diff-based** (D35). The lifter builds a candidate slide and diffs it against the current one. Only the differences become ops (`Origin::Code`). Renames are detected so `ObjectId`s stay stable.
- **D-SYN-06 · A patch is checked by lifting it again.** After every patch, `lift(patched_code)` must equal the model after the op. If it doesn't, the affected statement is regenerated from the model, the fix is logged, and a bug report is filed in debug builds.
- **D-SYN-07 · Eject is per slide** (D9). Ejecting switches a slide to `SlideMode::Ejected`, where the code is the only truth and the canvas offers move and scale through offset statements. "Un-eject" tries a full lift and only switches back when the lift produces no raw regions, or the user accepts the ones it produces.

## Design

### Generated code shape

```python
from manim import *
from scenima import *


class Slide03Intro(Slide):
    continues_from = "Slide02Setup"   # only when carry_over (M4)

    def construct(self):
        title = Text("Factoring", font=theme.font.heading, font_size=theme.size.title).to_edge(UP)
        eq1 = MathTex(r"x^2 - 1", color=theme.color.accent)
        eq2 = MathTex(r"(x - 1)(x + 1)").move_to(eq1)
        self.add(title)

        # step 1
        self.play(Write(eq1), run_time=1.5)
        self.pause()

        # step 2
        self.play(TransformMatchingTex(eq1, eq2))
```

Formatting rules (deterministic):

- 4-space indent, double quotes, and raw strings for TeX.
- Floats use the shortest representation that round-trips.
- Calls wrap one argument per line when a line would pass 88 columns.
- One blank line between sections: objects, then `self.add`, then one block per step.
- `# step N` comments are emitted by codegen but are optional when lifting: only `self.pause()` delimits steps.

### Supported subset (lifted into the model)

| Code pattern | Model |
|---|---|
| `from manim import *`, `from scenima import *` (header) | implicit; other imports → module raw region |
| `class N(Slide):` with `construct(self)` | `Slide { name: N }`; extra methods → raw region |
| `continues_from = "M"` class attribute | `carry_over = true` (validated against previous slide) |
| `x = Ctor(args, kw=…)` where `Ctor` ∈ registry mobjects | `Object { name: x, kind: Mobject{…} }` |
| `.move_to(v)`, `.shift(v)`, `.scale(s)`, `.rotate(a)`, `.set_z_index(z)` chained or as statements | `Transform` |
| `.set_color(c)`, `.set_opacity(o)`, `.set_fill(…)`, `.set_stroke(…)` | `Style` |
| `.next_to(o, dir, buff=)`, `.to_edge(d)`, `.to_corner(d)`, `.align_to(o, d)`, `.arrange(…)` | kept as a relative-placement chain in `Transform.relative`; dragging the object on the canvas replaces it with `.move_to(…)` |
| `g = VGroup(a, b, …)` | `Group` object |
| `ImageMobject(asset("…"))`, `Code(…)`, `Axes(…)` + `axes.plot(lambda x: …)` | `Image`, `Code`, `Plot` (M5) |
| `self.add(a, b)` | `initially_visible = true` |
| `self.play(A(t, …), B(…), run_time=, rate_func=, lag_ratio=)` | one play block in the current step |
| `self.play(AnimationGroup(…, lag_ratio=r))`, `LaggedStart`, `Succession` | animation items with computed `start` values |
| `self.wait(t)` | a gap: later items get `start += t` |
| `self.pause(loop=…, auto_next=…)` | step boundary plus step flags |
| anything else | a raw code region |

**Expression evaluator** (`lift/eval.rs`). It handles:

- int, float, str and r-str literals
- lists and tuples
- `np.array([...])`
- the registry constants (`UP`, `UL`, `ORIGIN`, `PI`, `DEGREES` and so on)
- colour constants and hex strings
- `theme.<group>.<token>` (gives `Value::Token`)
- the operators `+ - * /` and unary `-` on scalars and 3-vectors, plus `a*DEGREES`
- references to other objects' names (gives `Value::ObjectRef`)

Anything else becomes `Value::Expr(source_text)`. The value is kept and stays editable as code, but it's opaque to the canvas.

### Mapping steps to animation code (M4)

A step is a list of **play blocks**: its `AnimItem`s grouped by `start` time.

- Items that all start at the same time are emitted as a single `self.play(a, b, …)`. Each item's `duration` becomes that animation's own `run_time`.
- A run of items with evenly staggered starts and equal durations is emitted as `LaggedStart(…, lag_ratio=r)`.
- Arbitrary offsets are emitted as `AnimationGroup(Succession(Wait(d), anim), …)`.
- A gap with no animations is emitted as `self.wait(t)`.

The lifter reverses this mapping exactly, which the property tests check (SYN-036).

### Source map

```rust
pub struct SourceMap { pub stmts: Vec<StmtMap> }
pub struct StmtMap {
    pub span: Range<usize>, pub kind: StmtKind,          // ObjectDef | Add | Play | Wait | Pause | Raw | Header | ClassAttr
    pub object: Option<ObjectId>, pub step: Option<StepId>, pub anim: Vec<AnimId>,
    pub fields: Vec<(FieldPath, Range<usize>)>,          // e.g. kwargs.font_size → span of `48`
    pub call_args_end: Option<usize>,                    // insertion point for new kwargs
}
```

Both codegen and the lifter produce a source map, and the patcher consumes it. Whenever the buffer changes, spans are shifted using the edit deltas, so the map never has to be rebuilt from scratch.

### Patcher rules

| Op | Text edit |
|---|---|
| `SetKwarg` with an existing kwarg | replace the value span |
| `SetKwarg` with a new kwarg | insert `, key=value` at `call_args_end`, matching the call's single-line or wrapped style |
| `SetKwarg` with `None` | delete the kwarg, including its comma |
| `SetTransform` | edit the existing `.move_to/.shift/.scale/.rotate` arguments, or append `.move_to(…)`; a relative chain becomes `.move_to` |
| `InsertObject` | insert a new assignment after the last object definition, plus `self.add` if it is initially visible |
| `DeleteObject` | remove its statements and the references to it (in `self.add`, and in animations through the DOC cascade) |
| `RenameObject` | rename every identifier node that refers to it in the slide; strings and comments are left alone |
| step and animation ops (M4) | rewrite only the affected play block's statement |

### Sync engine

- **Code → model**: an editor change triggers an incremental tree-sitter re-parse, and the lift is debounced to 300 ms. Statements that contain `ERROR` or `MISSING` nodes keep their last good lift and show an inline diagnostic. The rest of the slide is diffed and turned into ops with `Origin::Code`, committed as one transaction per debounce window.
- **Model → code**: the patcher applies text edits for every committed op whose origin isn't `Code`. Edits are applied as editor operations, so the cursor and selection stay put and code undo stays coherent.
- **Loop prevention**: ops with `Origin::Code` never trigger patches. Buffer edits made by the patcher are tagged so the next lift ignores them; with the verify invariant, that lift would produce no ops anyway.
- **Conflicts**: if a GUI or AI op targets a statement the user is editing that doesn't currently parse, the op is queued. It is applied when the statement parses again or the editor loses focus. The UI shows a "pending canvas change" chip.

### Raw code regions

- **Detection**: a contiguous run of unrecognised statements inside `construct` forms one region. Statements at module level or class level, other than the header and `continues_from`, form a separate module region.
- **Exported names**: identifiers the region assigns (`x = …`, `for x in`, `def x`) and that recognised code uses later. A recognised statement that refers to an exported name produces an `ObjectRef` to the `Raw` object.
- **Rendering**: the worker runs the slide up to the end of the region and returns a sprite and bounds for the exported mobjects (see `RUN`). The canvas shows one selectable object labelled with the region's first line.
- **Moving or scaling a raw object** appends or edits a single statement right after the region: `name.shift([dx, dy, 0])  # scenima: offset`. The region's own text is never modified.
- **Rebinding**: if a recognised object's name is assigned a second time, that second statement becomes a raw region.

### Edge cases

- **The user renames a variable in code.** The rename heuristic matches on the same statement anchor, the same constructor, and roughly the same arguments, and produces `RenameObject` with the same `ObjectId`. Without a match, the change becomes a delete plus an insert, and one undo step restores it.
- **The user deletes an object's line.** The lift produces `DeleteObject`, which cascades to its animations. The deleted text is gone from code, and undo restores both the model and the code.
- **Duplicate names**: a second definition with the same name becomes a raw region (rebinding). Names are never duplicated in the model.
- **Syntax error while typing**: errors stay isolated to their statement, as described under the sync engine.
- **The `.py` was edited outside Scenima** (the `needs_lift` flag from `DOC-026`): the file is lifted once on open, and the summary lists what changed.
- **A kwarg value outside the registry's type**: it is kept as `Value::Expr` and the inspector shows it as code.

## Open questions

- **OQ-SYN-1**: Should `self.pause()` wrap manim-slides' `next_slide()`, so the code also works with the `manim-slides` CLI? *Blocks M1.*
- **OQ-SYN-2**: Relative placement (`next_to`, `arrange`): keep it as a chain and convert it when the object is dragged, or add model constraints? *Blocks M3.*
- **OQ-SYN-3**: How should carry-over be implemented in Python: re-run the previous slide's `construct` with animations skipped (slow along chains), or serialise the end state? *Blocks M4.*
- **OQ-SYN-4**: Video objects: Manim has no video mobject. Use a placeholder in Manim with the video composited by `scn-render`, or `ImageMobject` frame by frame? *Blocks M5.*

## Tasks

### M0

- [ ] **SYN-001** · M0 · **Spike**: lift a hand-written Manim slide with tree-sitter-python in Rust
  - Files: `spikes/tree-sitter-lift/src/main.rs`, `docs/dev/03-code-sync.md`
  - Depends: —
  - Done when: the spike prints the object assignments, `self.play` calls and their spans for a sample slide, and measures incremental re-parse time after a one-character edit. The finding (time, ergonomics, any blockers) is written under "Spike findings" in this doc.
  - Linear: —
- [ ] **SYN-002** · M0 · Lay out the `scn-sync` modules (`codegen`, `lift`, `patch`, `sourcemap`, `engine`)
  - Files: `crates/scn-sync/src/lib.rs`
  - Depends: ARC-006
  - Done when: the crate builds, and its docs link to this file.
  - Linear: —

### M1

- [ ] **SYN-003** · M1 · `PyWriter`: deterministic Python emitter (indentation, quoting, raw strings, float formatting, wrapping at 88 columns)
  - Files: `crates/scn-sync/src/codegen/writer.rs`, `crates/scn-sync/src/codegen/literal.rs`
  - Depends: SYN-002
  - Done when: unit tests cover TeX with backslashes, Unicode text, long-call wrapping, and floats like `0.1` and `1e-7`.
  - Linear: —
- [ ] **SYN-004** · M1 · `Value` → Python expression emission (vectors, colours, object refs; tokens later)
  - Files: `crates/scn-sync/src/codegen/value.rs`
  - Depends: SYN-003, DOC-003
  - Done when: there is a snapshot test for each `Value` variant.
  - Linear: —
- [ ] **SYN-005** · M1 · Codegen v0: header, slide class, `Text`/`MathTex` objects, transforms, `self.add`, plus a source map
  - Files: `crates/scn-sync/src/codegen/mod.rs`, `crates/scn-sync/src/codegen/object.rs`, `crates/scn-sync/src/sourcemap.rs`
  - Depends: SYN-004, DOC-004
  - Done when: an insta snapshot of the sample deck's code passes, and every object's source-map span covers its statement.
  - Linear: —
- [ ] **SYN-006** · M1 · `scenima` Python helper v0: `Slide` base class, `pause()`, version constant
  - Files: `python/scenima/__init__.py`, `python/scenima/slide.py`
  - Depends: RUN-014
  - Done when: the generated v0 code from SYN-005 renders with `manim render` in the managed environment (pytest smoke test), and `pause()` marks a step boundary that the render pipeline can read.
  - Linear: —

### M3

- [ ] **SYN-010** · M3 · Parser wrapper: tree-sitter-python, incremental re-parse with `InputEdit`s, node helpers
  - Files: `crates/scn-sync/src/lift/parse.rs`
  - Depends: SYN-002, SYN-001
  - Done when: a test edits one character and re-parses incrementally, and the tree matches a full parse.
  - Linear: —
- [ ] **SYN-011** · M3 · Expression evaluator (literals, constants from the registry, vector arithmetic, colours, `np.array`, object refs, `Value::Expr` fallback)
  - Files: `crates/scn-sync/src/lift/eval.rs`
  - Depends: SYN-010, DOC-017
  - Done when: a table-driven test of 40+ expressions passes, for example `2*UP+LEFT` → `Vec3([-1,2,0])` and `30*DEGREES` → `0.5235…`.
  - Linear: —
- [ ] **SYN-012** · M3 · Statement classifier for `construct`: ObjectDef, Add, Play, Wait, Pause, Raw
  - Files: `crates/scn-sync/src/lift/classify.rs`
  - Depends: SYN-010
  - Done when: a fixture slide containing every pattern from the subset table is classified as expected (snapshot).
  - Linear: —
- [ ] **SYN-013** · M3 · Lift object definitions: constructor, args, kwargs, transform and style chains, relative-placement chains
  - Files: `crates/scn-sync/src/lift/object.rs`
  - Depends: SYN-011, SYN-012, DOC-012
  - Done when: lifting the SYN-005 output gives back the original objects, and unknown kwargs are kept as `Expr`.
  - Linear: —
- [ ] **SYN-014** · M3 · Lift the slide frame: class name, `continues_from`, header, module-level region
  - Files: `crates/scn-sync/src/lift/slide.rs`
  - Depends: SYN-012
  - Done when: a slide with extra imports and a helper function lifts with exactly one module raw region that contains them verbatim.
  - Linear: —
- [ ] **SYN-015** · M3 · Raw code regions: grouping, exported-name analysis, `Raw` objects, `ObjectRef`s from recognised code
  - Files: `crates/scn-sync/src/lift/raw.rs`
  - Depends: SYN-012, DOC-025
  - Done when: a `for` loop that builds `dots` followed by `self.play(Create(dots))` lifts to one Raw object that exports `dots`, plus an animation that targets it.
  - Linear: —
- [ ] **SYN-016** · M3 · Source map produced by the lifter (field spans, `call_args_end`) with span shifting on edits
  - Files: `crates/scn-sync/src/sourcemap.rs`, `crates/scn-sync/src/lift/mod.rs`
  - Depends: SYN-013
  - Done when: for generated code, the lifter's source map equals codegen's source map, and spans stay correct after unrelated edits above them (test).
  - Linear: —
- [ ] **SYN-017** · M3 · Diff a lifted slide against the current slide to produce minimal ops, with rename detection
  - Files: `crates/scn-sync/src/lift/diff.rs`, `crates/scn-sync/src/lift/rename.rs`
  - Depends: SYN-013, DOC-009
  - Done when: changing one kwarg in code yields exactly one `SetKwarg`, and renaming `eq1`→`eq_main` yields `RenameObject` with the same `ObjectId`.
  - Linear: —
- [ ] **SYN-018** · M3 · Statement-level error isolation: keep the last good lift for broken statements, emit diagnostics
  - Files: `crates/scn-sync/src/lift/errors.rs`
  - Depends: SYN-017
  - Done when: typing `eq1 = MathTex(r"x^2` (unterminated) produces no ops and one diagnostic, and the other objects stay intact.
  - Linear: —
- [ ] **SYN-019** · M3 · Preserve comments and blank lines: capture them into `CodeLayout` on lift and re-emit them on codegen
  - Files: `crates/scn-sync/src/lift/trivia.rs`, `crates/scn-sync/src/codegen/mod.rs`
  - Depends: SYN-016, DOC-027
  - Done when: a slide with comments, after a full regenerate (reset), keeps every comment attached to the same statement.
  - Linear: —
- [ ] **SYN-020** · M3 · Patcher for property ops: `SetKwarg`, `SetArgs`, `SetTransform`, `SetStyle`
  - Files: `crates/scn-sync/src/patch/mod.rs`, `crates/scn-sync/src/patch/call.rs`
  - Depends: SYN-016
  - Done when: each op produces the minimal text edits shown in the patcher table (snapshot diffs), and comments on the same line survive.
  - Linear: —
- [ ] **SYN-021** · M3 · Patcher for structural ops: `InsertObject`, `DeleteObject`, `RenameObject`, `MoveObject`
  - Files: `crates/scn-sync/src/patch/structure.rs`, `crates/scn-sync/src/patch/rename.rs`
  - Depends: SYN-020
  - Done when: a rename touches only identifier nodes, never strings or comments, and insert/delete keep formatting elsewhere byte-identical.
  - Linear: —
- [ ] **SYN-022** · M3 · Patch verification with statement-regeneration fallback (D-SYN-06)
  - Files: `crates/scn-sync/src/patch/verify.rs`
  - Depends: SYN-021, SYN-017
  - Done when: a deliberately broken patch triggers the fallback, the lift then equals the model, and the event is logged.
  - Linear: —
- [ ] **SYN-023** · M3 · Sync engine: 300 ms debounce, `Origin::Code` transactions, loop prevention, queue of pending ops for broken statements
  - Files: `crates/scn-sync/src/engine.rs`
  - Depends: SYN-018, SYN-022, DOC-011
  - Done when: an integration test that interleaves typed edits and GUI ops converges to the same model and code with no echo loops, and a queued op applies once the statement parses.
  - Linear: —
- [ ] **SYN-024** · M3 · Raw-object offsets: generate and lift `name.shift(...)  # scenima: offset` statements
  - Files: `crates/scn-sync/src/patch/raw_offset.rs`, `crates/scn-sync/src/lift/raw.rs`
  - Depends: SYN-015, SYN-021
  - Done when: dragging a Raw object twice edits a single offset statement, and the region text stays byte-identical.
  - Linear: —
- [ ] **SYN-025** · M3 · Worker hook for raw regions: request a sprite and bounds for exported names
  - Files: `python/scenima/raw_probe.py`, `crates/scn-sync/src/raw_render.rs`
  - Depends: SYN-015, RUN-019
  - Done when: a raw `VGroup` built in a loop returns one sprite whose bounds match the manual Manim measurement.
  - Linear: —
- [ ] **SYN-026** · M3 · Eject a slide to code, and un-eject with a full-lift check
  - Files: `crates/scn-sync/src/eject.rs`
  - Depends: SYN-023, DOC-025
  - Done when: eject followed by un-eject on a model slide gives back an identical model, and un-eject on code with raw regions asks for confirmation (API returns `NeedsConfirmation`).
  - Linear: —
- [ ] **SYN-027** · M3 · Lift `.py` files changed outside Scenima when a deck opens
  - Files: `crates/scn-sync/src/external.rs`
  - Depends: SYN-023, DOC-026
  - Done when: a fixture with a hand-edited `.py` produces one `Origin::Code` transaction with a readable summary when opened.
  - Linear: —
- [ ] **SYN-028** · M3 · Property tests: generated models → codegen → lift == model, and codegen is idempotent
  - Files: `crates/scn-sync/tests/strategies.rs`, `crates/scn-sync/tests/roundtrip.rs`
  - Depends: SYN-019
  - Done when: proptest runs 1,000 cases in CI with no failures, and shrunk failures are saved as regression fixtures.
  - Linear: —
- [ ] **SYN-029** · M3 · Property tests: for a random op, `lift(patch(code, op)) == apply(model, op)`
  - Files: `crates/scn-sync/tests/patch_props.rs`
  - Depends: SYN-028, SYN-022
  - Done when: 1,000 cases pass, and the fallback count is 0 for ops in the supported subset.
  - Linear: —
- [ ] **SYN-030** · M3 · Lifter corpus test: real Manim scripts never lose text
  - Files: `crates/scn-sync/tests/corpus.rs`, `crates/scn-sync/tests/corpus/README.md`
  - Depends: SYN-024
  - Done when: for 20+ example scenes from the Manim docs, `codegen(lift(src))` keeps every non-whitespace token of the source, and recognised versus raw coverage is reported.
  - Linear: —

### M4

- [ ] **SYN-031** · M4 · Step codegen: `self.pause()` boundaries and play-block mapping (parallel, `LaggedStart`, `Succession`, `Wait`, `run_time`, `rate_func`)
  - Files: `crates/scn-sync/src/codegen/steps.rs`, `crates/scn-sync/src/codegen/anim.rs`
  - Depends: SYN-005, DOC-028
  - Done when: snapshots cover each mapping row in the "Mapping steps to animation code" section.
  - Linear: —
- [ ] **SYN-032** · M4 · Step lifting: `self.play`, `self.wait`, `self.pause(loop=, auto_next=)` into `Step`s and `AnimItem`s; unknown patterns become raw
  - Files: `crates/scn-sync/src/lift/steps.rs`, `crates/scn-sync/src/lift/anim.rs`
  - Depends: SYN-031, SYN-017
  - Done when: lifting the SYN-031 snapshots reproduces their models exactly.
  - Linear: —
- [ ] **SYN-033** · M4 · Patcher for step and animation ops (rewrite only the affected play block)
  - Files: `crates/scn-sync/src/patch/steps.rs`
  - Depends: SYN-032, SYN-022
  - Done when: changing one animation's duration edits one `run_time` value, and moving an animation between steps touches only those two blocks.
  - Linear: —
- [ ] **SYN-034** · M4 · Carry-over: `continues_from` codegen and lift, plus the helper's end-state replay
  - Files: `crates/scn-sync/src/codegen/slide.rs`, `crates/scn-sync/src/lift/slide.rs`, `python/scenima/carry.py`
  - Depends: SYN-032, DOC-030
  - Done when: slide B with `continues_from = "A"` renders starting with A's final frame (pixel check in a pytest render test).
  - Linear: —
- [ ] **SYN-035** · M4 · `pause(loop=, auto_next=)` in the helper produces the step metadata the render pipeline needs
  - Files: `python/scenima/slide.py`
  - Depends: SYN-006, RUN-018
  - Done when: a render of a three-step slide reports three steps with the correct flags.
  - Linear: —
- [ ] **SYN-036** · M4 · Extend the round-trip and patch property tests to steps and animations
  - Files: `crates/scn-sync/tests/strategies.rs`, `crates/scn-sync/tests/roundtrip.rs`, `crates/scn-sync/tests/patch_props.rs`
  - Depends: SYN-033
  - Done when: 1,000 cases with random steps pass.
  - Linear: —

### M5

- [ ] **SYN-037** · M5 · Theme tokens in code: generate `scenima.theme` and `manim.cfg`; lift `theme.<group>.<token>` to `Value::Token`
  - Files: `crates/scn-sync/src/codegen/theme.rs`, `crates/scn-sync/src/lift/eval.rs`, `python/scenima/theme.py`
  - Depends: SYN-011, DOC-033
  - Done when: changing the deck's accent colour re-renders objects that use `theme.color.accent` and leaves literal colours alone (render test).
  - Linear: —
- [ ] **SYN-038** · M5 · Images: `ImageMobject(asset("<hash>.png"))` codegen and lift, plus the helper's `asset()` resolver
  - Files: `crates/scn-sync/src/codegen/object.rs`, `python/scenima/assets.py`
  - Depends: SYN-005, DOC-022
  - Done when: a slide with an image renders inside and outside Scenima (after unpacking the assets).
  - Linear: —
- [ ] **SYN-039** · M5 · Video objects: placeholder mobject in the helper, with codegen and lift (compositing per OQ-SYN-4)
  - Files: `python/scenima/video.py`, `crates/scn-sync/src/codegen/object.rs`
  - Depends: SYN-038, RUN-061
  - Done when: a video object round-trips through code, and the rendered placeholder has the bounds the compositor expects.
  - Linear: —
- [ ] **SYN-040** · M5 · Plots: `Axes` plus `axes.plot(lambda x: …)` codegen and lift (the lambda body stays `Value::Expr`)
  - Files: `crates/scn-sync/src/codegen/plot.rs`, `crates/scn-sync/src/lift/plot.rs`
  - Depends: SYN-032, DOC-036
  - Done when: a plot with two series round-trips, and editing the axis range on the canvas patches only `x_range`.
  - Linear: —
- [ ] **SYN-041** · M5 · Code blocks: `Code(code_string=…, language=…)` codegen and lift, with triple-quoted emission
  - Files: `crates/scn-sync/src/codegen/code_block.rs`, `crates/scn-sync/src/lift/object.rs`
  - Depends: SYN-013, DOC-036
  - Done when: code containing quotes, backslashes and tabs round-trips byte-exact.
  - Linear: —

### M7

- [ ] **SYN-042** · M7 · `apply_code_edit(slide, source) -> (Transaction, Diagnostics)` API for agents that write code directly
  - Files: `crates/scn-sync/src/api.rs`
  - Depends: SYN-023, DOC-041
  - Done when: submitting full slide code yields one transaction with origin and summary filled in, and syntax errors return diagnostics without applying anything.
  - Linear: —

### M9

- [ ] **SYN-043** · M9 · Performance budget: lift plus diff of a 300-line slide under 10 ms, and a patch under 2 ms (criterion benches in CI)
  - Files: `crates/scn-sync/benches/sync.rs`
  - Depends: SYN-036
  - Done when: the benchmarks run in CI and fail the job if they regress more than 20%.
  - Linear: —
- [ ] **SYN-044** · M9 · User doc: "Writing code Scenima understands" (the supported subset, raw regions, eject)
  - Files: `docs/user/code-subset.md`
  - Depends: SYN-036, SYN-041
  - Done when: every row of the subset table has a runnable example, reviewed by the other person.
  - Linear: —

## Spike findings

_To be filled in by SYN-001._
