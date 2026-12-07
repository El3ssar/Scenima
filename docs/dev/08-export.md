# Export

## Summary

v1 exports to exactly three formats besides the native `.scn` (D32):

- **HTML**: so the deck can be opened on any computer that doesn't have Scenima.
- **PPTX**: with each step embedded as an autoplaying clip.
- **Keynote**: built directly through Keynote's scripting on macOS.

Every exporter consumes the same **rendered deck**: final-quality forward and reversed clips, posters, loop and auto-next flags, and notes. Every exporter can run from a present-ready `.scn` without the Python runtime (D30). Code lives in `crates/scn-export/`, with a UI dialog in `scn-ui` and the `scenima export` CLI.

## Decisions

- **D-EXP-01 · Three formats only, plus `.scn`** (from D32). PDF, MP4, GIF and manim-slides exports are out of scope for v1.
- **D-EXP-02 · Writers are Rust and template-based** (from D30). There's no Python in the export path, and the output is pinned with insta snapshot tests.
- **D-EXP-03 · Every exporter takes a shared `RenderedDeck` input.** Exporters never trigger codegen. A *prepare* step checks that the deck is present-ready and asks `scn-render` for a batch final-quality render if it isn't, which requires the runtime and trust.
- **D-EXP-04 · HTML is built on reveal.js plus our own `scenima-player.js` plugin.** reveal.js is pinned to 6.x, vendored (MIT) and works offline. The plugin gives HTML the same step semantics as present mode (D-PRE-02): hold the last frame, finish loop iterations, auto-next, back plays the reversed clip, and jumping lands on the end state. Each step is one reveal slide (vertical stacking is not used). Templates are rendered with **minijinja**. *Why minijinja over askama:* templates are plain files we can iterate on without recompiling, and they can later be overridden for custom HTML themes. Correctness is guarded by snapshot tests rather than compile-time checks.
- **D-EXP-05 · HTML packaging.** The default is a **folder**: `deck.html` plus `deck_assets/` containing the clips, posters, reveal.js and the player. Two options are available: a **.zip of that folder** (easiest to send), and a **single file** with data URIs, which warns when the file would exceed 50 MB. Nothing loads from a CDN.
- **D-EXP-06 · PPTX uses one PowerPoint slide per step** (from D29). Each step's forward clip is embedded as a full-bleed video. Its first frame is the poster, and it autoplays when the slide appears through `p:timing`. Loop steps get `repeatCount="indefinite"`. Auto-next steps get a `p:transition` with `advTm` equal to the clip's duration. Notes go to notes slides. *Known limitation:* PowerPoint has no reversed playback, so going back replays the previous step from its start.
- **D-EXP-07 · We write OOXML ourselves** (zip + quick-xml, from a minimal hand-authored template). The XML structure follows what python-pptx and manim-slides produce for video: a `p:pic` with an `a:videoFile r:link` plus the `p14:media r:embed` extension, and a `p:timing` `cMediaNode`. *Why not `ppt-rs`:* we need exact control of the timing XML, and only a small subset of the format.
- **D-EXP-08 · Keynote is built directly through Keynote scripting** (from D31). Scenima writes a JSON *spec* for the deck and runs a static JXA script (`osascript -l JavaScript build.js spec.json`). The script creates the document, adds one slide per step, inserts the clip, and sets the repetition, presenter notes and transitions (automatic transitions for auto-next). It then saves as `.key`. This needs macOS with Keynote installed; the option is hidden on Linux and disabled, with a reason, when Keynote is missing. The macOS bundle must declare `NSAppleEventsUsageDescription`.
- **D-EXP-09 · Export is available from both the UI and the CLI.** The dialog and `scenima export deck.scn --format html|pptx|keynote --out PATH [--render] [--package folder|zip|single]` share the same `ExportJob` pipeline.

## Design

### Pipeline

```mermaid
flowchart LR
  A[ExportRequest<br/>format, out, options] --> P[prepare]
  P --> R{present-ready?}
  R -- yes --> D[RenderedDeck<br/>from embedded/cache]
  R -- no --> T{trusted & runtime?}
  T -- yes --> B[scn-render batch final] --> D
  T -- no --> X[error: needs render<br/>trust/runtime hint]
  D --> H[html writer]
  D --> PP[pptx writer]
  D --> K[keynote spec + JXA]
  H & PP & K --> O[write to tmp, then atomic move to out]
```

```rust
pub struct RenderedDeck {
    pub title: String,
    pub aspect: (u32, u32),            // e.g. 1920x1080
    pub slides: Vec<RenderedSlide>,
}
pub struct RenderedSlide { pub notes: String, pub steps: Vec<RenderedStep> }
pub struct RenderedStep {
    pub forward: PathBuf, pub reverse: PathBuf,
    pub first_png: PathBuf, pub last_png: PathBuf,
    pub duration: Duration, pub loop_: bool, pub auto_next: bool,
    pub notes: String,
}
```

### HTML structure

```
deck.html
deck_assets/
  reveal/            (vendored, pinned, LICENSE)
  player/scenima-player.js
  clips/s03-k1.mp4  clips/s03-k1.rev.mp4
  posters/s03-k1.first.png  posters/s03-k1.last.png
```

Each step becomes a `<section data-scn-slide="3" data-scn-step="1" data-scn-loop data-scn-auto-next>` holding a `<video muted playsinline preload>` (the poster is the first frame) and a `<aside class="notes">`. The player plugin hooks into reveal's `slidechanged` event, preloads the next two steps, and handles reverse by swapping in `.rev.mp4`. The reveal notes plugin provides a speaker window with a timer.

### PPTX package (minimum parts)

```
[Content_Types].xml
_rels/.rels
docProps/app.xml  docProps/core.xml
ppt/presentation.xml  ppt/_rels/presentation.xml.rels
ppt/presProps.xml  ppt/viewProps.xml  ppt/tableStyles.xml
ppt/theme/theme1.xml
ppt/slideMasters/slideMaster1.xml (+ _rels)
ppt/slideLayouts/slideLayout1.xml (+ _rels)   ← blank layout
ppt/notesMasters/notesMaster1.xml (+ _rels)
ppt/slides/slideN.xml (+ _rels)               ← one per step
ppt/notesSlides/notesSlideN.xml (+ _rels)
ppt/media/mediaN.mp4  ppt/media/imageN.png   ← deduplicated by hash
```

The slide size (`p:sldSz`) is taken from the deck's aspect ratio, in EMUs (1920×1080 → 12192000×6858000).

### Keynote spec (input to `build.js`)

```json
{ "out": "/abs/deck.key", "width": 1920, "height": 1080, "theme": "Basic Black",
  "slides": [ { "movie": "/abs/s1-k1.mp4", "poster": "/abs/s1-k1.first.png",
                "repetition": "none|loop", "auto_next_after_s": 2.4,
                "notes": "…", "transition": {"effect": "dissolve", "duration": 0.0} } ] }
```

The script prints `PROGRESS i/N` lines to stdout, which the runner parses. If macOS Automation permission is denied, the script fails with error `-1743`. We turn that into a message telling the user to allow Scenima under Settings → Privacy & Security → Automation.

### Manual verification checklist (run before each release, and whenever a writer changes)

| Check | Chrome | Firefox | Safari | PowerPoint mac | PowerPoint Win | LibreOffice | Google Slides | Keynote |
|---|---|---|---|---|---|---|---|---|
| Opens without repair prompt | | | | | | | | |
| Step clips autoplay | | | | | | | n/a¹ | |
| Loop step loops; next advances | | | | | | | | |
| Auto-next advances | | | | | | | | |
| Back behaves as documented | | | | | | | | |
| Notes visible in speaker view | | | | | | | | |
| Works offline | | | | n/a | n/a | n/a | n/a | n/a |

¹ Google Slides doesn't play videos embedded in an imported PPTX. Document this limitation in the user docs rather than working around it.

## Open questions

- Do movies inserted through scripting autoplay when a slide appears in Keynote's slideshow, or do they need a build? Can `repetition method` be set from JXA? **Blocks M8**; answered by EXP-001.
- Can Keynote's scripting create movie items directly, or must we insert them as images and swap them (or fall back to importing)? **Blocks M8**; EXP-001.
- PPTX: should a loop step advance immediately on click (PowerPoint's default), or can we emulate "finish iteration"? We accept the default unless EXP-038 finds a clean way. **Blocks M8**.
- HTML single-file: should we cap the size hard instead of only warning? **Blocks M8**.

## Tasks

### M0

- [ ] **EXP-001** · M0 · Spike: build a Keynote deck with JXA
  - Files: `spikes/keynote-jxa/build.js`, `spikes/keynote-jxa/README.md`, `docs/dev/08-export.md`
  - Depends: —
  - Done when: the spike creates a 3-slide `.key` (one plain clip, one looping clip, one auto-next) with presenter notes; it records whether movies autoplay in the slideshow and which properties are scriptable; and the findings are written here, with an ADR if D-EXP-08 needs to change.
  - Linear: —

### M1

- [ ] **EXP-010** · M1 · `scn-export` skeleton: `ExportRequest`, `RenderedDeck`, atomic output
  - Files: `crates/scn-export/src/lib.rs`, `crates/scn-export/src/job.rs`, `crates/scn-export/src/rendered.rs`
  - Depends: RUN-020, ARC-001
  - Done when: `RenderedDeck` can be built from render results; exporters write to a temp location and move the result into place; and unit tests cover a failed export leaving no partial output.
  - Linear: —
- [ ] **EXP-011** · M1 · Vendor reveal.js (pinned 6.x) with its license
  - Files: `crates/scn-export/assets/reveal/VERSION`, `crates/scn-export/assets/reveal/README.md`
  - Depends: EXP-010
  - Done when: the minimal reveal.js dist (core JS/CSS, notes plugin), vendored and exempt from the file count, is embedded with `include_dir!`; the README records the version, source URL and how to update; and the license file is included.
  - Linear: —
- [ ] **EXP-012** · M1 · HTML v0: one section per step with an autoplaying video
  - Files: `crates/scn-export/src/html.rs`, `crates/scn-export/templates/html/deck.html.j2`
  - Depends: EXP-011
  - Done when: an insta snapshot of the exported fixture's HTML passes; the folder output opens in Chrome, Firefox and Safari and plays the walking-skeleton deck offline (checked by hand).
  - Linear: —
- [ ] **EXP-013** · M1 · CLI `scenima export --format html`
  - Files: `crates/scenima/src/cli/export.rs`
  - Depends: EXP-012, ARC-018
  - Done when: `scenima export fixture.scn --format html --out /tmp/x` produces a working folder; bad arguments exit with code 2 and a message.
  - Linear: —

### M8

- [ ] **EXP-020** · M8 · Prepare step: ensure renders, or explain what's missing
  - Files: `crates/scn-export/src/prepare.rs`
  - Depends: EXP-010, RUN-070, PRE-020
  - Done when: a present-ready deck exports with no runtime; a non-ready trusted deck triggers a batch render with progress; and an untrusted or no-runtime deck returns `NeedsRender{reason}` (tested for each case).
  - Linear: —
- [ ] **EXP-021** · M8 · `scenima-player.js`: step semantics in HTML
  - Files: `crates/scn-export/assets/player/scenima-player.js`
  - Depends: EXP-012
  - Done when: a node test (`scenima-player.test.mjs`) with a fake reveal and video API covers hold-last-frame, finishing loop iterations, auto-next, back-reverse and jump-to-end, matching the PRE-010 tables.
  - Linear: —
- [ ] **EXP-022** · M8 · HTML template v1: loops, auto-next, reverse sources, posters, preload, notes
  - Files: `crates/scn-export/templates/html/deck.html.j2`, `crates/scn-export/src/html.rs`
  - Depends: EXP-021
  - Done when: snapshots include the data attributes, both forward and reverse sources, posters and `aside.notes`; and in a browser, the speaker window (`S`) shows notes and a timer.
  - Linear: —
- [ ] **EXP-023** · M8 · HTML packaging: folder, zip, single file
  - Files: `crates/scn-export/src/html_package.rs`
  - Depends: EXP-022
  - Done when: all three packages are produced from the fixture; the single file inlines everything (no external requests in an offline browser check) and warns above 50 MB; and the zip extracts to a working folder.
  - Linear: —
- [ ] **EXP-024** · M8 · HTML polish: title, favicon, loading background, keyboard help overlay
  - Files: `crates/scn-export/templates/html/deck.html.j2`, `crates/scn-export/assets/player/scenima-player.css`
  - Depends: EXP-022
  - Done when: the exported deck shows the deck title, the Scenima favicon and the theme background while clips load, and `?` shows the shortcuts; snapshot updated.
  - Linear: —
- [ ] **EXP-030** · M8 · OOXML package core: zip writer, content types, relationships
  - Files: `crates/scn-export/src/pptx/package.rs`, `crates/scn-export/src/pptx/rels.rs`
  - Depends: EXP-010
  - Done when: unit tests show parts with matching content types and `.rels` written; relationship IDs are unique per part; and a byte-stable zip (fixed timestamps) gives deterministic snapshots.
  - Linear: —
- [ ] **EXP-031** · M8 · PPTX template part 1: theme, master and blank layout
  - Files: `crates/scn-export/templates/pptx/theme1.xml`, `crates/scn-export/templates/pptx/slideMaster1.xml`, `crates/scn-export/templates/pptx/slideLayout1.xml`
  - Depends: EXP-030
  - Done when: the parts are valid against the ECMA-376 schemas (checked by the EXP-037 validation step), with a black background and no placeholders.
  - Linear: —
- [ ] **EXP-032** · M8 · PPTX template part 2: presentation and props parts
  - Files: `crates/scn-export/templates/pptx/presentation.xml.j2`, `crates/scn-export/templates/pptx/props.xml.j2`, `crates/scn-export/templates/pptx/docProps.xml.j2`
  - Depends: EXP-031
  - Done when: the slide list, slide size (EMU from the aspect ratio), presProps, viewProps, tableStyles and app/core properties render from the templates, pinned by a snapshot.
  - Linear: —
- [ ] **EXP-033** · M8 · Slide writer: full-bleed video `p:pic` with a poster
  - Files: `crates/scn-export/src/pptx/slide.rs`
  - Depends: EXP-032
  - Done when: the snapshot of a one-step deck's slide XML contains `a:videoFile r:link`, `p14:media r:embed` and a poster `a:blip`; media is deduplicated by hash; and the slide opens in PowerPoint mac (checked by hand).
  - Linear: —
- [ ] **EXP-034** · M8 · Timing: autoplay on slide start, indefinite repeat for loops
  - Files: `crates/scn-export/src/pptx/timing.rs`
  - Depends: EXP-033
  - Done when: snapshots exist for plain and loop steps; in PowerPoint mac and Windows a plain step autoplays once and a loop step repeats until click (checked by hand).
  - Linear: —
- [ ] **EXP-035** · M8 · Auto-next transitions
  - Files: `crates/scn-export/src/pptx/transition.rs`
  - Depends: EXP-034
  - Done when: auto-next steps get `p:transition advClick="0" advTm=<ms>` (snapshot), and PowerPoint advances automatically when the clip ends (checked by hand).
  - Linear: —
- [ ] **EXP-036** · M8 · Notes master and notes slides
  - Files: `crates/scn-export/src/pptx/notes.rs`, `crates/scn-export/templates/pptx/notesMaster1.xml`
  - Depends: EXP-033, DOC-004
  - Done when: each PPTX slide carries its slide notes plus step notes (slide notes only on the slide's first step); the snapshot passes; and the notes are visible in PowerPoint's presenter view.
  - Linear: —
- [ ] **EXP-037** · M8 · Assemble the PPTX and smoke-validate it in CI
  - Files: `crates/scn-export/src/pptx/mod.rs`, `crates/scn-export/tests/pptx_smoke.rs`
  - Depends: EXP-035, EXP-036, DEV-009
  - Done when: the fixture deck exports; CI unzips it and checks every relationship target exists; LibreOffice headless `--convert-to pdf` succeeds with one page per step; and an insta snapshot covers all XML parts.
  - Linear: —
- [ ] **EXP-038** · M8 · Run the PPTX manual verification checklist
  - Files: `docs/dev/08-export.md`
  - Depends: EXP-037
  - Done when: the checklist columns for PowerPoint mac and Windows, LibreOffice and Google Slides are filled in for the reference deck; problems found become tasks.
  - Linear: —
- [ ] **EXP-040** · M8 · Keynote detection (macOS only)
  - Files: `crates/scn-export/src/keynote/detect.rs`
  - Depends: EXP-001
  - Done when: `keynote_available()` finds Keynote by bundle ID (`com.apple.iWork.Keynote`) without launching it, and returns `Unsupported` on Linux; unit test behind `cfg(target_os = "macos")`.
  - Linear: —
- [ ] **EXP-041** · M8 · Keynote spec generation and the JXA build script
  - Files: `crates/scn-export/src/keynote/spec.rs`, `crates/scn-export/assets/keynote/build.js`
  - Depends: EXP-040, EXP-020
  - Done when: a snapshot test pins the spec JSON; the script implements the findings of the EXP-001 spike (slides, movies, repetition, notes, automatic transitions) and saves the `.key`.
  - Linear: —
- [ ] **EXP-042** · M8 · Keynote runner: osascript, progress, Automation-permission errors
  - Files: `crates/scn-export/src/keynote/run.rs`
  - Depends: EXP-041, DEV-021
  - Done when: an `#[ignore]` test (run when `KEYNOTE_TESTS=1`) exports the fixture to `.key` and reopens it; `PROGRESS` lines become progress events; and error `-1743` becomes an actionable message.
  - Linear: —
- [ ] **EXP-043** · M8 · Run the Keynote manual verification checklist
  - Files: `docs/dev/08-export.md`
  - Depends: EXP-042
  - Done when: the Keynote column of the checklist is filled in for the reference deck; problems found become tasks.
  - Linear: —
- [ ] **EXP-050** · M8 · Export dialog: format, options, readiness, progress
  - Files: `crates/scn-ui/src/export/dialog.rs`, `crates/scn-ui/src/export/progress.rs`
  - Depends: EXP-020, UI-012
  - Done when:
    - The dialog shows the three formats. Keynote is disabled, with a reason, on Linux or when Keynote is missing.
    - It shows per-format options (HTML packaging; PPTX and Keynote notes on or off) and present-readiness, with a "Render first" action.
    - Progress has a cancel button. When the export finishes, "Reveal in Finder/Files" appears.
  - Linear: —
- [ ] **EXP-051** · M8 · CLI: pptx and keynote formats, `--render`, `--package`, exit codes
  - Files: `crates/scenima/src/cli/export.rs`
  - Depends: EXP-013, EXP-037, EXP-042
  - Done when: every format and option works from the CLI; exit codes are documented (0 ok, 2 usage, 3 needs render, 4 Keynote unavailable, 1 other); and the integration tests pass.
  - Linear: —
- [ ] **EXP-052** · M8 · Export from a present-ready deck with no Python runtime (CI)
  - Files: `crates/scn-export/tests/no_runtime.rs`
  - Depends: EXP-023, EXP-037, PRE-022
  - Done when: in CI with `SCENIMA_HOME` empty and no Python on `PATH`, exporting a committed present-ready fixture to HTML and PPTX succeeds.
  - Linear: —

### M9

- [ ] **EXP-090** · M9 · User documentation for exporting (formats, limitations, Keynote permission)
  - Files: `docs/user/exporting.md`
  - Depends: EXP-051
  - Done when: the page covers each format, the packaging options, the known limitations (no reverse in PPTX, Google Slides video, Keynote needs macOS), and fixing the Automation permission.
  - Linear: —
- [ ] **EXP-091** · M9 · Export performance budget
  - Files: `crates/scn-export/benches/export.rs`
  - Depends: EXP-051
  - Done when: exporting a 50-slide, 150-step present-ready deck to HTML and PPTX takes < 10 s each on the reference hardware (renders excluded), and the result is recorded in `01-architecture.md`.
  - Linear: —
