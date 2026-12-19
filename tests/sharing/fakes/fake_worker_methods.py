"""The worker's deck.load, render_frame and render_clips (README "Runtime and workers", "Rendering"), faked without
Manim for the negative controls: frames are white 1920 x 1080 PNGs with the reference crops pasted where the original
deck drew them; clips are made with the ffmpeg CLI and cross-fade from the previous step's frame to this step's.
Usage: fake_worker_methods.py [--home HOME] METHOD PARAMS_JSON (prints the result JSON). fake_render.py imports it.
FAKE_MODE picks a flaw: good, shifted (frames offset 12 px), steps (zero_input activity not autoplay), long
(zero_input activity clip 90 frames), nofaststart, pixfmt (yuv444p clips), notes (Optima notes not evaluated),
mp4 (render_frame also writes an .mp4), draft (draft clips at 1920 x 1080)."""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

MODE = os.environ.get("FAKE_MODE", "good")
HERE = pathlib.Path(__file__).resolve().parents[1]
REF = HERE.parent / "walking-skeleton" / "fixtures" / "reference"
W, H = 1920, 1080
CLIP_BOX = (100, 175)
PLOT_BOX = (100, 180)
# Generated frames and clips, named by what makes them differ, so they are reused across modes and, in the checks
# cache, across runs.
MEDIA = pathlib.Path(os.environ.get("SCENIMA_CHECKS") or tempfile.gettempdir()) / "fake-media"


def step(name, seconds=1.0, autoplay=False, transition=None, transition_seconds=0.0, animated=True):
    return {"name": name, "seconds": seconds, "autoplay": autoplay, "loop": False, "transition": transition,
            "transition_seconds": transition_seconds, "animated": animated}


SLIDES = {
    "ZeroInput": {
        "title": "Zero input",
        "steps": [step("start", 1.5, False), step("activity", 1.8, MODE != "steps")],
        "pictures": ["zero_input.start.last.png", "zero_input.activity.last.png"],
        "first": "zero_input.start.first.png",
        "box": CLIP_BOX,
        "frames": [46, 90 if MODE == "long" else 55],
        "notes": {"start": "The state update at spectral radius 1.5; the input is set to zero and drops out.",
                  "activity": "The equation and rho = 1.5 move to the header; the activity of the zero-input reservoir."},
    },
    "Hello": {
        "title": "Hello",
        "steps": [step("start", autoplay=True), step("formula", autoplay=True)],
        "pictures": ["mark", "mark"],
        "first": None,
        "box": CLIP_BOX,
        "frames": [30, 30],
        "notes": {"start": "Hello.", "formula": "A formula."},
    },
    "Optima": {
        "title": "Optimal hyperparameters",
        "steps": [step("start", animated=False),
                  step("input_scaling", transition="dissolve", transition_seconds=0.5, animated=False),
                  step("leak", transition="dissolve", transition_seconds=0.5, animated=False)],
        "pictures": ["optima.rows1.png", "optima.rows2.png", "optima.rows3.png"],
        "first": None,
        "box": PLOT_BOX,
        "frames": [1, 15, 15],
        "notes": {
            "start": "[c0] Spectral radius. For Henon, Lorenz and Chen the best tenth presses against the lower edge, "
                     + ("medians {rho_medians}" if MODE == "notes" else "medians 0.54, 0.52, 0.53")
                     + " and Rossler sits around 1.0.",
            "input_scaling": "[c1] Input scaling. Weak drive, medians "
                             + ("{input_medians}" if MODE == "notes" else "0.11, 0.14, 0.13")
                             + "; Rossler around 2.9.",
            "leak": "[c2] And the leak: medians 0.93 and 0.95, Rossler 0.24, Henon 0.84.",
        },
    },
}


def die(message):
    sys.stderr.write(message + "\n")
    sys.exit(1)


def spec(cls):
    return SLIDES.get(cls) or {"title": cls, "steps": [step("start")], "pictures": [None], "first": None,
                               "box": CLIP_BOX, "frames": [1], "notes": {}}


def manifest_slides(deck_dir):
    return json.loads((pathlib.Path(deck_dir) / "manifest.json").read_text())["slides"]


def find(deck_dir, slide_id):
    for s in manifest_slides(deck_dir):
        if s["id"] == slide_id:
            return s
    die(f"no slide {slide_id!r}")


def step_index(cls, which):
    names = [s["name"] for s in spec(cls)["steps"]]
    if isinstance(which, int) and 0 <= which < len(names):
        return which
    die(f"no step {which!r} in {cls}")


def deck_load(deck_dir):
    out = []
    for s in manifest_slides(deck_dir):
        sp = spec(s["class"])
        out.append({"id": s["id"], "class": s["class"], "title": sp["title"], "steps": sp["steps"],
                    "notes": sp["notes"]})
    return {"slides": out}


def picture(name):
    """A white frame with a reference crop pasted at its box (offset 12 px when shifted); cached PNG path."""
    from PIL import Image
    MEDIA.mkdir(parents=True, exist_ok=True)
    key, box = name
    shift = 12 if MODE == "shifted" else 0
    path = MEDIA / f"frame-{key or 'empty'}-{box[0]}-{box[1]}-{shift}.png"
    if not path.exists():
        im = Image.new("RGB", (W, H), "white")
        if key == "mark":
            from PIL import ImageDraw
            ImageDraw.Draw(im).rectangle((660, 440, 1260, 640), fill=(20, 20, 20))
        elif key:
            with Image.open(REF / key) as ref:
                im.paste(ref.convert("RGB"), (box[0] + shift, box[1] + shift))
        tmp = path.with_suffix(f".{os.getpid()}.tmp.png")
        im.save(tmp, compress_level=1)
        os.replace(tmp, path)
    return path


def frame_path(cls, k):
    sp = spec(cls)
    return picture((sp["pictures"][k], sp["box"]))


def render_frame(deck_dir, slide_id, which, out):
    cls = find(deck_dir, slide_id)["class"]
    k = step_index(cls, which)
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(frame_path(cls, k), out)
    if MODE == "mp4":
        out.with_suffix(".mp4").write_bytes(b"\0\0\0\x18ftypisom")
    x, y = spec(cls)["box"]
    objects = [{"name": "title", "visible": True, "x": 100, "y": 60, "w": 900, "h": 70},
               {"name": f"picture_{k}", "visible": True, "x": x, "y": y, "w": 1720, "h": 780}]
    return {"png": str(out), "width": W, "height": H, "objects": objects}


def opening_path(cls):
    """The slide's opening picture: the first step's clip starts on it."""
    sp = spec(cls)
    return picture((sp["first"], sp["box"])) if sp["first"] else frame_path(cls, 0)


def clip_path(cls, k, quality):
    """Step k's clip: from the previous step's frame (or the slide's first frame) to step k's frame."""
    sp = spec(cls)
    n = sp["frames"][k]
    a = frame_path(cls, k - 1) if k > 0 else opening_path(cls)
    b = frame_path(cls, k)
    size = (960, 540) if quality == "draft" and MODE != "draft" else (W, H)
    pix = "yuv444p" if MODE == "pixfmt" else "yuv420p"
    key = hashlib.sha256(f"{a}|{b}|{n}|{size}|{pix}|{MODE == 'nofaststart'}".encode()).hexdigest()[:20]
    path = MEDIA / f"clip-{key}.mp4"
    if path.exists():
        return path, n
    MEDIA.mkdir(parents=True, exist_ok=True)
    d = max((n - 1) / 30, 1 / 30)
    mix = f"min(1,T/{d:.6f})"
    graph = (f"[0:v]format=gbrp[a];[1:v]format=gbrp[b];[a][b]blend=all_expr='A*(1-{mix})+B*{mix}',"
             f"scale={size[0]}:{size[1]}:flags=bicubic,format={pix}")
    tmp = path.with_suffix(f".{os.getpid()}.tmp.mp4")
    argv = ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", str(a),
            "-loop", "1", "-framerate", "30", "-i", str(b), "-filter_complex", graph, "-frames:v", str(n),
            "-r", "30", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "6", "-pix_fmt", pix, "-threads", "2"]
    if MODE != "nofaststart":
        argv += ["-movflags", "+faststart"]
    proc = subprocess.run(argv + [str(tmp)], capture_output=True, text=True)
    if proc.returncode != 0:
        die(f"ffmpeg failed: {proc.stderr[-2000:]}")
    os.replace(tmp, path)
    return path, n


def render_clips(deck_dir, slide_id, quality, out_dir):
    cls = find(deck_dir, slide_id)["class"]
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    clips = []
    for k, st in enumerate(spec(cls)["steps"]):
        src, n = clip_path(cls, k, quality)
        dest = out_dir / f"{slide_id}.{st['name']}.mp4"
        shutil.copyfile(src, dest)
        clips.append({"step": st["name"], "file": str(dest), "frames": n, "seconds": round(n / 30, 4)})
    opening = out_dir / "opening.png"
    shutil.copyfile(opening_path(cls), opening)
    return {"clips": clips, "opening": str(opening)}


def call(method, params):
    if method == "deck.load":
        return deck_load(params["dir"])
    if method == "render_frame":
        return render_frame(params["dir"], params["slide"], params["step"], params["out"])
    if method == "render_clips":
        return render_clips(params["dir"], params["slide"], params.get("quality", "final"), params["out_dir"])
    die(f"unknown method {method}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--home"]:        # fake_runtime.py passes --home HOME first
        args = args[2:]
    print(json.dumps(call(args[0], json.loads(args[1]))))
