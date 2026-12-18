"""Acceptance (cleanup): the risk-spikes code is gone, its findings stay, and the workspace is exactly the five crates.
Runs against the repository, or against the tree in WS_CLEANUP_ROOT (the negative controls' fake trees)."""
import json
import os
import pathlib
import sys
import tomllib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import ROOT, fail, ok, run  # noqa: E402

CRATES = {"crates/scn-core", "crates/scn-runtime", "crates/scn-media", "crates/scn-export", "crates/scenima"}
PACKAGES = {"scn-core", "scn-runtime", "scn-media", "scn-export", "scenima"}
FINDINGS = ["s1-reader.md", "s2-editor.md", "s3-worker.md", "s4-decode.md"]

override = os.environ.get("WS_CLEANUP_ROOT")
tree = pathlib.Path(override) if override else ROOT

for gone in ("spikes", "tests/risk-spikes"):
    if (tree / gone).exists():
        fail(f"{gone}/ still exists")
ok("spikes/ and tests/risk-spikes/ are gone")

missing = [name for name in FINDINGS if not (tree / "docs" / "spikes" / name).is_file()]
if missing:
    fail(f"docs/spikes/ lost {missing}")
ok(f"docs/spikes/ keeps {len(FINDINGS)} findings")

manifest = tree / "Cargo.toml"
if not manifest.is_file():
    fail("no root Cargo.toml")
members = tomllib.loads(manifest.read_text(encoding="utf-8")).get("workspace", {}).get("members", [])
normal = [m.rstrip("/").removeprefix("./") for m in members]
if len(normal) != len(set(normal)) or set(normal) != CRATES:
    fail(f"workspace members are {members}, expected exactly {sorted(CRATES)}")
ok("workspace members are the five crates")

for toml in sorted(tree.rglob("Cargo.toml")):
    rel = toml.relative_to(tree)
    if rel.parts[0] in ("target", ".git"):
        continue
    if "spikes/" in toml.read_text(encoding="utf-8", errors="replace"):
        fail(f"{rel} still mentions spikes/")
ok("no Cargo.toml mentions spikes/")

if not override:
    meta = json.loads(run(["cargo", "metadata", "--no-deps", "--format-version", "1"], timeout=600).stdout)
    names = sorted(p["name"] for p in meta["packages"])
    if set(names) != PACKAGES or len(names) != len(PACKAGES):
        fail(f"cargo metadata lists packages {names}, expected exactly {sorted(PACKAGES)}")
    ok("cargo metadata lists exactly the five packages")
    run(["sh", "tests/foundation/py.sh", "tests/foundation/check_workspace.py"], timeout=120)
    ok("the foundation workspace check passes for the five crates")
print("cleanup ok")
