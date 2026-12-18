"""Acceptance (player): the player dev tool decodes the ported deck's final clips and follows the presenting rules
(README "Presenting", model.py) key by key; the frame it shows is the clip's first frame on `first` and its last
frame on `held`. On macOS both backends run (AVFoundation by default, then FFmpeg); on Linux only FFmpeg."""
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
HOME = WORK / "home"                                         # common.shared_home() unless WS_WORK is set
CACHE = WORK / "cache-final"
OUT = WORK / "player"


def key_script(slides):
    """Keys that walk the whole deck and exercise every rule of "Presenting"; coverage() proves it."""
    p = model.Presenter(slides)
    keys = ["back"]                              # back at the very start: nothing changes
    jumped = backed_within = backed_across = False
    last = (len(p.slides) - 1, len(p.slides[-1]["steps"]) - 1)

    def press(key):
        keys.append(key)
        p.press(key)

    while True:
        if p.phase == "first":
            press("next")                        # next on first: play
        elif p.phase == "playing":
            press("wait" if jumped else "next")  # the clip ends; once, a press while playing jumps to the end
            jumped = True
        elif (p.s, p.k) == last:
            press("next")                        # next at the very end: nothing changes
            press("back")
            return keys
        else:
            press("next")                        # the next step, or the next slide's start
            if p.k == 1 and not backed_within:
                backed_within = True
                press("back")                    # back within a slide: the previous step, held
                press("next")
            elif p.k == 0 and not backed_across:
                backed_across = True
                press("back")                    # back from a start: the previous slide's last step, held
                press("next")


def resolve(path, base):
    p = pathlib.Path(path)
    return p if p.is_absolute() else base / p


def coverage(slides, keys):
    """The rules these keys exercise on this deck, from the model; fail if one is missing."""
    p = model.Presenter(slides)
    seen = set()
    first_seen = p.phase == "first"
    last = (len(p.slides) - 1, len(p.slides[-1]["steps"]) - 1)
    for key in keys:
        before = (p.s, p.k, p.phase)
        p.press(key)
        after = (p.s, p.k, p.phase)
        if key == "wait" and before[2] == "playing":
            seen.add("clip end")
        if key == "next":
            if before[2] == "first":
                seen.add("next on first")
            elif before[2] == "playing":
                seen.add("next while playing")
            elif before[:2] == last:
                seen.add("next at the very end")
            elif after[0] != before[0]:
                seen.add("next across slides")
            elif after[1] == before[1] + 1:
                seen.add("next within a slide")
            if after[:2] != before[:2]:
                first_seen |= after[2] == "first"
                if after[2] == "playing" and slides_step(p).get("autoplay"):
                    seen.add("autoplay on entry")
        if key == "back":
            if before[:2] == (0, 0):
                seen.add("back at the very start")
            elif after[0] == before[0]:
                seen.add("back within a slide")
            else:
                seen.add("back across slides")
    if first_seen:
        seen.add("enter as first")
    need = {"clip end", "next on first", "next while playing", "next at the very end", "next across slides",
            "next within a slide", "autoplay on entry", "back at the very start", "back within a slide",
            "back across slides", "enter as first"}
    if need - seen:
        fail(f"the key script does not exercise {sorted(need - seen)} on this deck (its flags changed?)")


def slides_step(p):
    return p.slides[p.s]["steps"][p.k]


def run_player(argv, name, slides, clips, expected):
    dump = OUT / f"dump-{name}"
    common.cleanup(dump)
    dump.mkdir(parents=True)
    full = [*argv, "--home", str(HOME), "--cache", str(CACHE), str(DECK), "--keys", ",".join(KEYS), "--dump", str(dump),
            *(["--backend", "ffmpeg"] if name == "ffmpeg" else [])]
    proc = common.run(full, timeout=3600)
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError:
        fail(f"{name}: player printed no single JSON value:\n{proc.stdout[-2000:]}")
    events = result.get("events") if isinstance(result, dict) else None
    if not isinstance(events, list):
        fail(f"{name}: player printed no events list: {str(result)[:300]}")
    got = [{k: e.get(k) for k in ("key", "slide", "step", "state")} for e in events]
    if got != expected:
        for i, (g, w) in enumerate(zip(got, expected)):
            if g != w:
                fail(f"{name}: event {i} is {g}, the presenting rules give {w}")
        fail(f"{name}: {len(got)} events, expected {len(expected)} (open plus one per key)")
    ok(f"{name}: {len(events)} events follow the presenting rules")
    compared = 0
    for i, e in enumerate(events):
        frame = e.get("frame")
        if not frame:
            fail(f"{name}: event {i} has no frame")
        png = resolve(frame, dump)
        if not png.is_file():
            fail(f"{name}: event {i}: frame {png} does not exist")
        if dump.resolve() not in png.resolve().parents:
            fail(f"{name}: event {i}: frame {png} is not in the dump folder {dump}")
        img = common.image(png)
        if img.shape[:2] != (1080, 1920):
            fail(f"{name}: event {i}: frame is {img.shape[1]}x{img.shape[0]}, expected 1920x1080")
        if e["state"] == "playing":
            continue
        which = "first" if e["state"] == "first" else "last"
        ref = reference(clips[(e["slide"], e["step"])], which, e["slide"], e["step"])
        common.same_picture(img, ref, f"{name}: event {i} ({e['key']} -> {e['slide']}.{e['step']} {e['state']}) "
                            f"vs the clip's {which} frame", 3, 15)
        compared += 1
    ok(f"{name}: {compared} first/held frames match their clips' first/last frames")


_refs = {}


def reference(clip, which, slide, step):
    if (clip, which) not in _refs:
        png = OUT / "reference" / f"{slide}.{step}.{which}.png"
        png.parent.mkdir(parents=True, exist_ok=True)
        _refs[(clip, which)] = common.image(common.clip_frame(clip, which, png))
    return _refs[(clip, which)]


OUT.mkdir(parents=True, exist_ok=True)
HOME.mkdir(parents=True, exist_ok=True)
common.tool(common.RUNTIME, "install", "--home", HOME, timeout=3600)
DECK = OUT / "defense.scn"
common.build_deck(DECK)
ok("deck built")

folder = common.tempdir("player-deck")
common.tool(common.SCN_TOOL, "extract", DECK, folder)
loaded = common.tool(common.RUNTIME, "call", "--home", HOME, "deck.load", json.dumps({"dir": str(folder)}))
slides = [{"id": s["id"], "steps": s["steps"]} for s in loaded["slides"]]
common.cleanup(folder)
KEYS = key_script(slides)
coverage(slides, KEYS)
expected = model.expected(slides, KEYS)
ok(f"{sum(len(s['steps']) for s in slides)} steps in {len(slides)} slides; the key script covers every rule")

rendered = common.tool(common.RENDER, "--home", HOME, "--cache", CACHE, DECK, "--quality", "final", timeout=3600)
clips = {}
for s in rendered.get("slides", []):
    for st in s.get("steps", []):
        clip = resolve(st.get("clip") or "", ROOT)
        if not st.get("clip") or not clip.is_file():
            fail(f"render gave no clip file for {s['id']}.{st.get('name')}")
        clips[(s["id"], st["name"])] = clip
for s in slides:
    for st in s["steps"]:
        if (s["id"], st["name"]) not in clips:
            fail(f"render gave no clip for {s['id']}.{st['name']}")
ok(f"{len(clips)} final clips rendered")

backends = [("default", common.command(*common.PLAYER))] if platform.system() == "Darwin" else []
backends.append(("ffmpeg", common.command("WS_PLAYER_FFMPEG",
                                          common.example("scn-media", "player", features=["ffmpeg"]))))
for name, argv in backends:
    run_player(argv, name, slides, clips, expected)
print("player ok")
