"""Acceptance (cold, W2-W4): the one check that renders the ported deck cold. `scenima export` runs in a home with no
runtime and no cache, so it installs the runtime with uv (from uv's warm cache) and renders every final clip of the
ported deck (it uses LaTeX), with the PATH an app opened from Finder gets, /usr/bin:/bin:/usr/sbin:/sbin, no
SCENIMA_UV, and a login shell (a stand-in that logs its calls) that knows the checker's own PATH (README "Runtime and
workers"). The export must ask that shell and succeed."""
import json
import os
import pathlib
import shlex
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
from common import ROOT, fail, ok  # noqa: E402

FINDER_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"


tmp = common.tempdir("path")
fresh = tmp / "home"                    # no runtime, no cache: uv installs (from setup.sh's warm uv cache), LaTeX renders
fresh.mkdir()
deck = tmp / "defense.scn"
common.build_deck(deck)

calls = tmp / "login-shell.log"
shell = tmp / "login-shell"
shell.write_text("#!/bin/sh\n"
                 f"echo \"$*\" >> {shlex.quote(str(calls))}\n"
                 f"PATH={shlex.quote(os.environ['PATH'])}; export PATH\n"
                 "for last; do :; done\n"
                 "exec /bin/sh -c \"$last\"\n")
shell.chmod(0o755)
argv = common.command(*common.EXPORT)    # run directly: cargo itself is not on Finder's PATH
out = tmp / "defense.html"
env = dict(os.environ, PATH=FINDER_PATH, SHELL=str(shell))
env.pop("SCENIMA_UV", None)
env.pop("SCENIMA_HOME", None)
try:
    proc = subprocess.run([*argv, str(deck), "--html", str(out), "--home", str(fresh)], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=3600)
except subprocess.TimeoutExpired:
    fail("export with Finder's PATH took longer than 3600 s")
if proc.returncode != 0:
    fail(f"export with PATH={FINDER_PATH} exited {proc.returncode} (uv and the workers need the login PATH):\n"
         f"{proc.stderr[-3000:]}")
if not calls.is_file() or "-l -c" not in calls.read_text():
    fail(f"the export never ran the login shell (\"$SHELL\" -l -c ...): {calls.read_text() if calls.is_file() else ''}")
ok(f"the login shell was asked for PATH ({len(calls.read_text().splitlines())} call(s))")
try:
    printed = json.loads(proc.stdout)
except json.JSONDecodeError:
    fail(f"export printed no single JSON value:\n{proc.stdout[-2000:]}")
if not out.is_file() or not isinstance(printed, dict) or not printed.get("videos"):
    fail(f"export printed {printed} and wrote {'a file' if out.is_file() else 'nothing'}")
if not (fresh / "runtime").is_dir() or not (fresh / "cache").is_dir():
    fail(f"the export left no runtime/ and cache/ in the empty home {fresh}: it did not install and render")
ok(f"the runtime installed and the ported deck rendered cold with Finder's PATH: {printed['videos']} videos")
common.cleanup(tmp)
print("cold ok")
