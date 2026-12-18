"""Acceptance (F1): workspace shape — five crates, edition 2024, pinned toolchain, gpui pinned and app-only."""
import pathlib
import re
import sys
import tomllib


def load(name):
    p = pathlib.Path(name)
    if not p.is_file():
        sys.exit(f"missing {name}")
    return tomllib.loads(p.read_text(encoding="utf-8"))


problems = []
root = load("Cargo.toml")
ws = root.get("workspace")
if not isinstance(ws, dict):
    sys.exit("Cargo.toml has no [workspace]")
expected = ["scenima", "scn-core", "scn-export", "scn-media", "scn-runtime"]
crates = sorted(p.parent.name for p in pathlib.Path("crates").glob("*/Cargo.toml"))
if crates != expected:
    problems.append(f"expected exactly {expected}, found {crates}")
members = ws.get("members", [])
if sorted(members) != [f"crates/{name}" for name in expected]:
    problems.append(f"workspace members must be exactly the five crates, got {members}")
if "package" in root:
    problems.append("the root Cargo.toml must not define a [package]")

ws_edition = ws.get("package", {}).get("edition")
manifests = {}
for name in expected:
    m = load(f"crates/{name}/Cargo.toml")
    manifests[name] = m
    ed = m.get("package", {}).get("edition")
    if ed == {"workspace": True}:
        ed = ws_edition
    if ed != "2024":
        problems.append(f"{name} edition is {ed!r}, expected '2024'")

tc = load("rust-toolchain.toml").get("toolchain", {})
channel = str(tc.get("channel", ""))
if not (channel == "stable" or re.fullmatch(r"1\.\d+(\.\d+)?", channel)):
    problems.append(f"toolchain channel {channel!r} is not stable")
if not {"rustfmt", "clippy"} <= set(tc.get("components", [])):
    problems.append("toolchain components must include rustfmt and clippy")

gpui = ws.get("dependencies", {}).get("gpui")
version = gpui if isinstance(gpui, str) else (gpui or {}).get("version") if isinstance(gpui, dict) else None
if not (isinstance(version, str) and re.fullmatch(r"=\d+\.\d+\.\d+.*", version)):
    problems.append("workspace.dependencies.gpui must be pinned exactly (=x.y.z)")


def uses_gpui(m):
    for section in ("dependencies", "dev-dependencies", "build-dependencies"):
        if "gpui" in m.get(section, {}):
            return True
    for target in m.get("target", {}).values():
        for section in ("dependencies", "dev-dependencies", "build-dependencies"):
            if "gpui" in target.get(section, {}):
                return True
    return False


if manifests["scenima"].get("dependencies", {}).get("gpui") != {"workspace": True}:
    problems.append("crates/scenima must use gpui = { workspace = true }")
for name, manifest in manifests.items():
    if name != "scenima" and uses_gpui(manifest):
        problems.append(f"crates/{name} must not depend on gpui")

lock = pathlib.Path("Cargo.lock")
if not lock.is_file() or 'name = "gpui"' not in lock.read_text(encoding="utf-8"):
    problems.append("Cargo.lock missing or does not lock gpui")

sources = pathlib.Path("crates/scn-core/src").rglob("*.rs")
src = "\n".join(path.read_text(encoding="utf-8") for path in sources if path.is_file())
if not re.search(r"(?m)^\s*pub\s+fn\s+\w+", src):
    problems.append("scn-core has no public function")
if not re.search(r"#\[test\]", src):
    problems.append("scn-core has no unit test")

if problems:
    sys.exit("\n".join(problems))
print("workspace ok")
