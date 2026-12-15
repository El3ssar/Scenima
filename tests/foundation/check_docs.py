"""Acceptance (F2): contribution docs, PR template, licences and README with the agreed content."""
import pathlib
import re
import sys


def text(name):
    p = pathlib.Path(name)
    if not p.is_file():
        sys.exit(f"missing {name}")
    return p.read_text(encoding="utf-8")


problems = []


def need(cond, msg):
    if not cond:
        problems.append(msg)


c = text("CONTRIBUTING.md")
cl = c.lower()
for word in ("foreman", "conventional commits", "squash", "docs/design.md", "cargo fmt", "cargo clippy", "cargo test"):
    need(word in cl, f"CONTRIBUTING.md does not mention {word!r}")
need(re.search(r"(?is)linear.{0,300}\b(emptied|cleared)\b.{0,300}\b(repopulated|refilled|next milestone)", c),
     "CONTRIBUTING.md does not explain that Linear is emptied and repopulated for the next milestone")
need(re.search(r"(?is)\bbranch(es)?\b.{0,200}\blinear\b|\blinear\b.{0,200}\bbranch(es)?\b", c), "CONTRIBUTING.md does not say branches come from the Linear issue")
need(re.search(r"(?is)(\bPRs?\b|\bpull requests?\b).{0,150}\b(links?|linking|references?|referencing)\b.{0,80}\b(linear|issues?)\b", c), "CONTRIBUTING.md does not say PRs link their Linear issue")

t = text(".github/pull_request_template.md")
for section in ("summary", "linear", "check", "design"):
    need(re.search(rf"(?im)^#+\s*.*{section}", t), f"PR template has no '{section}' heading")

a = text("LICENSE-APACHE")
need("Apache License" in a and "Version 2.0" in a and "TERMS AND CONDITIONS" in a, "LICENSE-APACHE is not the Apache-2.0 text")
m = text("LICENSE-MIT")
need("Permission is hereby granted, free of charge" in m, "LICENSE-MIT is not the MIT text")
need(re.search(r"(?i)copyright.*scenima contributors", m), "LICENSE-MIT copyright is not 'the Scenima contributors'")

r = text("README.md")
for needle in ("docs/design.md", "CONTRIBUTING.md", "Apache-2.0", "MIT", "cargo run -p scenima"):
    need(needle in r, f"README.md does not contain {needle!r}")
need(re.search(r"(?i)pre-alpha", r), "README.md does not state pre-alpha status")
need(re.search(r"(?i)manim", r), "README.md pitch does not mention Manim")

if problems:
    sys.exit("\n".join(problems))
print("docs ok")
