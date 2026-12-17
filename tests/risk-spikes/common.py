"""Shared helpers for the risk-spikes checks."""
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
HEADINGS = ["## Question", "## Method", "## Results", "## Verdict", "## Consequences for the design"]
VERDICTS = ("Holds with changes", "Holds", "Fails")


def command(env_name, default):
    """The tool under test: the default command, or an override (used by the negative controls)."""
    value = os.environ.get(env_name)
    return shlex.split(value) if value else default


def run(argv, timeout=1800, **kw):
    proc = subprocess.run(argv, cwd=kw.pop("cwd", ROOT), capture_output=True, text=True, timeout=timeout, **kw)
    if proc.returncode != 0:
        fail(f"{' '.join(argv)} exited {proc.returncode}\n{proc.stderr[-4000:]}")
    return proc.stdout


def fail(message):
    sys.exit(f"FAIL: {message}")


def findings(default, must_mention=()):
    """Check a findings document's shape. Returns its text."""
    path = pathlib.Path(os.environ.get("SPIKE_FINDINGS", ROOT / default))
    if not path.is_file():
        fail(f"{path} is missing")
    text = path.read_text(encoding="utf-8")
    for heading in HEADINGS:
        if not re.search(rf"^{re.escape(heading)}\s*$", text, re.M):
            fail(f"{path.name}: missing heading {heading!r}")
    verdict = text.split("## Verdict", 1)[1].strip().splitlines()[0]
    if not verdict.startswith(VERDICTS):
        fail(f"{path.name}: the Verdict section must start with one of {VERDICTS}, found {verdict!r}")
    for word in must_mention:
        if word.lower() not in text.lower():
            fail(f"{path.name}: must mention {word!r}")
    return text


def json_blocks(text):
    return [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", text, re.S)]
