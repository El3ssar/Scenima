"""Stand-in editor spike for the negative controls. FAKE_MODE: good, missing (one test absent), nodisplay, windowed
(full screen not reached), wrongsize."""
import json
import os
import sys

mode = os.environ.get("FAKE_MODE", "good")
if sys.argv[1] == "test":
    names = ["patch_keeps_cursor_before", "patch_shifts_cursor_after", "patch_over_cursor_moves_it_to_end",
             "patch_is_one_undo_step", "user_undo_survives_patch", "redo_reapplies_patch"]
    for name in names[: 5 if mode == "missing" else 6]:
        print(f"test patch::{name} ... ok")
elif "--report" in sys.argv:
    print(json.dumps({"display": 1, "fullscreen": mode != "windowed",
                      "width": 1280 if mode == "wrongsize" else 1512, "height": 982}))
else:
    print(json.dumps([] if mode == "nodisplay" else [{"id": 1, "width": 1512, "height": 982, "primary": True}]))
