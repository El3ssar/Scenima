"""Acceptance (stored, S2): every save stores the deck's final-quality renders in the .scn (README ".scn v1", "Stored
renders"), so a deck saved on one Mac opens on another with an empty home and shows its first frame, says deck_ready,
presents and exports HTML with no worker and no runtime. Stored renders of slides that changed are never used. Opens
windows; the present step goes full screen on the first display."""
import json
import os
import pathlib
import sys
import time
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
import model  # noqa: E402
from common import fail, ok, only, none  # noqa: E402

# s from deck_opened to frame_shown and to deck_ready, on a home with nothing but the .scn. Only the negative
# controls raise it: their Python fakes start several interpreters per open, which a loaded machine slows past 3 s.
BUDGET = float(os.environ.get("SH_OPEN_BUDGET", "3.0"))
EXPORT_BUDGET = 20.0  # s for the export from stored renders alone (it base64-encodes every clip)
STORE_MS = 2000       # ms for a save whose renders are all cached


def renders_of(path):
    with zipfile.ZipFile(path) as z:
        infos = [i for i in z.infolist() if i.filename.startswith("renders/")]
        for i in infos:
            if i.compress_type != zipfile.ZIP_STORED:
                fail(f"{path.name}: {i.filename} is not stored uncompressed")
        return {i.filename[len("renders/"):]: z.read(i) for i in infos}


def spy(folder):
    """A uv that records any call and fails: a home with stored renders must never need it."""
    log = folder / "uv-calls.log"
    path = folder / "uv-spy.sh"
    path.write_text(f"#!/bin/sh\necho \"$@\" >> '{log}'\nexit 1\n")
    path.chmod(0o755)
    return path, log


tmp = common.tempdir("stored")
home = common.private_home("stored")                     # the shared runtime and warm cache
cache = home / "cache"
deck = tmp / "defense.scn"
info = common.build_deck(deck)
if renders_of(deck):
    fail("a deck built from source must hold no renders")

# ── (a) saving in the app stores every final render of the current slides ────────────────────────────────
events = common.automate("save", [{"open": str(deck)}, {"wait_for": "deck_ready", "timeout_ms": 600_000},
                                  {"save": True}, {"wait_for": "deck_saved", "timeout_ms": 60000}, {"quit": True}],
                         home, folder=tmp)
saved = only(events, "deck_saved", "save")[-1]
stored = renders_of(deck)
if pathlib.Path(str(saved.get("path"))).resolve() != deck.resolve() or saved.get("renders") != len(stored):
    fail(f"deck_saved {saved}, expected path {deck} and renders {len(stored)} (the renders/ entries)")
rendered = common.tool(common.RENDER, "--home", home, "--cache", cache, deck, "--quality", "final")
want = {}
for s in rendered["slides"]:
    for st in s["steps"]:
        frame, clip = pathlib.Path(st["frame"]), pathlib.Path(st["clip"])
        want[frame.name] = frame
        for f in clip.parent.iterdir():
            want[f"{clip.parent.name}/{f.name}"] = f
steps_json = {n for n in stored if n.endswith(".json") and "/" not in n}
if set(stored) - steps_json != set(want) or len(steps_json) != len(rendered["slides"]):
    fail(f"renders/ holds {sorted(stored)}; expected every final frame and clip folder file of the current slides "
         f"{sorted(want)} plus one step-description .json per slide")
for name, path in want.items():
    if stored[name] != path.read_bytes():
        fail(f"renders/{name} differs from the cache's {path}")
for name in steps_json:
    if stored[name] != (cache / name).read_bytes():
        fail(f"renders/{name} differs from the cache's step descriptions")
ok(f"save: {len(stored)} renders stored uncompressed under their cache names, byte for byte "
   f"({sum(map(len, stored.values())) >> 10} KiB)")

# New deck and Import slide save the same way: an import keeps every render already stored (the new slide has none
# yet, its slide is never cached), and a new deck saves with none.
grown = tmp / "grown.scn"
grown.write_bytes(deck.read_bytes())
fresh = tmp / "fresh.scn"
events = common.automate("import-save", [{"open": str(grown)}, {"wait_for": "deck_ready", "timeout_ms": 60000},
                                         {"import_slide": str(common.nonce_slide(tmp, "extra"))},
                                         {"wait_for": "deck_saved", "timeout_ms": 60000},
                                         {"new_deck": str(fresh), "title": "Fresh"},
                                         {"wait_for": "deck_saved", "timeout_ms": 60000}, {"quit": True}],
                         home, folder=tmp)
saves = only(events, "deck_saved", "import and new deck")
by_path = {pathlib.Path(str(e.get("path"))).resolve(): e.get("renders") for e in saves}
if by_path.get(grown.resolve()) != len(stored) or renders_of(grown) != stored:
    fail(f"Import slide saved {by_path.get(grown.resolve())} renders; expected the {len(stored)} already stored, "
         "byte for byte")
if by_path.get(fresh.resolve()) != 0 or renders_of(fresh):
    fail(f"New deck saved {by_path.get(fresh.resolve())} renders; expected none")
ok("Import slide and New deck save with the renders there are, and say deck_saved")

# ── (b) another Mac: an empty home, a uv that must not run ──────────────────────────────────────────────────
other = common.tempdir("stored-other") / "home"
other.mkdir()
uv, uv_log = spy(tmp)
folder = common.tempdir("stored-deck")
common.tool(common.SCN_TOOL, "extract", deck, folder)
loaded = common.tool(common.RUNTIME, "call", "--home", home, "deck.load", json.dumps({"dir": str(folder)}))
slides = [{"id": s["id"], "steps": s["steps"]} for s in loaded["slides"]]
display = common.displays(other)[0]["id"]
first = slides[0]["steps"][0]
keys = ["right", "right"] if not first.get("autoplay") and first.get("animated", True) else ["right"]
actions = [{"open": str(deck)}, {"wait_for": "frame_shown", "timeout_ms": 60000},
           {"wait_for": "deck_ready", "timeout_ms": 60000},
           {"present": display}, {"wait_for": "present_started", "timeout_ms": 60000}, {"sleep_ms": common.CLIP_MS}]
for k in keys:
    actions += [{"key": k}, {"sleep_ms": common.CLIP_MS}]
actions += [{"key": "escape"}, {"wait_for": "present_ended", "timeout_ms": 60000}, {"quit": True}]
with common.screen():
    timed = common.automate("other-mac", actions, other, env={"SCENIMA_UV": str(uv)}, folder=tmp, timed=True)
events = [e for _, e in timed]
none(events, "worker_started", "another Mac")
at = {}
for t, e in timed:
    at.setdefault(e["event"], t)
for kind in ("deck_opened", "frame_shown", "deck_ready", "present_started"):
    if kind not in at:
        fail(f"another Mac: no {kind} (events {[e['event'] for e in events]})")
if at["frame_shown"] - at["deck_opened"] > BUDGET or at["deck_ready"] - at["deck_opened"] > BUDGET:
    fail(f"another Mac: frame after {at['frame_shown'] - at['deck_opened']:.2f} s and deck_ready after "
         f"{at['deck_ready'] - at['deck_opened']:.2f} s from deck_opened, budget {BUDGET} s")
shown = [(e["slide"], e["step"], e["state"]) for e in events if e["event"] == "step_shown"]
p = model.Presenter(slides)
p.press("wait")                                   # the first sleep lets a playing start end
want_states = [tuple(p.state().values())]
for k in keys:
    p.press("next")
    p.press("wait")
    want_states.append(tuple(p.state().values()))
def steps_of(states):
    """The (slide, step) pairs in order, one per run of consecutive states of the same step."""
    groups = []
    for state in states:
        if not groups or groups[-1] != tuple(state[:2]):
            groups.append(tuple(state[:2]))
    return groups


if steps_of(shown) != steps_of(want_states):
    fail(f"another Mac: presenting showed steps {steps_of(shown)}, the presenting rules give {steps_of(want_states)}")
png = pathlib.Path(next(e for e in events if e["event"] == "frame_shown").get("png") or "")
if not png.is_file() or common.image(png).shape[:2] != (1080, 1920):
    fail(f"another Mac: frame_shown png {png} is not a 1920x1080 picture")
if (other / "runtime").exists() or uv_log.exists():
    fail(f"another Mac: the app prepared a runtime ({sorted(p.name for p in other.iterdir())}, uv calls: "
         f"{uv_log.read_text()[:200] if uv_log.exists() else 'none'})")
ok(f"another Mac: no worker, no runtime; frame after {at['frame_shown'] - at['deck_opened']:.2f} s, deck_ready after "
   f"{at['deck_ready'] - at['deck_opened']:.2f} s; presented")

bare = common.tempdir("stored-export") / "home"
bare.mkdir()
out = tmp / "defense.html"
started = time.monotonic()
proc = common.run([*common.command(*common.EXPORT), str(deck), "--html", str(out), "--home", str(bare)], timeout=600,
                  env={"SCENIMA_UV": str(uv)}, check=False)
seconds = time.monotonic() - started
if proc.returncode != 0:
    fail(f"export from stored renders exited {proc.returncode}:\n{proc.stderr[-2000:]}")
printed = json.loads(proc.stdout)
if printed.get("videos") != sum(len(s["steps"]) for s in slides) or (bare / "runtime").exists() or uv_log.exists():
    fail(f"export from stored renders printed {printed} and made {sorted(p.name for p in bare.iterdir())}; expected "
         "every step's video and no runtime")
if seconds > EXPORT_BUDGET:
    fail(f"export from stored renders took {seconds:.1f} s, budget {EXPORT_BUDGET} s")
ok(f"export from stored renders: {printed['videos']} videos in {seconds:.1f} s, no runtime")

# ── (c) stored renders of a changed slide are never used; a save keeps only current ones ────────────────────
edited_src = tmp / "optima.py"
edited_src.write_text((common.deck_source() / "slides" / "optima.py").read_text() + "\n# edited elsewhere\n")
edited = tmp / "edited.scn"
edited.write_bytes(deck.read_bytes())
common.tool(common.SCN_TOOL, "import-slide", edited, edited_src)
if renders_of(edited) != stored:
    fail("import-slide changed the stored renders; dev-tool edits keep them as they are")
empty = tmp / "empty-cache"
restored = common.tool(common.RENDER, "--cache", empty, "--restore", edited)
copied = sorted(restored.get("copied") or [])
on_disk = sorted(p.relative_to(empty).as_posix() for p in empty.rglob("*") if p.is_file())
zero = common.tool(common.RENDER, "--home", other, "--cache", empty, edited, "--quality", "final", "--slide", "zero_input",
                   env={"SCENIMA_UV": str(uv)})
zero_names = {pathlib.Path(st["frame"]).name for st in zero["slides"][0]["steps"]}
if not zero_names <= set(copied) or not all(st["frame_cached"] and st["clip_cached"] for st in zero["slides"][0]["steps"]):
    fail(f"restore copied {copied}; zero_input (unchanged) must come entirely from the stored renders")
optima_old = {n for n in stored if n not in on_disk}
if not optima_old or set(copied) != set(on_disk) or set(copied) & optima_old:
    fail(f"restore copied {copied}: the changed slide's stored renders must not be copied")
store = common.tool(common.RENDER, "--cache", empty, "--store", tmp / "kept.scn", edited)
kept = renders_of(tmp / "kept.scn")
if set(kept) != set(on_disk) or set(store.get("renders") or []) != set(kept):
    fail(f"a save of the edited deck stored {sorted(kept)}; expected only the current slides' cached renders "
         f"{on_disk}")
again = common.tool(common.RENDER, "--cache", cache, "--store", tmp / "again.scn", deck)
if not isinstance(again.get("ms"), (int, float)) or again["ms"] > STORE_MS or renders_of(tmp / "again.scn") != stored:
    fail(f"storing the same renders again printed {str(again)[:200]}; expected the same renders within {STORE_MS} ms")
ok(f"a changed slide's stored renders are not used ({len(optima_old)} left out), and a save keeps only current ones; "
   f"a save with every render cached takes {again['ms']} ms")
common.cleanup(tmp, home.parent, other.parent, bare.parent, folder)
print("stored ok")
