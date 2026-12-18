"""Acceptance (path): workers get the user's login PATH (README "Runtime and workers"). `scenima export` renders the
ported deck cold (it uses LaTeX) with the PATH an app opened from Finder gets, /usr/bin:/bin:/usr/sbin:/sbin, and a
login shell (a stand-in that logs its calls) that knows the checker's own PATH. The export must ask that shell and
succeed."""
import json
import os
import pathlib
import shlex
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
from common import ROOT, fail, ok  # noqa: E402

WORK = pathlib.Path(os.environ.get("WS_WORK", common.WORK))  # WS_WORK: the negative controls keep fakes out of target/
HOME = WORK / "home"                                         # shared: its runtime is reused, not its cache
FINDER_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"


def export_command():
    """The export under test. Built first, then run directly: cargo itself is not on Finder's PATH."""
    if os.environ.get("WS_EXPORT"):
        return shlex.split(os.environ["WS_EXPORT"])
    common.run(["cargo", "build", "-q", "-p", "scenima"], timeout=3600)
    meta = json.loads(common.run(["cargo", "metadata", "-q", "--format-version", "1", "--no-deps"]).stdout)
    binary = pathlib.Path(meta["target_directory"]) / "debug" / "scenima"
    if not binary.is_file():
        fail(f"cargo build -p scenima made no {binary}")
    return [str(binary), "export"]


HOME.mkdir(parents=True, exist_ok=True)
common.tool(common.RUNTIME, "install", "--home", HOME, timeout=3600)
tmp = common.tempdir("path")
fresh = tmp / "home"                                         # an empty render cache: every slide renders, with LaTeX
fresh.mkdir()
(fresh / "runtime").symlink_to(HOME / "runtime", target_is_directory=True)
deck = tmp / "defense.scn"
common.build_deck(deck)
common.tool(common.SCN_TOOL, "trust", deck, "--home", fresh)

calls = tmp / "login-shell.log"
shell = tmp / "login-shell"
shell.write_text("#!/bin/sh\n"
                 f"echo \"$*\" >> {shlex.quote(str(calls))}\n"
                 f"PATH={shlex.quote(os.environ['PATH'])}; export PATH\n"
                 "for last; do :; done\n"
                 "exec /bin/sh -c \"$last\"\n")
shell.chmod(0o755)
argv = export_command()
out = tmp / "defense.html"
env = dict(os.environ, PATH=FINDER_PATH, SHELL=str(shell))
try:
    proc = subprocess.run([*argv, str(deck), "--html", str(out), "--home", str(fresh)], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=3600)
except subprocess.TimeoutExpired:
    fail("export with Finder's PATH took longer than 3600 s")
if proc.returncode != 0:
    fail(f"export with PATH={FINDER_PATH} exited {proc.returncode} (workers need the login PATH):\n"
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
ok(f"the ported deck rendered cold and exported with Finder's PATH: {printed['videos']} videos")
common.cleanup(tmp)
print("path ok")
