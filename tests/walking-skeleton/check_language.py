"""W3 language acceptance: the worker loads the ported defense deck (ZeroInput, Optima), renders every step's frame
like the original deck, and renders per-step clips that join those frames (README "Runtime and workers",
"Rendering"). Run with py.sh."""
import atexit
import csv
import json
import os
import pathlib
import re
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import (CLIP_BOX, FIXTURES, ROOT, PLOT_BOX, REFERENCE, RUNTIME, SCN_TOOL, build_deck, check_clip, cleanup,
                    clip_frame, crop, deck_source, fail, image, ok, same_picture, shared_home, tempdir, tool)

W, H = 1920, 1080
NO_TRANSITION = (None, "", "none", "cut")
# id, class, title, [(step name, the fields it must have)]: from the original slides (part1.py, part4.py).
EXPECTED = [
    ("optima", "Optima", "Optimal hyperparameters", [
        ("start", {"animated": False}),
        ("input_scaling", {"transition": "dissolve", "transition_seconds": 0.5}),
        ("leak", {"transition": "dissolve", "transition_seconds": 0.5}),
    ]),
    ("zero_input", "ZeroInput", "Zero input", [
        ("start", {"seconds": 1.5, "autoplay": False, "animated": True}),
        ("activity", {"seconds": 1.8, "autoplay": True, "animated": True}),
    ]),
]
# The original deck's pictures: ZeroInput's clip box at each step's last frame, Optima's marginals at PLOT_BOX.
REFS = {"zero_input": (CLIP_BOX, ["zero_input.start.last.png", "zero_input.activity.last.png"]),
        "optima": (PLOT_BOX, ["optima.rows1.png", "optima.rows2.png", "optima.rows3.png"])}
# Clip frame counts at 30 fps and the tolerance: ZeroInput's originals are 1.533 s and 1.833 s; Optima's dissolves
# are 0.5 s, and its start has nothing animated (one frame).
FRAMES = {"zero_input": ([46, 55], 2), "optima": ([1, 15, 15], 1)}
FRAME_MEAN, FRAME_TILE = 6, 35          # a port drawn by a different renderer may differ a little
CLIP_MEAN, CLIP_TILE = 4, 20            # a clip's ends are the same picture as the frames, through H.264


def call(home, method, params, env=None):
    return tool(RUNTIME, "call", "--home", home, method, json.dumps(params), env=env)


def tmed_strings(system):
    """Optima's notes quote medians of the best tenth of trials (campaign.py: tmed, f2), from the original data."""
    data = FIXTURES / "defense-sources/sections/part4_hpo/data/campaign" / f"{system}.csv"
    rows = sorted(csv.DictReader(data.open()), key=lambda r: -float(r["efh_lambda"]))
    best = rows[:round(0.1 * len(rows))]
    return {k: f"{statistics.median(float(r[k]) for r in best):.2f}"
            for k in ("spectral_radius", "input_scaling", "leak_rate")}


def mp4s(*folders):
    found = set()
    for folder in folders:
        for dirpath, _dirs, files in os.walk(folder, onerror=lambda e: None):
            found.update(os.path.join(dirpath, f) for f in files if f.endswith(".mp4"))
    return found


home = shared_home()
tool(RUNTIME, "install", "--home", home)
work = tempdir("language")
atexit.register(cleanup, work)
deck = work / "defense.scn"
build_deck(deck)
folder = work / "deck"
tool(SCN_TOOL, "extract", deck, folder)

# ── deck.load ────────────────────────────────────────────────────────────────
loaded = call(home, "deck.load", {"dir": str(folder)})
slides = loaded.get("slides") if isinstance(loaded, dict) else None
if not isinstance(slides, list):
    fail(f"deck.load gave no slides list: {str(loaded)[:300]}")
got = [(s.get("id"), s.get("class"), s.get("title")) for s in slides]
want = [(i, c, t) for i, c, t, _ in EXPECTED]
if got != want:
    fail(f"deck.load slides (id, class, title) are {got}, expected {want}")
steps_of = {}
for s, (sid, _cls, _title, steps) in zip(slides, EXPECTED):
    names = [st.get("name") for st in s.get("steps", [])]
    if names != [n for n, _ in steps]:
        fail(f"{sid}: steps {names}, expected {[n for n, _ in steps]}")
    for st, (name, fields) in zip(s["steps"], steps):
        missing = {"name", "seconds", "autoplay", "loop", "transition", "transition_seconds", "animated"} - st.keys()
        if missing:
            fail(f"{sid} {name}: step lacks {sorted(missing)}")
        if st["loop"] is not False:
            fail(f"{sid} {name}: loop is {st['loop']!r}, expected false")
        if "transition" not in fields and st["transition"] not in NO_TRANSITION:
            fail(f"{sid} {name}: transition {st['transition']!r}, expected none")
        for key, value in fields.items():
            have = st[key]
            same = abs(have - value) < 1e-6 if isinstance(value, float) and isinstance(have, (int, float)) \
                and not isinstance(have, bool) else have == value
            if not same:
                fail(f"{sid} {name}: {key} is {have!r}, expected {value!r}")
    steps_of[sid] = names
    notes = s.get("notes")
    if not isinstance(notes, dict) or sorted(notes) != sorted(names) \
            or not all(isinstance(v, str) and v.strip() for v in notes.values()):
        fail(f"{sid}: notes {str(notes)[:300]}, expected a non-empty text for each of {names}")
ok("deck.load: optima (start, input_scaling, leak with dissolves) then zero_input (start 1.5 s, activity 1.8 s "
   "autoplay), titles and notes keys")

notes = slides[0]["notes"]
for name, text in notes.items():
    if "{" in text or "}" in text:
        fail(f"optima {name} notes still hold an unevaluated f-string: {text[:200]!r}")
med = {s: tmed_strings(s) for s in ("henon", "lorenz", "chen", "rossler")}
weak = ("henon", "lorenz", "chen")
wanted = {"start": [", ".join(med[s]["spectral_radius"] for s in weak)],
          "input_scaling": [", ".join(med[s]["input_scaling"] for s in weak)],
          "leak": [med[s]["leak_rate"] for s in ("lorenz", "chen", "rossler", "henon")]}
for name, parts in wanted.items():
    for part in parts:
        if part not in re.sub(r"\s+", " ", notes[name]):
            fail(f"optima {name} notes lack {part!r}, computed from the campaign data: {notes[name][:300]!r}")
ok(f"Optima's notes are computed from the data (medians {wanted['start'][0]}; {wanted['input_scaling'][0]})")

# ── render_frame ─────────────────────────────────────────────────────────────
frames_dir = work / "frames"
frames_dir.mkdir()
# render_frame must render no video: watch the deck folder, the frames, the home, Manim's default media folder and a
# temp folder of its own (TMPDIR for the tool and its workers), so other processes' videos do not count.
private_tmp = work / "tmp"
private_tmp.mkdir()
watched = (folder, frames_dir, private_tmp, home, ROOT / "media")
before = mp4s(*watched)
frames = {}
for sid, names in steps_of.items():
    box, refs = REFS[sid]
    for k, name in enumerate(names):
        out = frames_dir / f"{sid}.{k}.png"
        res = call(home, "render_frame", {"dir": str(folder), "slide": sid, "step": k, "out": str(out)},
                   env={"TMPDIR": str(private_tmp)})
        if (res.get("width"), res.get("height")) != (W, H):
            fail(f"render_frame {sid} {name}: {res.get('width')}x{res.get('height')}, expected {W}x{H}")
        png = pathlib.Path(res.get("png") or out)
        if not png.exists():
            fail(f"render_frame {sid} {name}: no PNG at {png}")
        img = image(png)
        if img.shape[:2] != (H, W):
            fail(f"render_frame {sid} {name}: the PNG is {img.shape[1]}x{img.shape[0]}, expected {W}x{H}")
        objects = res.get("objects")
        if not isinstance(objects, list) or not objects:
            fail(f"render_frame {sid} {name}: no objects")
        for o in objects:
            if o.get("visible"):
                x, y, w, h = (o.get(key) for key in ("x", "y", "w", "h"))
                if not all(isinstance(v, (int, float)) for v in (x, y, w, h)) \
                        or x < -1 or y < -1 or x + w > W + 1 or y + h > H + 1:
                    fail(f"render_frame {sid} {name}: visible object {o} is not inside the {W}x{H} frame")
        mean, worst = same_picture(crop(img, box), image(REFERENCE / refs[k]),
                                   f"{sid} {name} frame vs the original ({refs[k]})", FRAME_MEAN, FRAME_TILE)
        ok(f"{sid} {name}: frame matches {refs[k]} (mean {mean:.2f}, worst tile {worst:.2f}), "
           f"{len(objects)} objects in frame")
        frames[sid, k] = img
new = sorted(mp4s(*watched) - before)
if new:
    fail(f"render_frame wrote video files: {new[:5]}")
ok("render_frame wrote no .mp4")

# ── render_clips ─────────────────────────────────────────────────────────────
for sid, names in steps_of.items():
    out_dir = work / f"clips-{sid}"
    res = call(home, "render_clips", {"dir": str(folder), "slide": sid, "quality": "final", "out_dir": str(out_dir)})
    clips = res.get("clips")
    if not isinstance(clips, list) or len(clips) != len(names):
        fail(f"render_clips {sid}: {len(clips) if isinstance(clips, list) else clips!r} clips, "
             f"expected one per step {names}")
    want_frames, slack = FRAMES[sid]
    for k, (clip, name) in enumerate(zip(clips, names)):
        if clip.get("step") not in (name, k):
            fail(f"render_clips {sid}: clip {k} is for step {clip.get('step')!r}, expected {name!r}")
        path = pathlib.Path(clip.get("file", ""))
        if not path.is_file():
            fail(f"render_clips {sid} {name}: no file at {path}")
        facts = check_clip(path, W, H, f"{sid} {name} clip")
        if abs(facts["frames"] - want_frames[k]) > slack:
            fail(f"{sid} {name} clip has {facts['frames']} frames, expected {want_frames[k]} (within {slack})")
        if abs(int(clip.get("frames", -99)) - facts["frames"]) > 1:
            fail(f"{sid} {name}: render_clips says {clip.get('frames')} frames, the file has {facts['frames']}")
        last = image(clip_frame(path, "last", work / f"{sid}.{k}.last.png"))
        mean, worst = same_picture(last, frames[sid, k], f"{sid} {name} clip's last frame vs render_frame",
                                   CLIP_MEAN, CLIP_TILE)
        first = image(clip_frame(path, "first", work / f"{sid}.{k}.first.png"))
        if k > 0:
            same_picture(first, frames[sid, k - 1], f"{sid} {name} clip's first frame vs the previous step's frame",
                         CLIP_MEAN, CLIP_TILE)
        elif sid == "zero_input":
            same_picture(crop(first, CLIP_BOX), image(REFERENCE / "zero_input.start.first.png"),
                         "zero_input start clip's first frame vs the original", FRAME_MEAN, FRAME_TILE)
        ok(f"{sid} {name} clip: {facts['frames']} frames, h264 yuv420p 30 fps faststart, ends on its frame "
           f"(mean {mean:.2f}, worst tile {worst:.2f})" + (", starts on the previous one" if k else ""))

draft_dir = work / "draft"
res = call(home, "render_clips", {"dir": str(folder), "slide": "zero_input", "quality": "draft",
                                  "out_dir": str(draft_dir)})
for clip in res.get("clips") or fail("draft render_clips gave no clips"):
    check_clip(clip["file"], 960, 540, f"draft zero_input {clip.get('step')} clip")
ok("draft clips are 960x540")

# ── a deck made like the app makes one (create, then import-slide) ─────────────
made = work / "hello.scn"
tool(SCN_TOOL, "create", made, "--title", "Hello")
tool(SCN_TOOL, "import-slide", made, FIXTURES / "hello.py")
hello_dir = work / "hello"
tool(SCN_TOOL, "extract", made, hello_dir)
hello = call(home, "deck.load", {"dir": str(hello_dir)})
if [s.get("id") for s in hello.get("slides", [])] != ["hello"] or \
        [st.get("name") for st in hello["slides"][0].get("steps", [])] != ["start", "formula"]:
    fail(f"deck.load of a created deck with hello.py: {str(hello)[:300]}")
for k in (0, 1):
    out = work / f"hello-{k}.png"
    call(home, "render_frame", {"dir": str(hello_dir), "slide": "hello", "step": k, "out": str(out)})
    img = image(out)
    if img.shape[:2] != (H, W):
        fail(f"hello step {k}: frame is {img.shape[1]}x{img.shape[0]}")
    if tuple(int(v) for v in img[5, 5]) != (255, 255, 255):
        fail(f"hello step {k}: the background is {img[5, 5]}, expected the default theme's BG #FFFFFF")
    if float((img.mean(axis=2) < 128).mean()) < 0.002:
        fail(f"hello step {k}: nothing dark drawn on the frame")
ok("a deck made with create + import-slide renders hello.py on the default theme")

# ── PORTING.md ───────────────────────────────────────────────────────────────
porting = deck_source() / "PORTING.md"
if not porting.is_file():
    fail(f"{porting} is missing")
text = porting.read_text()
if len(text) < 300 or "ZeroInput" not in text or "Optima" not in text:
    fail(f"{porting} must describe the port of ZeroInput and Optima (300+ characters; has {len(text)})")
ok(f"{porting.name} names ZeroInput and Optima ({len(text)} characters)")

print("language ok")
