"""Acceptance (F1): the CI workflow structure. Stdlib only; comments are stripped first."""
import pathlib
import re
import sys

path = pathlib.Path(".github/workflows/ci.yml")
if not path.is_file():
    sys.exit("missing .github/workflows/ci.yml")


def strip(line):
    # Drop comments that are not inside quotes.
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
    return "".join(out).rstrip()


lines = [strip(l) for l in path.read_text(encoding="utf-8").splitlines()]
lines = [l for l in lines if l.strip()]
text = "\n".join(lines)


def indent(l):
    return len(l) - len(l.lstrip(" "))


def block(key, start=0, level=None):
    """Lines nested under the first `key:` at the given indent (any indent if None)."""
    for i in range(start, len(lines)):
        l = lines[i]
        if re.match(rf"^\s*['\"]?{re.escape(key)}['\"]?\s*:", l) and (level is None or indent(l) == level):
            base = indent(l)
            body = [l.split(":", 1)[1].strip()]
            for m in lines[i + 1:]:
                if indent(m) <= base:
                    break
                body.append(m)
            return body
    return None


problems = []
on = block("on", level=0)
if on is None:
    problems.append("no top-level 'on:'")
else:
    on_text = "\n".join(on)
    if not re.search(r"(?m)^\s*pull_request\s*:", on_text) and "pull_request" not in on[0]:
        problems.append("no pull_request trigger")
    push = None
    for i, l in enumerate(on):
        if re.match(r"^\s*push\s*:", l):
            base = indent(l)
            push = [m for m in on[i + 1:] if indent(m) > base]
            # cut at next sibling
            cut = []
            for m in on[i + 1:]:
                if indent(m) <= base:
                    break
                cut.append(m)
            push = cut
            break
    if push is None:
        problems.append("no push trigger")
    else:
        branches = "\n".join(push)
        if not re.search(r"branches\s*:", branches) or not re.search(r"(?m)(\[\s*['\"]?main['\"]?\s*\]|^\s*-\s*['\"]?main['\"]?\s*$)", branches):
            problems.append("push trigger is not limited to branch main")

perms = block("permissions", level=0)
if perms is None:
    problems.append("no top-level permissions")
else:
    entries = [p.strip() for p in perms[1:]]
    if perms[0] and perms[0] not in ("{contents: read}",):
        problems.append("top-level permissions must be exactly contents: read")
    elif not perms[0] and entries != ["contents: read"]:
        problems.append("top-level permissions must be exactly contents: read")

if "continue-on-error" in text:
    problems.append("continue-on-error is not allowed")

matrix_os = re.search(r"(?ms)^\s*os\s*:\s*(\[.*?\]|\n(?:\s*-\s*.*\n?)+)", text + "\n")
if not matrix_os or "macos-" not in matrix_os.group(1) or "ubuntu-" not in matrix_os.group(1):
    problems.append("matrix 'os' must list a macos and an ubuntu runner")
if not re.search(r"runs-on\s*:\s*\$\{\{\s*matrix\.os\s*\}\}", text):
    problems.append("job must run on matrix.os")

steps = {
    "fmt": r"cargo\s+fmt\s+--all\s+--check",
    "clippy": r"cargo\s+clippy\s+--workspace\s+--all-targets\s+--\s+-D\s+warnings",
    "test": r"cargo\s+test\s+--workspace",
}
for name, pattern in steps.items():
    if not re.search(r"(?m)^\s*(-\s*)?run\s*:.*" + pattern, text) and not re.search(r"(?ms)run\s*:\s*\|[^\n]*\n(?:\s+.*\n)*?\s+" + pattern, text + "\n"):
        problems.append(f"no run step for {name}")

if not re.search(r"(?ms)if\s*:[^\n]*(runner\.os\s*==\s*['\"]Linux['\"]|matrix\.os\s*==\s*['\"]ubuntu)[^\n]*\n(?:.*\n){0,6}?.*apt-get\s+install", text + "\n") \
        and not re.search(r"(?ms)apt-get\s+install(?:.*\n){0,6}?.*if\s*:[^\n]*(Linux|ubuntu)", text + "\n"):
    problems.append("no Linux-only apt-get install step")
if not re.search(r"Swatinem/rust-cache|actions/cache", text):
    problems.append("no cargo cache")
if not re.search(r"actions-rust-lang/setup-rust-toolchain|rustup\s+show|rust-toolchain\.toml", text):
    problems.append("toolchain is not taken from rust-toolchain.toml")
if re.search(r"toolchain\s*:\s*['\"]?nightly", text):
    problems.append("nightly toolchain is not allowed")

if problems:
    sys.exit("ci.yml: " + "; ".join(problems))
print("ci.yml ok")
