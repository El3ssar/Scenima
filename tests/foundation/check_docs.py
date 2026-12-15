"""Acceptance: contribution docs, PR template, licences and README exist with the agreed content."""
import pathlib
import re
import sys

def text(name):
    p = pathlib.Path(name)
    if not p.is_file():
        sys.exit(f"missing {name}")
    return p.read_text(encoding="utf-8")

problems = []
contributing = text("CONTRIBUTING.md")
for word in ("Foreman", "Linear", "Conventional Commits", "squash", "docs/design.md",
             "cargo fmt", "cargo clippy", "cargo test"):
    if word.lower() not in contributing.lower():
        problems.append(f"CONTRIBUTING.md does not mention {word!r}")
if not re.search(r"(?i)linear[^\n]*(empt|clear)", contributing):
    problems.append("CONTRIBUTING.md does not explain that Linear is emptied after each milestone")
template = text(".github/pull_request_template.md")
if not re.search(r"(?i)linear", template):
    problems.append("PR template has no Linear issue field")
if not re.search(r"(?i)(check|test)", template):
    problems.append("PR template has no checks section")
if "Apache License" not in text("LICENSE-APACHE") or "Version 2.0" not in text("LICENSE-APACHE"):
    problems.append("LICENSE-APACHE is not the Apache-2.0 text")
if "Permission is hereby granted, free of charge" not in text("LICENSE-MIT"):
    problems.append("LICENSE-MIT is not the MIT text")
readme = text("README.md")
for needle in ("docs/design.md", "CONTRIBUTING.md", "Apache-2.0", "MIT"):
    if needle not in readme:
        problems.append(f"README.md does not reference {needle}")
if problems:
    sys.exit("\n".join(problems))
print("docs ok")
