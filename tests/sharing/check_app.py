"""Acceptance (app, W3): the real app, driven by `scenima --automation` (README "App automation"), makes a deck and
renders it with a worker, opens the ported deck, shows its frames, and presents it full screen by the presenting rules.
Opens windows and goes full screen on the first display. Its home is private (known.json) but shares the runtime and
the warm render cache; the new deck's slide carries a unique comment, so its renders are never cached."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
import model  # noqa: E402
from common import CLIP_MS, REFERENCE, fail, ok, only, none  # noqa: E402

LONG = 600_000           # ms: a cold render of a small slide, or of the ported deck when the runtime changed


def same_step(event_step, index, name):
    return event_step in (index, name, str(index))


home = common.private_home("app")
tmp = common.tempdir("app")

# (a) a new deck made in the app starts a worker and renders its (never cached) slide; it is known here at once.
new = tmp / "hello.scn"
slide = common.nonce_slide(tmp)
events = common.automate("new-deck", [{"new_deck": str(new), "title": "Hello"},
                                      {"import_slide": str(slide)},
                                      {"select": ["hello", 0]},
                                      {"wait_for": "frame_shown", "timeout_ms": LONG},
                                      {"quit": True}], home, folder=tmp)
opened = only(events, "deck_opened", "new deck")
pids = only(events, "worker_started", "new deck")
if not isinstance(pids[0].get("pid"), int):
    fail(f"new deck: worker_started without a pid: {pids[0]}")
none(events, "code_notice", "new deck (made here)")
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
known = home / "known.json"
if not known.is_file() or info["deck_id"] not in json.loads(known.read_text()):
    fail(f"new deck: HOME/known.json does not list {info['deck_id']}")
if (home / "trust.json").exists():
    fail("new deck: the app wrote HOME/trust.json; the trust store is gone")
ok("new deck: worker started, frame rendered, no notice, listed in known.json")

# (b) the ported deck shows its frames and presents full screen by the presenting rules.
deck = tmp / "defense.scn"
info = common.build_deck(deck)
display = common.displays(home)[0]
folder = common.tempdir("app-deck")
common.tool(common.SCN_TOOL, "extract", deck, folder)
loaded = common.tool(common.RUNTIME, "call", "--home", home, "deck.load", json.dumps({"dir": str(folder)}))
common.cleanup(folder)
slides = [{"id": s["id"], "steps": s["steps"]} for s in loaded["slides"]]
zero = next((s for s in slides if s["id"] == "zero_input"), None)
if zero is None or len(zero["steps"]) < 2:
    fail(f"the ported deck has no zero_input slide with two steps: {[s['id'] for s in slides]}")

keys = ["right", "space", "right", "space", "right", "right", "left", "left"]  # through to the end, then back twice
actions = [{"open": str(deck)}, {"select": ["zero_input", 1]},
           {"wait_for": "frame_shown", "timeout_ms": LONG},
           {"present": display["id"]}, {"wait_for": "present_started", "timeout_ms": LONG},
           {"sleep_ms": CLIP_MS}]
for k in keys:
    actions += [{"key": k}, {"sleep_ms": CLIP_MS}]
actions += [{"key": "escape"}, {"wait_for": "present_ended", "timeout_ms": 60000}, {"quit": True}]
with common.screen():
    events = common.automate("present", actions, home, folder=tmp)

opened = only(events, "deck_opened", "ported deck")
if opened[0].get("deck_id") != info["deck_id"]:
    fail(f"ported deck: deck_opened {opened[0]}, expected deck {info['deck_id']}")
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


def groups_of(want):
    out = []                                      # (slide, step, the key that entered it)
    for e in want:
        if not out or out[-1][:2] != (e["slide"], e["step"]):
            out.append((e["slide"], e["step"], e["key"]))
    return out


# Back from zero_input's start may show its opening picture first (README "Presenting", back_to_opening; check_back.py
# verifies the fact itself): accept either outcome here.
variants = [model.expected(slides, model_keys),
            model.expected([dict(s, back_to_opening=s["id"] == "zero_input") for s in slides], model_keys)]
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
if sum(1 for g in groups_of(variants[0]) if g[2] == "back") < 2:
    fail("present: the key script did not go back twice on this deck")
for want in variants:
    want_groups = groups_of(want)
    if [g[:2] for g in got_groups] == [g[:2] for g in want_groups]:
        break
else:
    fail(f"present: steps shown {[g[:2] for g in got_groups]}, "
         f"the presenting rules give {[g[:2] for g in groups_of(variants[0])]}")
for (slide, step, state), (_, _, key) in zip(got_groups, want_groups):
    if key == "back" and state != "held":
        fail(f"present: left showed {slide}.{step} as {state}, expected the previous step held (its last frame)")
if shown[-1].get("state") != want[-1]["state"]:
    fail(f"present: the last step shown is {shown[-1]}, the presenting rules give {want[-1]}")
ok(f"present: {len(got_groups)} steps shown in the rules' order, left shows the previous step held, Esc ends")
common.cleanup(tmp, home.parent)
print("app ok")
