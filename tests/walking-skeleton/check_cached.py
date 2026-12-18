"""Acceptance (cached): opening a trusted deck whose renders are all cached starts no worker and is ready within 3 s
(README "App automation"). The real app opens the ported deck twice: the first time it renders (deck_ready), the
second time everything is cached. Opens windows."""
import json
import os
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
from common import ROOT, fail, ok  # noqa: E402

WORK = pathlib.Path(os.environ.get("WS_WORK", common.WORK))  # WS_WORK: the negative controls keep fakes out of target/
HOME = WORK / "cached-home"                                  # its runtime is reused between runs
OUT = WORK / "cached"
APP = common.command(*common.APP)
LONG = 1_500_000                                             # ms: the first open installs the runtime and renders
BUDGET = 3.0                                                 # s from deck_opened to deck_ready when all is cached


def automate(name, actions):
    """Run the app; returns [(seconds since start, event)...], timed as each line arrives."""
    script = OUT / f"{name}.json"
    script.write_text(json.dumps(actions, indent=2))
    start = time.monotonic()
    proc = subprocess.Popen([*APP, "--automation", str(script)], cwd=ROOT, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, env=dict(os.environ, SCENIMA_HOME=str(HOME)))
    events = []
    for line in proc.stdout:
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            fail(f"{name}: not a JSON line on stdout: {line[:200]!r}")
        if not isinstance(event, dict) or "event" not in event:
            fail(f"{name}: not an event: {event}")
        if event["event"] == "error":
            fail(f"{name}: the app reported an error: {event.get('message')}")
        events.append((time.monotonic() - start, event))
    try:
        stderr = proc.communicate(timeout=3600)[1]
    except subprocess.TimeoutExpired:
        proc.kill()
        fail(f"{name}: the app did not exit")
    if proc.returncode != 0:
        fail(f"{name}: the app exited {proc.returncode}\n{stderr[-3000:]}")
    return events


def at(events, kind, what):
    found = [t for t, e in events if e["event"] == kind]
    if not found:
        fail(f"{what}: no {kind} event (events: {[e['event'] for _, e in events]})")
    return found[0]


OUT.mkdir(parents=True, exist_ok=True)
HOME.mkdir(parents=True, exist_ok=True)
deck = OUT / "defense.scn"
deck.unlink(missing_ok=True)
common.build_deck(deck)
common.tool(common.SCN_TOOL, "trust", deck, "--home", HOME)

first = automate("first-open", [{"open": str(deck)}, {"wait_for": "deck_ready", "timeout_ms": LONG}, {"quit": True}])
at(first, "deck_ready", "first open")
ok("first open: the deck rendered and said deck_ready")

again = automate("cached-open", [{"open": str(deck)}, {"wait_for": "frame_shown", "timeout_ms": 60000},
                                 {"wait_for": "deck_ready", "timeout_ms": 60000}, {"quit": True}])
workers = [e for _, e in again if e["event"] == "worker_started"]
if workers:
    fail(f"cached open: a worker started ({workers[0]}); every render was cached")
opened = at(again, "deck_opened", "cached open")
shown = at(again, "frame_shown", "cached open")
ready = at(again, "deck_ready", "cached open")
png = pathlib.Path(next(e for _, e in again if e["event"] == "frame_shown").get("png") or "")
if not png.is_file():
    fail(f"cached open: frame_shown png {png} does not exist")
if common.image(png).shape[:2] != (1080, 1920):
    fail("cached open: the frame shown is not 1920x1080")
if ready - opened > BUDGET or shown - opened > BUDGET:
    fail(f"cached open: frame after {shown - opened:.2f} s and deck_ready after {ready - opened:.2f} s from "
         f"deck_opened, budget {BUDGET} s")
ok(f"cached open: no worker, frame after {shown - opened:.2f} s, deck_ready after {ready - opened:.2f} s")
print("cached ok")
