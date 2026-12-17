"""S2 acceptance: gpui-component's code editor takes programmatic patches keeping cursor and undo, and displays are listed."""
import json
import os
import re
from pathlib import Path

import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from common import ROOT, command, fail, findings, run

TESTS = command("SPIKE_EDITOR_TEST", ["cargo", "test", "-p", "spike-editor", "--", "--include-ignored", "--test-threads=1"])
DISPLAYS = command("SPIKE_EDITOR_DISPLAYS", ["cargo", "run", "-q", "-p", "spike-editor", "--", "--list-displays"])
REQUIRED = ["patch_keeps_cursor_before", "patch_shifts_cursor_after", "patch_over_cursor_moves_it_to_end",
            "patch_is_one_undo_step", "user_undo_survives_patch", "redo_reapplies_patch"]

manifest = Path(os.environ.get("SPIKE_EDITOR_MANIFEST", ROOT / "spikes/editor/Cargo.toml"))
if not manifest.is_file() or not re.search(r"^gpui-component\s*=", manifest.read_text(encoding="utf-8"), re.M):
    fail("spikes/editor must use gpui-component's editor (gpui-component dependency missing)")
log = run(TESTS)
for name in REQUIRED:
    if not re.search(rf"^test (\S+::)?{name} \.\.\. ok$", log, re.M):
        fail(f"test {name} did not run and pass")
print(f"ok: {len(REQUIRED)} patch tests pass")

displays = json.loads(run(DISPLAYS))
if not isinstance(displays, list) or not displays:
    fail("--list-displays must print a non-empty JSON array")
for d in displays:
    if not ({"id", "width", "height", "primary"} <= d.keys() and d["width"] > 0 and d["height"] > 0):
        fail(f"bad display entry {d}")
print(f"ok: {len(displays)} display(s)")

findings("docs/spikes/s2-editor.md", must_mention=["undo", "full screen"])
print("editor ok")
