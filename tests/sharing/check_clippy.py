"""Acceptance (clippy): cargo clippy --workspace --all-targets -- -D warnings, in the shared clippy build folder
(README "How the checks run")."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402

with common.locked("clippy"):
    common.cargo("clippy", ["clippy", "--locked", "--workspace", "--all-targets", "--", "-D", "warnings"])
print("clippy ok")
