"""Acceptance (F1): CI workflow enforces fmt, clippy and tests on macos-latest and ubuntu-latest.

Stdlib only. Parses the block-style YAML subset GitHub workflows use. Usage: check_ci.py [path]
"""
import pathlib
import re
import sys

path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows/ci.yml")
if not path.is_file():
    sys.exit(f"missing {path}")


def strip(line):
    out, quote = [], None
    for i, c in enumerate(line):
        if quote:
            if c == quote:
                quote = None
        elif c in "'\"":
            quote = c
        elif c == "#" and (i == 0 or line[i - 1].isspace()):
            break
        out.append(c)
    line = "".join(out).rstrip()
    # YAML treats a quoted key like "if": the same as if:, so unquote keys before checking.
    return re.sub(r"""^(\s*(?:-\s*)?)(["'])([^"']+)\2(\s*:)""", r"\1\3\4", line)


raw = path.read_text(encoding="utf-8")
if "\t" in raw:
    sys.exit("tabs are not allowed in ci.yml")
# Structural lines only: block-scalar contents (after `key: |` or `key: >`) are text, not keys,
# so they are dropped before any key lookup.
lines, block_indent = [], None
for raw_line in raw.splitlines():
    if not raw_line.strip():
        continue
    indent = len(raw_line) - len(raw_line.lstrip(" "))
    if block_indent is not None:
        if indent > block_indent:
            continue
        block_indent = None
    line = strip(raw_line)
    if not line.strip():
        continue
    lines.append(line)
    if re.search(r":\s*[|>][+-]?\d*\s*$", line):
        # Content must be indented past the key itself; for `- key: |` that is past the dash.
        dash = re.match(r"^\s*-\s+", line)
        block_indent = len(dash.group(0)) if dash else indent
text = "\n".join(lines)


def ind(l):
    return len(l) - len(l.lstrip(" "))


def children(i):
    """Lines nested under line i."""
    base, out = ind(lines[i]), []
    for l in lines[i + 1:]:
        if ind(l) <= base:
            break
        out.append(l)
    return out


def find(key, level=None, within=None):
    src = lines if within is None else within
    for i, l in enumerate(src):
        if re.match(rf"^\s*{re.escape(key)}\s*:", l) and (level is None or ind(l) == level):
            j = lines.index(l) if within is None else None
            return l, (children(j) if j is not None else _children_in(src, i))
    return None, None


def _children_in(src, i):
    base, out = ind(src[i]), []
    for l in src[i + 1:]:
        if ind(l) <= base:
            break
        out.append(l)
    return out


def direct(body, key):
    """The child block of `key` among the direct keys of body (its shallowest lines), else None."""
    if not body:
        return None
    level = min(ind(l) for l in body)
    for i, l in enumerate(body):
        if ind(l) == level and re.match(rf"^\s*{re.escape(key)}\s*:", l):
            return _children_in(body, i)
    return None


def value(l):
    return l.split(":", 1)[1].strip()


def flow_list(v):
    m = re.fullmatch(r"\[(.*)\]", v)
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip()] if m else None


def seq(body):
    items = [l.strip()[1:].strip().strip("'\"") for l in body if l.strip().startswith("-")]
    return items


problems = []

# Triggers
on_line, on_body = find("on", level=0)
if on_line is None:
    problems.append("no top-level on:")
else:
    if not any(re.match(r"^\s*pull_request\s*:", l) for l in on_body):
        problems.append("no pull_request trigger")
    push_line, push_body = find("push", within=on_body)
    if push_line is None:
        problems.append("no push trigger")
    else:
        b_line, b_body = find("branches", within=push_body)
        branches = None
        if b_line is not None:
            branches = flow_list(value(b_line)) if value(b_line) else seq(b_body)
        if branches != ["main"]:
            problems.append(f"push branches must be exactly [main], got {branches}")

# Trigger filters: push may only have branches; pull_request has no filters
if on_line is not None:
    for trig in ("push", "pull_request"):
        t_line, t_body = find(trig, within=on_body)
        if t_line is None:
            continue
        keys = [re.match(r"^\s*([\w-]+)\s*:", l).group(1) for l in t_body
                if re.match(r"^\s*[\w-]+\s*:", l) and ind(l) == min(ind(x) for x in t_body)] if t_body else []
        allowed = ["branches"] if trig == "push" else []
        if value(t_line) not in ("", "{}") or any(k not in allowed for k in keys):
            problems.append(f"{trig} trigger may not have filters other than {allowed or 'none'}")
    other = [re.match(r"^\s*([\w-]+)", l).group(1) for l in on_body
             if on_body and ind(l) == min(ind(x) for x in on_body)]
    if sorted(other) != ["pull_request", "push"]:
        problems.append(f"triggers must be exactly push and pull_request, got {other}")

# Exactly one job, holding everything; no overrides
j_line, j_body = find("jobs", level=0)
jobs = []
if j_body:
    jl = min(ind(l) for l in j_body)
    jobs = [l.strip().rstrip(":") for l in j_body if ind(l) == jl]
    job_body = _children_in(j_body, 0)
    kl = min((ind(l) for l in job_body), default=jl + 2)
    job_keys = [re.match(r"^\s*([\w-]+)\s*:", l).group(1) for l in job_body
                if ind(l) == kl and re.match(r"^\s*[\w-]+\s*:", l)]
    if "if" in job_keys:
        problems.append("the job must not be conditional")
if len(jobs) != 1:
    problems.append(f"exactly one job is required, got {jobs}")
for bad in ("include", "exclude", "defaults", "shell", "working-directory", "paths", "paths-ignore", "branches-ignore", "types"):
    if re.search(rf"(?m)^\s*(-\s*)?{bad}\s*:", text):
        problems.append(f"'{bad}' is not allowed")

# Permissions: every permissions block must be exactly contents: read
perm_lines = [i for i, l in enumerate(lines) if re.match(r"^\s*permissions\s*:", l)]
if not any(ind(lines[i]) == 0 for i in perm_lines):
    problems.append("no top-level permissions")
for i in perm_lines:
    v = value(lines[i])
    body = [l.strip() for l in children(i)]
    ok = (v == "" and body == ["contents: read"]) or v in ("{contents: read}", "{ contents: read }")
    if not ok:
        problems.append(f"permissions must be exactly contents: read (line: {lines[i].strip()})")

if "continue-on-error" in text:
    problems.append("continue-on-error is not allowed")

# Matrix: os must come from the job's strategy.matrix, not from any other os key
oses, os_line = None, None
if j_body and len(jobs) == 1:
    matrix = direct(direct(job_body, "strategy"), "matrix")
    if matrix:
        level = min(ind(l) for l in matrix)
        for i, l in enumerate(matrix):
            if ind(l) == level and re.match(r"^\s*os\s*:", l):
                os_line, os_body = l, _children_in(matrix, i)
                break
if os_line is not None:
    oses = flow_list(value(os_line)) if value(os_line) else seq(os_body)
if sorted(oses or []) != ["macos-latest", "ubuntu-latest"]:
    problems.append(f"strategy.matrix.os must be exactly macos-latest and ubuntu-latest, got {oses}")
if not re.search(r"(?m)^\s*runs-on\s*:\s*\$\{\{\s*matrix\.os\s*\}\}\s*$", text):
    problems.append("job must run on ${{ matrix.os }}")

# Steps
steps = []
for i, l in enumerate(lines):
    if re.match(r"^\s*steps\s*:\s*$", l):
        body = children(i)
        if not body:
            continue
        item_indent = ind(body[0])
        cur = None
        for b in body:
            if ind(b) == item_indent and b.strip().startswith("-"):
                cur = [b]
                steps.append(cur)
            elif cur is not None:
                cur.append(b)
step_texts = ["\n".join(s) for s in steps]

required = {
    "fmt": r"cargo fmt --all --check",
    "clippy": r"cargo clippy --workspace --all-targets -- -D warnings",
    "test": r"cargo test --workspace",
}
for name, cmd in required.items():
    found = [s for s in step_texts if re.search(r"(?m)^\s*(-\s*)?run\s*:\s*" + re.escape(cmd) + r"\s*$", s)]
    if not found:
        problems.append(f"no step that runs exactly `{cmd}`")
        continue
    for s in found:
        if re.search(r"(?m)^\s*(-\s*)?if\s*:", s):
            problems.append(f"{name} step must not be conditional")
for s in step_texts:
    if any(cmd in s for cmd in required.values()) and re.search(r"\|\||;\s*true\b|set\s+\+e|exit\s+0", s):
        problems.append("check steps must not swallow failures (||, ; true, set +e, exit 0)")
        break

apt = [s for s in step_texts if "apt-get install" in s]
if not apt:
    problems.append("no apt-get install step")
for s in apt:
    if not re.search(r"(?m)^\s*(-\s*)?if\s*:\s*(runner\.os\s*==\s*'Linux'|matrix\.os\s*==\s*'ubuntu-latest')\s*$", s):
        problems.append("apt-get step must be Linux-only")
    for pkg in ("libxkbcommon", "fontconfig"):
        if pkg not in s:
            problems.append(f"apt-get step does not install {pkg}")

metal = [st for st in step_texts if re.search(r"(?m)^\s*(-\s*)?run\s*:\s*(xcrun -f metal >/dev/null 2>&1 \|\| )?xcodebuild -downloadComponent MetalToolchain\s*$", st)]
if not metal or not re.search(r"(?m)^\s*(-\s*)?if\s*:\s*runner\.os\s*==\s*'macOS'\s*$", metal[0]):
    problems.append("no macOS-only step that runs `xcodebuild -downloadComponent MetalToolchain` (optionally after an xcrun -f metal || guard)")
if not re.search(r"Swatinem/rust-cache@|actions/cache@", text):
    problems.append("no cargo cache")
if not (re.search(r"(?m)^\s*(-\s*)?uses\s*:\s*actions-rust-lang/setup-rust-toolchain@", text)
        or re.search(r"(?m)^\s*(-\s*)?run\s*:\s*rustup (show|toolchain install)\s*$", text)):
    problems.append("toolchain is not taken from rust-toolchain.toml (use rustup show or setup-rust-toolchain)")
if re.search(r"nightly", text):
    problems.append("nightly is not allowed")

if problems:
    sys.exit(f"{path}: " + "; ".join(dict.fromkeys(problems)))
print(f"{path} ok")
