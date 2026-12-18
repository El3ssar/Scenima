"""Acceptance (cached, W3): opening a deck whose renders are all cached starts no worker and is ready within 3 s
(README "App automation"). The real app opens the ported deck twice: the first time it renders what the shared cache
lacks (deck_ready), the second time everything is cached. Opens windows."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
from common import fail, ok  # noqa: E402

HOME = common.private_home("cached")                         # the shared runtime and warm cache, its own known.json
OUT = common.tempdir("cached")
LONG = 600_000                                               # ms: the first open renders what the cache lacks
BUDGET = 3.0                                                 # s from deck_opened to deck_ready when all is cached


def at(events, kind, what):
    found = [t for t, e in events if e["event"] == kind]
    if not found:
        fail(f"{what}: no {kind} event (events: {[e['event'] for _, e in events]})")
    return found[0]


deck = OUT / "defense.scn"
common.build_deck(deck)

first = common.automate("first-open", [{"open": str(deck)}, {"wait_for": "deck_ready", "timeout_ms": LONG},
                                      {"quit": True}], HOME, folder=OUT, timed=True)
at(first, "deck_ready", "first open")
ok("first open: the deck rendered and said deck_ready")

again = common.automate("cached-open", [{"open": str(deck)}, {"wait_for": "frame_shown", "timeout_ms": 60000},
                                        {"wait_for": "deck_ready", "timeout_ms": 60000}, {"quit": True}],
                        HOME, folder=OUT, timed=True)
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
common.cleanup(OUT, HOME.parent)
print("cached ok")
