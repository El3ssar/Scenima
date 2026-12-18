"""Acceptance (back): Back shows a slide's opening picture only when it looks different (README "Rendering",
"Presenting"). The render tool reports back_to_opening per slide and the facts match the final clips; the player
tool, the exported step table and the real app all follow the rule. Opens windows (the app part). The exported
player's behaviour in a browser stays an owner check."""
import json
import os
import pathlib
import platform
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
import model  # noqa: E402
from common import ROOT, fail, ok  # noqa: E402

WORK = pathlib.Path(os.environ.get("WS_WORK", common.WORK))  # WS_WORK: the negative controls keep fakes out of target/
HOME = WORK / "home"                                         # shared with the player and export checks
CACHE = WORK / "cache-final"                                 # shared with check_player.py
APP_HOME = WORK / "app-home"                                 # shared with check_app.py (its runtime)
OUT = WORK / "back"
SAME, DIFFERENT = 6.0, 20.0    # worst 80 px tile, decoded through H.264: at most 6 is the same picture, 20 different
CLIP_MS = 5000                 # ms: longer than any clip of the ported deck


def resolve(path):
    p = pathlib.Path(path)
    return p if p.is_absolute() else ROOT / p


def frame_of(clip, which, name):
    return common.image(common.clip_frame(clip, which, OUT / f"{name}.{which}.png"))


OUT.mkdir(parents=True, exist_ok=True)
HOME.mkdir(parents=True, exist_ok=True)
common.tool(common.RUNTIME, "install", "--home", HOME, timeout=3600)
DECK = OUT / "defense.scn"
DECK.unlink(missing_ok=True)
info = common.build_deck(DECK)
folder = common.tempdir("back-deck")
common.tool(common.SCN_TOOL, "extract", DECK, folder)
loaded = common.tool(common.RUNTIME, "call", "--home", HOME, "deck.load", json.dumps({"dir": str(folder)}))
common.cleanup(folder)
slides = [{"id": s["id"], "steps": s["steps"]} for s in loaded["slides"]]

# ── the facts, against the final clips ────────────────────────────────────────
rendered = common.tool(common.RENDER, "--home", HOME, "--cache", CACHE, DECK, "--quality", "final", timeout=3600)
by_id = {s.get("id"): s for s in rendered.get("slides", [])}
facts, clips = {}, {}
for s in slides:
    r = by_id.get(s["id"])
    if r is None or not isinstance(r.get("back_to_opening"), bool):
        fail(f"render: slide {s['id']} has no boolean back_to_opening: {str(r)[:300]}")
    facts[s["id"]] = r["back_to_opening"]
    for st in r.get("steps", []):
        clips[(s["id"], st.get("name"))] = resolve(st.get("clip") or "")
judged = {}
for n, s in enumerate(slides):
    start = clips.get((s["id"], s["steps"][0]["name"]))
    if not start or not start.is_file():
        fail(f"render: no start clip for {s['id']}")
    opening, held = frame_of(start, "first", f"{s['id']}.start"), frame_of(start, "last", f"{s['id']}.start")
    diffs = [common.difference(opening, held)[1]]
    if n > 0:
        prev = slides[n - 1]
        last = clips[(prev["id"], prev["steps"][-1]["name"])]
        diffs.append(common.difference(opening, frame_of(last, "last", f"{prev['id']}.last"))[1])
    if all(d >= DIFFERENT for d in diffs):
        judged[s["id"]] = True
    elif any(d <= SAME for d in diffs):
        judged[s["id"]] = False
    else:
        continue                                   # too close to the threshold to judge through H.264
    if facts[s["id"]] != judged[s["id"]]:
        fail(f"render: {s['id']} back_to_opening is {facts[s['id']]}, but its opening picture differs from the "
             f"pictures around it by {[round(d, 2) for d in diffs]} (worst 80 px tile through H.264, 0-255; at most {SAME} is the same, at least {DIFFERENT} different)")
if set(judged.values()) != {True, False}:
    fail(f"the ported deck no longer has both kinds of slide to judge: {judged}")
ok(f"render: back_to_opening {facts} matches the clips")
target = next(i for i, s in enumerate(slides) if facts[s["id"]] and i > 0)
for s in slides:
    s["back_to_opening"] = facts[s["id"]]

# ── the player tool ──────────────────────────────────────────────────────────
p = model.Presenter(slides)
keys = ["back"]                                    # at the very start
p.press("back")
while not (p.s == target and p.k == 0 and p.phase == "held"):
    key = "wait" if p.phase == "playing" else "next"
    keys.append(key)
    p.press(key)
keys += ["back", "back", "next", "next", "wait"]   # opening picture, previous slide, then the slide again
want = model.expected(slides, keys)
if want[-5]["state"] != "first" or want[-5]["slide"] != slides[target]["id"]:
    fail(f"the key script does not reach {slides[target]['id']}'s opening picture: {want[-5]}")
backends = [("default", common.command(*common.PLAYER))] if platform.system() == "Darwin" else []
backends.append(("ffmpeg", common.command("WS_PLAYER_FFMPEG",
                                          common.example("scn-media", "player", features=["ffmpeg"]))))
for name, argv in backends:
    dump = OUT / f"dump-{name}"
    common.cleanup(dump)
    dump.mkdir(parents=True)
    proc = common.run([*argv, "--home", str(HOME), "--cache", str(CACHE), str(DECK), "--keys", ",".join(keys),
                       "--dump", str(dump), *(["--backend", "ffmpeg"] if name == "ffmpeg" else [])], timeout=3600)
    try:
        events = json.loads(proc.stdout)["events"]
    except (json.JSONDecodeError, KeyError, TypeError):
        fail(f"{name}: player printed no events:\n{proc.stdout[-2000:]}")
    got = [{k: e.get(k) for k in ("key", "slide", "step", "state")} for e in events]
    if got != want:
        for i, (g, w) in enumerate(zip(got, want)):
            if g != w:
                fail(f"{name}: event {i} is {g}, the presenting rules give {w}")
        fail(f"{name}: {len(got)} events, expected {len(want)}")
    for i, e in enumerate(events):
        if e["state"] == "playing":
            continue
        which = "first" if e["state"] == "first" else "last"
        img = common.image(pathlib.Path(e["frame"]) if pathlib.Path(e["frame"]).is_absolute() else dump / e["frame"])
        common.same_picture(img, frame_of(clips[(e["slide"], e["step"])], which, f"{e['slide']}.{e['step']}"),
                            f"{name}: event {i} ({e['key']} -> {e['slide']}.{e['step']} {e['state']})", 3, 15)
    ok(f"{name}: Back shows {slides[target]['id']}'s opening picture, then the previous slide")

# ── the exported step table ──────────────────────────────────────────────────
common.tool(common.SCN_TOOL, "trust", DECK, "--home", HOME)
tmp = common.tempdir("back-export")
out = tmp / "defense.html"
common.run([*common.command(*common.EXPORT), str(DECK), "--html", str(out), "--home", str(HOME)], timeout=3600)
text = out.read_text(encoding="utf-8")
marker = '<script type="application/json" id="scenima-deck">'
if marker not in text:
    fail("the export has no scenima-deck step table")
table = json.loads(text.split(marker, 1)[1].split("</script>", 1)[0])
exported = {s.get("id"): s.get("back_to_opening") for s in table.get("slides", [])}
if exported != facts:
    fail(f"the step table's back_to_opening {exported} differs from the render's {facts}")
ok("the exported step table carries back_to_opening")
common.cleanup(tmp)

# ── the app ──────────────────────────────────────────────────────────────────
APP_HOME.mkdir(parents=True, exist_ok=True)
app = common.command(*common.APP)
common.tool(common.SCN_TOOL, "trust", DECK, "--home", APP_HOME)
displays = json.loads(common.run([*app, "--list-displays"], timeout=600, env={"SCENIMA_HOME": str(APP_HOME)}).stdout)
display = displays[0]["id"]
p = model.Presenter(slides)
app_keys = []                                      # model keys: each app key is followed by the clip ending
p.press("wait")
while not (p.s == target and p.k == 0 and p.phase == "held"):
    p.press("next")
    p.press("wait")
    app_keys.append("right")
app_keys += ["left", "left"]
actions = [{"open": str(DECK)}, {"wait_for": "deck_ready", "timeout_ms": 1_500_000},
           {"present": display}, {"wait_for": "present_started", "timeout_ms": 60000}, {"sleep_ms": CLIP_MS}]
for k in app_keys:
    actions += [{"key": k}, {"sleep_ms": CLIP_MS}]
actions += [{"key": "escape"}, {"wait_for": "present_ended", "timeout_ms": 60000}, {"quit": True}]
script = OUT / "app.json"
script.write_text(json.dumps(actions, indent=2))
proc = common.run([*app, "--automation", str(script)], timeout=3600, check=False, env={"SCENIMA_HOME": str(APP_HOME)})
events = common.json_lines(proc.stdout)
errors = [e for e in events if e.get("event") == "error"]
if errors or proc.returncode != 0:
    fail(f"app: {errors[0].get('message') if errors else f'exited {proc.returncode}'}\n{proc.stderr[-2000:]}")
states = []
for e in events:
    if e.get("event") == "step_shown":
        s = (e.get("slide"), e.get("step"), e.get("state"))
        if not states or states[-1] != s:
            states.append(s)
prev = slides[target - 1]
want_tail = [(slides[target]["id"], "start", "held"), (slides[target]["id"], "start", "first"),
             (prev["id"], prev["steps"][-1]["name"], "held")]
if states[-3:] != want_tail:
    fail(f"app: the last states shown are {states[-3:]}, the presenting rules give {want_tail}")
ok(f"app: Back shows {slides[target]['id']}'s opening picture, then the previous slide's last step")
print("back ok")
