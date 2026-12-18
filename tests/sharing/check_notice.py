"""Acceptance (notice, S3): there is no trust gate. A deck made elsewhere opens, runs its code (a worker starts) and
renders at once, presents and exports; the first time a home opens it the app shows a one-time, non-blocking notice
(README "Opening decks") that a Dismiss button closes; the deck id goes into HOME/known.json, so the notice never
shows again for that deck there, not even after its code changed. A deck made in the app never shows it. Opens
windows; the present step goes full screen on the first display. The deck's slide carries a unique comment, so its
renders are never cached and need a worker."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
from common import fail, ok, only, none  # noqa: E402

TEXT = "This deck runs Python code on this Mac. Open decks only from people you trust."
LONG = 600_000


def known(home):
    path = home / "known.json"
    if not path.is_file():
        return None
    try:
        ids = json.loads(path.read_text())
    except ValueError:
        fail(f"{path} is not JSON")
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        fail(f"{path} must be a JSON array of deck ids, got {ids!r}")
    if ids != sorted(set(ids)):
        fail(f"{path} must be sorted and without duplicates: {ids}")
    return ids


tmp = common.tempdir("notice")
home = common.private_home("notice")
deck = tmp / "elsewhere.scn"
common.tool(common.SCN_TOOL, "create", deck, "--title", "Made elsewhere")
common.tool(common.SCN_TOOL, "import-slide", deck, common.nonce_slide(tmp))
deck_id = common.tool(common.SCN_TOOL, "info", deck)["deck_id"]
display = common.displays(home)[0]["id"]

# (a) first open here: the notice shows, and the deck still runs, renders and presents before anyone dismisses it.
with common.screen():
    events = common.automate("first-open", [
        {"open": str(deck)},
        {"wait_for": "deck_ready", "timeout_ms": LONG},
        {"present": display}, {"wait_for": "present_started", "timeout_ms": 60000},
        {"wait_for": "step_shown", "timeout_ms": 60000},
        {"key": "escape"}, {"wait_for": "present_ended", "timeout_ms": 60000},
        {"dismiss_notice": True}, {"wait_for": "notice_dismissed", "timeout_ms": 10000},
        {"quit": True}], home, folder=tmp)
kinds = [e["event"] for e in events]
notice = only(events, "code_notice", "first open")
if len(notice) != 1 or notice[0].get("deck_id") != deck_id or notice[0].get("text") != TEXT:
    fail(f"first open: expected one code_notice for {deck_id} with the text {TEXT!r}, got {notice}")
for kind in ("worker_started", "frame_shown", "deck_ready", "present_started", "step_shown", "notice_dismissed"):
    only(events, kind, "first open")
none(events, "present_refused", "first open")
if kinds.index("deck_ready") > kinds.index("notice_dismissed") or kinds.index("code_notice") > kinds.index("deck_ready"):
    fail(f"first open: the deck must render while the notice shows, before Dismiss (events {kinds})")
ids = known(home)
if ids is None or deck_id not in ids:
    fail(f"first open: HOME/known.json does not list {deck_id}: {ids}")
if (home / "trust.json").exists():
    fail("first open: the app wrote HOME/trust.json; the trust store is gone")
ok("first open: one notice with the README's text; the deck ran a worker, rendered and presented before Dismiss")

# (b) the second open here, and an open after its code changed elsewhere (same deck id), show no notice; the changed
# code runs.
events = common.automate("second-open", [{"open": str(deck)}, {"wait_for": "deck_ready", "timeout_ms": LONG},
                                         {"quit": True}], home, folder=tmp)
none(events, "code_notice", "second open")
changed = tmp / "changed.py"
changed.write_text(f"VALUE = {deck_id!r}  # changed elsewhere\n")
common.tool(common.SCN_TOOL, "set-lib", deck, "changed.py", changed)
events = common.automate("changed-open", [{"open": str(deck)}, {"wait_for": "deck_ready", "timeout_ms": LONG},
                                          {"quit": True}], home, folder=tmp)
none(events, "code_notice", "open after a change elsewhere")
only(events, "worker_started", "open after a change elsewhere (its renders are new)")
only(events, "frame_shown", "open after a change elsewhere")
ok("second open and an open after the code changed elsewhere: no notice, and the changed code runs")

# (c) another home sees the deck for the first time: the notice again; a deck made in the app: never.
other = common.private_home("notice-other")
events = common.automate("other-home", [{"open": str(deck)}, {"wait_for": "deck_ready", "timeout_ms": LONG},
                                        {"quit": True}], other, folder=tmp)
if [e.get("deck_id") for e in only(events, "code_notice", "another home")] != [deck_id]:
    fail("another home: expected one code_notice for the deck")
made = tmp / "made.scn"
events = common.automate("made-here", [{"new_deck": str(made), "title": "Made here"},
                                       {"import_slide": str(common.nonce_slide(tmp, "mine"))},
                                       {"wait_for": "deck_ready", "timeout_ms": LONG}, {"quit": True}],
                         other, folder=tmp)
none(events, "code_notice", "a deck made in the app")
made_id = common.tool(common.SCN_TOOL, "info", made)["deck_id"]
events = common.automate("made-reopen", [{"open": str(made)}, {"wait_for": "deck_ready", "timeout_ms": LONG},
                                         {"quit": True}], other, folder=tmp)
none(events, "code_notice", "reopening a deck made in the app")
if made_id not in (known(other) or []):
    fail(f"a deck made in the app must be listed in known.json: {known(other)}")
ok("another home shows the notice once; a deck made in the app never shows it")

# (d) the export runs any deck, in a home that never saw it.
bare = common.private_home("notice-export")
out = tmp / "elsewhere.html"
proc = common.run([*common.command(*common.EXPORT), str(deck), "--html", str(out), "--home", str(bare)], timeout=1800,
                  check=False)
if proc.returncode != 0 or not out.is_file():
    fail(f"export of a deck this home never saw exited {proc.returncode}:\n{proc.stderr[-2000:]}")
ok("export runs a deck this home never saw")
common.cleanup(tmp, home.parent, other.parent, bare.parent)
print("notice ok")
