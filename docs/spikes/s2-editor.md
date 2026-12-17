# S2 · Patching slide code and presenting on a chosen display

## Question

Can a canvas or agent change a Python slide in place while the author keeps typing and using undo? Can GPUI put the presentation window on the requested screen and verify its size in points?

## Method

Run `cargo test -p spike-editor`. The six required headless GPUI tests draw and focus the Python editor. They compare byte offsets and exact buffer contents, including a multibyte π, a multiline replacement and an insertion immediately adjacent to simulated typing. Undo and redo go through the focused editor's actions.

Run `sh tests/foundation/py.sh tests/risk-spikes/check_editor.py` in a graphical session. It runs the tests, lists displays, then requests full screen on the first ID and compares the reported window against that display. For interactive inspection, `cargo run -p spike-editor` opens the worker slide fixture as text without executing it.

## Results

The lead measured these results outside the coder sandbox on the owner's Mac using the built-in display (1512x982 points). `cargo test -p spike-editor -- --include-ignored` ran 10 passed, 0 failed. Foreman's first editor check confirmed all six required patch tests and the display match.

```text
ok: 6 patch tests pass
ok: 1 display(s)
ok: full screen on display 1
```

`spike-editor --list-displays` printed

```json
[{"id":1,"width":1512.0,"height":982.0,"primary":true}]
```

`spike-editor --fullscreen --display 1 --report` printed

```json
{"display":1,"fullscreen":true,"width":1512.0,"height":982.0}
```

### Patches and history

In gpui-component 1.0.0, `EditorState` is the code-editor specialization of the shared input engine. `InputState` is the single-line specialization. The tests confirmed that `EditorState::replace` records one atomic edit separate from adjacent typing. Two undos removed the patch first and the typing second. Redo reapplied the replacement.

`apply_patch` validates UTF-8 byte boundaries, saves the directed selections, selects the patch range, calls `replace` and remaps both endpoints of each selection. Positions before the range stay fixed. Positions after it shift by the byte length change. We treat the start of a non-empty range as part of the replacement so that a caret there follows the new text, just as it does for an insertion. Replacing bytes `11..13` with `100` moved a caret at 11 to 14. Inserting another digit there moved it to 15.

History has a limitation. With the caret at byte 13, replacing `π` with `pi` kept the caret at 13. Undo restored the text but selected bytes `0..2` with the caret at 2. Redo also left the caret at 2. Native history records the temporary patch selection before the wrapper restores the author's selection.

### Slide editing

- **Highlighting.** The `tree-sitter-python` feature and `.language("python")` enable Python highlighting and indentation. LaTeX inside a raw string needs separate tooling. We did not assess highlighting quality visually.
- **Large files.** The editor uses a rope and updates its display map incrementally. About 50,000 lines is the API documentation's target. We did not benchmark large files.
- **IME.** The headless test simulated marked text. The wrapper rejected the patch and preserved the composition. Recompute the patch range after commit. Native input methods remain untested.
- **Find.** API inspection shows that search is enabled by default and matches refresh on edits. Search and replace cover the open buffer. Deck-wide find needs a separate scan or index. We did not exercise the search UI.
- **Multi-cursor.** A headless test confirmed that a forward selection before a patch stayed fixed and a reversed selection after it shifted by three bytes while retaining its direction. Overlapping selections can merge according to the API. We did not test that case.

### Display selection

The window opens with `WindowOptions.display_id`. On macOS, GPUI's simple full screen covers the menu bar and notch area in the current Space. Other platforms use the native full screen toggle. The report waits for the full screen flag, actual display ID and window frame size to agree with the selected display. Both sizes use GPUI points without a scale-factor conversion.

## Verdict

Holds with changes. All six required tests passed with selection remapping, and the full screen window matched display 1 at 1512x982 points. Native undo and redo recovered the expected text but lost the author's caret. D12 needs a history wrapper before agent edits can preserve selections through undo and redo.

## Consequences for the design

Keep the slide buffer alive across canvas and agent edits. Before D12, wrap history to save the author's directed selections before and after each transaction, restoring the former on undo and the latter on redo. Group all patches from one agent turn into one transaction. A single native replacement only establishes the one-patch case.

Keep presentation controls clear of the camera housing on macOS.

The built-in display is the automatic target on the single-screen Mac. The second-display check remains with the owner. Once connected, run `cargo run -q -p spike-editor -- --list-displays`, then `cargo run -q -p spike-editor -- --fullscreen --display ID` with the external ID. Verify that the external screen fills and the presenter screen stays usable. Repeat with `--report` to compare the ID and dimensions.
