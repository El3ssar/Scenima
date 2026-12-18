"""Acceptance (test): cargo test --workspace, in the shared test build folder (README "How the checks run")."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402

with common.locked("test"):
    common.cargo("test", ["test", "--locked", "--workspace"], prefixes=common.TEST_INPUTS)
print("test ok")
