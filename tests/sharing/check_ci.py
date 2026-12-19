"""Acceptance (ci, S1): the GitHub CI workflow (.github/workflows/ci.yml, README "CI") still runs fmt, clippy and
tests on macOS and Linux with a cargo cache, skips runs whose changes are only docs, Markdown, the Foreman plan or
check specs, and cancels a superseded run of the same branch or pull request. The path filters are evaluated with
GitHub's glob rules on sample change sets. Usage: check_ci.py [path]"""
import pathlib
import re
import sys

import yaml

path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows/ci.yml")
if not path.is_file():
    sys.exit(f"FAIL: missing {path}")
try:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
except yaml.YAMLError as e:
    sys.exit(f"FAIL: {path} is not YAML: {e}")
if not isinstance(data, dict):
    sys.exit(f"FAIL: {path} is not a mapping")
problems = []

# ── path filters, by GitHub's rules ────────────────────────────────────────────────────────────────────────
SKIP = [["docs/design.md"], ["README.md"], ["crates/scn-core/NOTES.md"], ["docs/spikes/s1-reader.md"],
        [".milestone/plan.toml", ".milestone/roadmap.toml"], ["tests/sharing/README.md"],
        ["tests/sharing/check_app.py", "tests/sharing/fakes/fake_app.py"], ["CONTRIBUTING.md", "docs/design.md"],
        ["tests/foundation/check_ci.py"], ["tests/risk-spikes/check_worker.py"],
        ["tests/walking-skeleton/check_app.py", "tests/walking-skeleton/fakes/fake_app.py",
         "tests/walking-skeleton/negative/app.sh", "tests/walking-skeleton/negative_controls.sh"]]
RUN = [["crates/scn-core/src/lib.rs"], ["Cargo.lock"], ["Cargo.toml"], ["rust-toolchain.toml"],
       ["python/scenima/scenima/stage.py"], ["python/runtime/uv.lock"], ["examples/defense/slides/optima.py"],
       [".github/workflows/ci.yml"], ["tests/walking-skeleton/fixtures/hello.py"], ["docs/design.md", "crates/scenima/src/app.rs"],
       ["crates/scn-export/src/player.js"], ["tests/walking-skeleton/fixtures/reference/optima.rows1.png"],
       ["tests/walking-skeleton/fixtures/format-deck/slides/alpha.py"]]


def glob(pattern):
    """GitHub filter glob: * any characters but /, ** any characters, ? one character, [..] a class."""
    out, i = "", 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**", i):
            out += ".*"
            i += 2
            if pattern.startswith("/", i):
                out = out[:-2] + "(?:.*/)?"
                i += 1
            continue
        out += {"*": "[^/]*", "?": "[^/]"}.get(c) or (c if c in "[]-" else re.escape(c))
        i += 1
    return re.compile(out + r"\Z")


def matches(patterns, name):
    """For `paths`: the last matching pattern wins, and a leading ! excludes."""
    hit = False
    for p in patterns:
        neg = p.startswith("!")
        if glob(p[1:] if neg else p).match(name):
            hit = not neg
    return hit


def runs(trigger, files):
    if not isinstance(trigger, dict):
        return True
    if "paths" in trigger and "paths-ignore" in trigger:
        problems.append("a trigger has both paths and paths-ignore (GitHub rejects that)")
        return True
    if "paths" in trigger:
        return any(matches(list(trigger["paths"]), f) for f in files)
    if "paths-ignore" in trigger:
        return not all(any(glob(p).match(f) for p in trigger["paths-ignore"]) for f in files)
    return True


on = data.get("on", data.get(True))
if not isinstance(on, dict) or sorted(on) != ["pull_request", "push"]:
    problems.append(f"triggers must be exactly push and pull_request, got {on!r}")
else:
    push = on["push"] if isinstance(on["push"], dict) else {}
    if push.get("branches") != ["main"]:
        problems.append(f"push branches must be exactly [main], got {push.get('branches')!r}")
    for name, trigger in on.items():
        allowed = {"branches", "paths", "paths-ignore"} if name == "push" else {"paths", "paths-ignore"}
        if isinstance(trigger, dict) and set(trigger) - allowed:
            problems.append(f"{name} may only have {sorted(allowed)}, got {sorted(trigger)}")
        for files in SKIP:
            if runs(trigger, files):
                problems.append(f"{name}: a change of only {files} still runs CI")
        for files in RUN:
            if not runs(trigger, files):
                problems.append(f"{name}: a change of {files} skips CI")

# ── concurrency ────────────────────────────────────────────────────────────────────────────────────────────
conc = data.get("concurrency")
if not isinstance(conc, dict):
    problems.append("no top-level concurrency with a group and cancel-in-progress")
else:
    group = str(conc.get("group", ""))
    if "github.workflow" not in group or not re.search(r"github\.(ref|head_ref)\b", group):
        problems.append(f"concurrency.group must name the workflow and the branch or pull request: {group!r}")
    cancel = conc.get("cancel-in-progress")
    if cancel is not True and not (isinstance(cancel, str) and "${{" in cancel):
        problems.append(f"concurrency.cancel-in-progress must be true (or an expression): {cancel!r}")

# ── the job ────────────────────────────────────────────────────────────────────────────────────────────────
if data.get("permissions") != {"contents": "read"}:
    problems.append(f"top-level permissions must be exactly contents: read, got {data.get('permissions')!r}")
jobs = data.get("jobs")
if not isinstance(jobs, dict) or len(jobs) != 1:
    problems.append(f"exactly one job is required, got {list(jobs or {})}")
else:
    job = next(iter(jobs.values()))
    if "if" in job or "continue-on-error" in job:
        problems.append("the job must not be conditional or continue on error")
    if "permissions" in job and job["permissions"] != {"contents": "read"}:
        problems.append("job permissions must be exactly contents: read")
    matrix = (job.get("strategy") or {}).get("matrix") or {}
    if sorted(matrix.get("os") or []) != ["macos-latest", "ubuntu-latest"] or set(matrix) - {"os"}:
        problems.append(f"strategy.matrix must be exactly os: [macos-latest, ubuntu-latest], got {matrix!r}")
    if str(job.get("runs-on", "")).replace(" ", "") != "${{matrix.os}}":
        problems.append("the job must run on ${{ matrix.os }}")
    steps = job.get("steps") or []
    runs_ = [(s.get("run") or "").strip() for s in steps if isinstance(s, dict)]
    uses = [str(s.get("uses", "")) for s in steps if isinstance(s, dict)]
    for cmd in ("cargo fmt --all --check", "cargo clippy --workspace --all-targets -- -D warnings",
                "cargo test --workspace"):
        found = [s for s in steps if isinstance(s, dict) and (s.get("run") or "").strip() == cmd]
        if not found:
            problems.append(f"no step that runs exactly `{cmd}`")
        elif any("if" in s or s.get("continue-on-error") for s in found):
            problems.append(f"`{cmd}` must not be conditional or continue on error")
    if any("cargo" in r and re.search(r"\|\||;\s*true\b|set\s+\+e|exit\s+0", r) for r in runs_):
        problems.append("cargo steps must not swallow failures (||, ; true, set +e, exit 0)")
    if not any(u.startswith(("Swatinem/rust-cache@", "actions/cache@")) for u in uses):
        problems.append("no cargo cache (Swatinem/rust-cache or actions/cache)")
    if not any(re.fullmatch(r"rustup (show|toolchain install)", r) for r in runs_) and \
            not any(u.startswith("actions-rust-lang/setup-rust-toolchain@") for u in uses):
        problems.append("the toolchain is not taken from rust-toolchain.toml")
    apt = [s for s in steps if isinstance(s, dict) and "apt-get install" in (s.get("run") or "")]
    if not apt or any(str(s.get("if", "")).replace('"', "'") not in ("runner.os == 'Linux'", "matrix.os == 'ubuntu-latest'")
                      for s in apt):
        problems.append("a Linux-only apt-get install step is required (GPUI's system libraries)")
    metal = [s for s in steps if isinstance(s, dict) and "MetalToolchain" in (s.get("run") or "")]
    if not metal or any(str(s.get("if", "")).replace('"', "'") != "runner.os == 'macOS'" for s in metal):
        problems.append("a macOS-only Metal toolchain step is required")
if "nightly" in path.read_text(encoding="utf-8"):
    problems.append("nightly is not allowed")

if problems:
    sys.exit(f"FAIL: {path}: " + "; ".join(dict.fromkeys(problems)))
print(f"ok: {path}: fmt, clippy and tests on macOS and Linux, cached; {len(SKIP)} docs-or-spec-only change sets "
      f"skipped, {len(RUN)} code change sets run; superseded runs cancelled")
print("ci ok")
