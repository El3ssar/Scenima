"""Acceptance: the CI workflow runs fmt, clippy and tests on macOS and Linux for PRs and main."""
import pathlib
import re
import sys

path = pathlib.Path(".github/workflows/ci.yml")
if not path.is_file():
    sys.exit("missing .github/workflows/ci.yml")
text = path.read_text(encoding="utf-8")
required = {
    "pull_request trigger": r"(?m)^\s*pull_request\s*:",
    "push trigger": r"(?m)^\s*push\s*:",
    "main branch": r"\bmain\b",
    "macOS runner": r"\bmacos-(latest|\d+)\b",
    "Linux runner": r"\bubuntu-(latest|\d+\.\d+)\b",
    "fmt check": r"cargo\s+fmt\s+--all\s+--check",
    "clippy deny warnings": r"cargo\s+clippy\s+--workspace\s+--all-targets\s+--\s+-D\s+warnings",
    "tests": r"cargo\s+test\s+--workspace",
}
missing = [name for name, pattern in required.items() if not re.search(pattern, text)]
if re.search(r"continue-on-error\s*:\s*true", text):
    missing.append("no continue-on-error")
if missing:
    sys.exit("ci.yml is missing: " + ", ".join(missing))
print("ci.yml ok")
