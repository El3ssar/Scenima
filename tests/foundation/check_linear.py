"""Acceptance (F2): every task in the milestone plan has a Linear issue recorded."""
import pathlib
import re
import sys
import tomllib

plan = tomllib.loads(pathlib.Path(".milestone/plan.toml").read_text(encoding="utf-8"))
issues = tomllib.loads(pathlib.Path("tests/foundation/linear_issues.toml").read_text(encoding="utf-8"))
tasks = {t["id"] for t in plan["tasks"]}
problems = []
if set(issues) != tasks:
    problems.append(f"issue map keys {sorted(issues)} differ from plan tasks {sorted(tasks)}")
for task, ident in issues.items():
    if not isinstance(ident, str) or not re.fullmatch(r"SCE-\d+", ident):
        problems.append(f"{task}: {ident!r} is not a Linear SCE identifier")
if len(set(issues.values())) != len(issues):
    problems.append("two tasks share one Linear issue")
if problems:
    sys.exit("\n".join(problems))
print("linear issues ok")
