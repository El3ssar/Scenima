"""Acceptance (fonts, W3): the app draws its interface text. On macOS GPUI renders no text unless gpui_platform is built
with its font-kit feature (README "App automation"), so `cargo tree -p scenima -e features` must show
gpui_platform_macos feature "font-kit". Runs on macOS, or anywhere when SH_CARGO_TREE overrides the command (the
negative controls)."""
import os
import shlex
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
from common import fail, ok  # noqa: E402

TREE = (shlex.split(os.environ["SH_CARGO_TREE"]) if os.environ.get("SH_CARGO_TREE")
        else ["cargo", "tree", "--locked", "-q", "-p", "scenima", "-e", "features"])
if sys.platform != "darwin" and not os.environ.get("SH_CARGO_TREE"):
    ok("not macOS: gpui_platform_macos is not built here")
    print("fonts ok")
    sys.exit(0)
tree = common.run(TREE, timeout=600, check=False)
if tree.returncode != 0:
    fail(f"{' '.join(TREE)} exited {tree.returncode}\n{tree.stderr[-2000:]}")
if 'gpui_platform_macos feature "font-kit"' not in tree.stdout:
    fail('the app is built without gpui_platform_macos feature "font-kit", so GPUI draws no text '
         "(enable gpui_platform's font-kit feature in crates/scenima)")
ok("the app's GPUI build draws text (gpui_platform_macos font-kit on)")
print("fonts ok")
