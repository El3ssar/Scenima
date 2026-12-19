"""A stand-in for `cargo tree -q -p scenima -e features` (README "App automation"), for the negative controls.
FAKE_MODE nofonts leaves out gpui_platform_macos's font-kit feature; any other mode includes it."""
import os

lines = ["scenima v0.1.0", "├── gpui_platform feature \"default\"", "│   └── gpui_platform_macos v0.3.0"]
if os.environ.get("FAKE_MODE", "good") != "nofonts":
    lines.append("├── gpui_platform_macos feature \"font-kit\"")
print("\n".join(lines))
