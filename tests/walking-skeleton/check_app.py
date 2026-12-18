"""Acceptance (app): the real app, driven by `scenima --automation` (README "App automation"), makes a deck and
renders it, opens the ported deck, shows its frames, presents it full screen by the presenting rules, and refuses to
run code of a deck whose code changed elsewhere (trust stub). Opens windows and goes full screen on the first
display."""
import json
import os
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
import model  # noqa: E402
from common import FIXTURES, REFERENCE, fail, ok  # noqa: E402

WORK = pathlib.Path(os.environ.get("WS_WORK", common.WORK))  # WS_WORK: the negative controls keep fakes out of target/
HOME = WORK / "app-home"                                     # the app's own home; its runtime is reused between runs
OUT = WORK / "app"
APP = common.command(*common.APP)
LONG = 1_500_000         # ms: the first run installs the runtime and renders
CLIP_MS = 5000           # ms: longer than any clip of the ported deck (the longest is about 2 s)


def automate(name, actions, env=None):
    script = OUT / f"{name}.json"
    script.write_text(json.dumps(actions, indent=2))
    proc = common.run([*APP, "--automation", str(script)], timeout=3600, check=False,
                      env=env or {"SCENIMA_HOME": str(HOME)})
    events = common.json_lines(proc.stdout)
    for e in events:
        if not isinstance(e, dict) or "event" not in e:
            fail(f"{name}: not an event: {e}")
        if e["event"] == "error":
            tail = f"\n{proc.stderr[-2000:]}" if proc.stderr.strip() else ""
            fail(f"{name}: the app reported an error: {e.get('message')}{tail}")
    if proc.returncode != 0:
        fail(f"{name}: the app exited {proc.returncode}\n{proc.stderr[-3000:]}")
    return events


def only(events, kind, what):
    found = [e for e in events if e["event"] == kind]
    if not found:
        fail(f"{what}: no {kind} event (events: {[e['event'] for e in events]})")
    return found


def none(events, kind, what):
    found = [e for e in events if e["event"] == kind]
    if found:
        fail(f"{what}: unexpected {kind} event {found[0]}")


def same_step(event_step, index, name):
    return event_step in (index, name, str(index))


# The app draws text: without gpui_platform's font-kit feature GPUI on macOS renders none (README "App automation").
FEATURES = common.command("WS_CARGO_TREE", ["cargo", "tree", "-q", "-p", "scenima", "-e", "features"])
if sys.platform == "darwin":
    tree = common.run(FEATURES, timeout=600, check=False)
    if tree.returncode != 0:
        fail(f"{' '.join(FEATURES)} exited {tree.returncode}\n{tree.stderr[-2000:]}")
    if 'gpui_platform_macos feature "font-kit"' not in tree.stdout:
        fail('the app is built without gpui_platform_macos feature "font-kit", so GPUI draws no text '
             '(enable gpui_platform\'s font-kit feature in crates/scenima)')
    ok("the app's GPUI build draws text (gpui_platform_macos font-kit on)")

OUT.mkdir(parents=True, exist_ok=True)
HOME.mkdir(parents=True, exist_ok=True)
(HOME / "trust.json").unlink(missing_ok=True)

# (a) a new deck made in the app is trusted, starts a worker and renders its slide.
tmp = common.tempdir("app")
new = tmp / "hello.scn"
events = automate("new-deck", [{"new_deck": str(new), "title": "Hello"},
                               {"import_slide": str(FIXTURES / "hello.py")},
                               {"select": ["hello", 0]},
                               {"wait_for": "frame_shown", "timeout_ms": LONG},
                               {"quit": True}])
opened = only(events, "deck_opened", "new deck")
if opened[0].get("trusted") is not True:
    fail(f"new deck: a deck made in the app must open trusted: {opened[0]}")
pids = only(events, "worker_started", "new deck")
if not isinstance(pids[0].get("pid"), int):
    fail(f"new deck: worker_started without a pid: {pids[0]}")
shown = [e for e in only(events, "frame_shown", "new deck") if e.get("slide") == "hello"]
if not shown:
    fail("new deck: no frame_shown for slide hello")
png = pathlib.Path(shown[-1].get("png") or "")
if not png.is_file():
    fail(f"new deck: frame_shown png {png} does not exist")
img = common.image(png)
if img.shape[:2] != (1080, 1920):
    fail(f"new deck: frame is {img.shape[1]}x{img.shape[0]}, expected 1920x1080")
if float((abs(img - img[0, 0]).max(axis=2) > 30).mean()) < 0.001:  # under 0.1 % of pixels differ from the corner
    fail("new deck: the rendered frame is blank")
if not new.is_file():
    fail(f"new deck: {new} was not saved")
info = common.tool(common.SCN_TOOL, "info", new)
if [s["id"] for s in info["slides"]] != ["hello"]:
    fail(f"new deck: saved deck has slides {info['slides']}, expected hello")
if opened[0].get("deck_id") not in (None, info["deck_id"]):
    fail(f"new deck: deck_opened id {opened[0].get('deck_id')} is not the saved deck's {info['deck_id']}")
store = HOME / "trust.json"
entries = json.loads(store.read_text()) if store.is_file() else []
if {"deck_id": info["deck_id"], "executable_hash": info["executable_hash"]} not in [
        {"deck_id": e.get("deck_id"), "executable_hash": e.get("executable_hash")} for e in entries]:
    fail(f"new deck: trust.json does not record {info['deck_id']} with executable hash {info['executable_hash']}: "
         f"{entries}")
ok("new deck: trusted, worker started, frame rendered, recorded in trust.json with its executable hash")

# (b) the ported deck, trusted, shows its frames and presents full screen by the presenting rules.
deck = OUT / "defense.scn"
deck.unlink(missing_ok=True)
info = common.build_deck(deck)
common.tool(common.SCN_TOOL, "trust", deck, "--home", HOME)
displays = json.loads(common.run([*APP, "--list-displays"], timeout=600, env={"SCENIMA_HOME": str(HOME)}).stdout)
if not isinstance(displays, list) or not displays or not {"id", "width", "height"} <= set(displays[0]):
    fail(f"--list-displays printed {displays}, expected a non-empty array of {{id, width, height, primary}}")
display = displays[0]

folder = common.tempdir("app-deck")
common.tool(common.SCN_TOOL, "extract", deck, folder)
loaded = common.tool(common.RUNTIME, "call", "--home", HOME, "deck.load", json.dumps({"dir": str(folder)}))
common.cleanup(folder)
slides = [{"id": s["id"], "steps": s["steps"]} for s in loaded["slides"]]
zero = next((s for s in slides if s["id"] == "zero_input"), None)
if zero is None or len(zero["steps"]) < 2:
    fail(f"the ported deck has no zero_input slide with two steps: {[s['id'] for s in slides]}")

keys = ["right", "space", "right", "space", "right", "right", "left", "left"]  # through to the end, then back twice
actions = [{"open": str(deck)}, {"select": ["zero_input", 1]},
           {"wait_for": "frame_shown", "timeout_ms": LONG},
           {"present": display["id"]}, {"wait_for": "present_started", "timeout_ms": 60000},
           {"sleep_ms": CLIP_MS}]
for k in keys:
    actions += [{"key": k}, {"sleep_ms": CLIP_MS}]
actions += [{"key": "escape"}, {"wait_for": "present_ended", "timeout_ms": 60000}, {"quit": True}]
events = automate("present", actions)

opened = only(events, "deck_opened", "ported deck")
if opened[0].get("trusted") is not True or opened[0].get("deck_id") != info["deck_id"]:
    fail(f"ported deck: trusted deck {info['deck_id']} must open trusted: {opened[0]}")
only(events, "worker_started", "ported deck")
frames = [e for e in only(events, "frame_shown", "ported deck")
          if e.get("slide") == "zero_input" and same_step(e.get("step"), 1, zero["steps"][1]["name"])]
if not frames:
    fail("ported deck: no frame_shown for [zero_input, 1]")
png = pathlib.Path(frames[-1].get("png") or "")
if not png.is_file():
    fail(f"ported deck: frame_shown png {png} does not exist")
img = common.image(png)
if img.shape[:2] != (1080, 1920):
    fail(f"ported deck: frame is {img.shape[1]}x{img.shape[0]}, expected 1920x1080")
common.same_picture(common.crop(img, common.CLIP_BOX), common.image(REFERENCE / "zero_input.activity.last.png"),
                    "ported deck: zero_input step 1 vs the original's last activity frame", 6, 35)
ok("ported deck: zero_input step 1 shows the original's frame")

started = only(events, "present_started", "present")
s0 = started[0]
if s0.get("display") != display["id"] or s0.get("fullscreen") is not True:
    fail(f"present: not full screen on display {display['id']}: {s0}")
if (s0.get("width"), s0.get("height")) != (display["width"], display["height"]):
    fail(f"present: window is {s0.get('width')}x{s0.get('height')}, display is {display['width']}x{display['height']}")
ok(f"present: full screen on display {display['id']} ({display['width']}x{display['height']})")

# Real time: after every key the clip in play has ended, so the model sees each key followed by "wait".
model_keys = ["wait"]
for k in keys:
    model_keys += ["back" if k == "left" else "next", "wait"]
want = model.expected(slides, model_keys)
want_groups = []                                  # (slide, step, the key that entered it)
for e in want:
    if not want_groups or want_groups[-1][:2] != (e["slide"], e["step"]):
        want_groups.append((e["slide"], e["step"], e["key"]))
start = events.index(s0)
ended = [i for i, e in enumerate(events) if e["event"] == "present_ended" and i > start]
if not ended:
    fail("present: no present_ended after escape")
shown = [e for e in events[start:ended[0]] if e["event"] == "step_shown"]
got_groups = []                                   # (slide, step, its first state)
for e in shown:
    if e.get("state") not in ("first", "playing", "held"):
        fail(f"present: step_shown with state {e.get('state')!r}")
    if not got_groups or got_groups[-1][:2] != (e.get("slide"), e.get("step")):
        got_groups.append((e.get("slide"), e.get("step"), e.get("state")))
if [g[:2] for g in got_groups] != [g[:2] for g in want_groups]:
    fail(f"present: steps shown {[g[:2] for g in got_groups]}, "
         f"the presenting rules give {[g[:2] for g in want_groups]}")
for (slide, step, state), (_, _, key) in zip(got_groups, want_groups):
    if key == "back" and state != "held":
        fail(f"present: left showed {slide}.{step} as {state}, expected the previous step held (its last frame)")
backs = sum(1 for g in want_groups if g[2] == "back")
if backs < 2:
    fail("present: the key script did not go back twice on this deck")
last = shown[-1]
if last.get("state") != "held":
    fail(f"present: the last step shown is {last}, expected held")
ok(f"present: {len(got_groups)} steps shown in the rules' order, left shows the previous step held, Esc ends")

# (c) the same deck with its code changed elsewhere (not re-trusted) opens view-only.
changed = OUT / "defense-changed.scn"
shutil.copyfile(deck, changed)
extra = tmp / "ws_untrusted.py"
extra.write_text("VALUE = 1  # changed outside the app\n")
common.tool(common.SCN_TOOL, "set-lib", changed, "ws_untrusted.py", extra)
changed_info = common.tool(common.SCN_TOOL, "info", changed)
if changed_info.get("deck_id") != info["deck_id"] or changed_info.get("executable_hash") == info["executable_hash"]:
    fail(f"changed deck: expected the same deck id with a new executable hash, got {changed_info.get('deck_id')} "
         f"{changed_info.get('executable_hash')} (was {info['deck_id']} {info['executable_hash']})")
# Independent of the app's own events: a fresh home with no runtime, and a uv that records any call. Opening an
# untrusted deck must not install a runtime, start Python or render anything.
bare = tmp / "untrusted-home"
bare.mkdir()
spy_log = tmp / "uv-calls.log"
spy = tmp / "uv-spy.sh"
spy.write_text(f"#!/bin/sh\necho \"$@\" >> '{spy_log}'\nexit 1\n")
spy.chmod(0o755)
# The store knows this deck (same id) with the code it had before the change elsewhere: trust must need both.
common.tool(common.SCN_TOOL, "trust", deck, "--home", bare)
events = automate("untrusted", [{"open": str(changed)}, {"select": ["zero_input", 1]},
                                {"present": display["id"]}, {"sleep_ms": 3000}, {"quit": True}],
                  env={"SCENIMA_HOME": str(bare), "SCENIMA_UV": str(spy)})
if spy_log.exists():
    fail(f"changed deck: the app called uv: {spy_log.read_text()[:300]}")
touched = sorted(p.name for p in bare.iterdir() if p.name in ("runtime", "cache"))  # trust.json is ours
if touched:
    fail(f"changed deck: the app made {touched} in its home; an untrusted deck needs neither")
opened = only(events, "deck_opened", "changed deck")
if opened[0].get("deck_id") != info["deck_id"]:
    fail(f"changed deck: deck_opened reports {opened[0].get('deck_id')}, expected {info['deck_id']}")
if opened[0].get("trusted") is not False:
    fail(f"changed deck: code changed outside the app must open untrusted: {opened[0]}")
notice = only(events, "untrusted_notice", "changed deck")
if notice[0].get("deck_id") != info["deck_id"]:
    fail(f"changed deck: untrusted_notice for {notice[0].get('deck_id')}, expected {info['deck_id']}")
only(events, "present_refused", "changed deck")
for kind in ("worker_started", "frame_shown", "present_started", "step_shown"):
    none(events, kind, "changed deck")
ok("changed deck: view-only, notice shown, present refused, no worker and no frame")
common.cleanup(tmp)
print("app ok")
