"""Shared helpers for the walking-skeleton checks (run with py.sh: Python 3.12, NumPy, Pillow)."""
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = ROOT / "tests" / "walking-skeleton"
FIXTURES = HERE / "fixtures"
REFERENCE = FIXTURES / "reference"
WORK = pathlib.Path(os.environ.get("WS_WORK", ROOT / "target" / "walking-skeleton"))  # shared: runtimes, caches
CLIP_BOX = (100, 175, 1720, 820)                      # x, y, w, h: where the defense deck's Manim clips sit
PLOT_BOX = (100, 180, 1720, 780)                      # where Optima's picture sits


def fail(message):
    sys.exit(f"FAIL: {message}")


def ok(message):
    print(f"ok: {message}")


def command(env_name, default):
    """The tool under test: the default command, or an override (used by the negative controls)."""
    value = os.environ.get(env_name)
    return shlex.split(value) if value else list(default)


def example(package, name, features=()):
    """A cargo example as a command; quiet build, so stdout carries only the tool's JSON."""
    argv = ["cargo", "run", "-q", "-p", package]
    for f in features:
        argv += ["--features", f]
    return argv + ["--example", name, "--"]


SCN_TOOL = ("WS_SCN_TOOL", example("scn-core", "scn_tool"))
RUNTIME = ("WS_RUNTIME", example("scn-runtime", "runtime"))
RENDER = ("WS_RENDER", example("scn-runtime", "render"))
PLAYER = ("WS_PLAYER", example("scn-media", "player"))
APP = ("WS_APP", ["cargo", "run", "-q", "-p", "scenima", "--"])
EXPORT = ("WS_EXPORT", ["cargo", "run", "-q", "-p", "scenima", "--", "export"])


def run(argv, timeout=1800, check=True, env=None, cwd=None):
    """Run a command; returns the CompletedProcess. With check, a non-zero exit fails the check."""
    full_env = dict(os.environ, **(env or {}))
    try:
        proc = subprocess.run(argv, cwd=cwd or ROOT, capture_output=True, text=True, timeout=timeout, env=full_env)
    except subprocess.TimeoutExpired:
        fail(f"{' '.join(map(str, argv))} took longer than {timeout} s")
    if check and proc.returncode != 0:
        fail(f"{' '.join(map(str, argv))} exited {proc.returncode}\n{proc.stderr[-4000:]}")
    return proc


def tool(spec, *args, timeout=1800, env=None, check=True):
    """Run a dev tool (spec from above) and parse the single JSON value it prints."""
    proc = run(command(*spec) + [str(a) for a in args], timeout=timeout, env=env, check=check)
    if not check and proc.returncode != 0:
        return proc
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        fail(f"{' '.join(map(str, command(*spec) + list(args)))} printed no single JSON value:\n{proc.stdout[-2000:]}")


def json_lines(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                fail(f"not a JSON line on stdout: {line[:200]!r}")
    return out


def tempdir(name):
    path = pathlib.Path(tempfile.mkdtemp(prefix=f"ws-{name}-"))
    return path


def shared_home():
    """A Scenima home shared by the checks (its runtime is installed once and reused)."""
    home = WORK / "home"
    home.mkdir(parents=True, exist_ok=True)
    return home


def deck_source():
    """The ported defense deck's source folder (override with WS_DECK_SOURCE)."""
    return pathlib.Path(os.environ.get("WS_DECK_SOURCE", ROOT / "examples" / "defense"))


def build_deck(out, source=None, title="Defense (port)"):
    """Build a .scn from a source folder with scn_tool; returns its info."""
    tool(SCN_TOOL, "build", source or deck_source(), out, "--title", title)
    return tool(SCN_TOOL, "info", out)


# ── images ────────────────────────────────────────────────────────────────────
def image(path):
    import numpy as np
    from PIL import Image
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB")).astype(np.float32)


def crop(img, box):
    x, y, w, h = box
    return img[y:y + h, x:x + w]


def difference(a, b, tile=80):
    """Mean absolute difference per channel (0-255) and the worst tile's mean."""
    import numpy as np
    if a.shape != b.shape:
        fail(f"image sizes differ: {a.shape} and {b.shape}")
    d = np.abs(a - b).mean(axis=2)
    h, w = d.shape
    worst = max(float(d[i:i + tile, j:j + tile].mean()) for i in range(0, h, tile) for j in range(0, w, tile))
    return float(d.mean()), worst


def same_picture(a, b, what, mean_max, tile_max, tile=80):
    mean, worst = difference(a, b, tile)
    if mean > mean_max or worst > tile_max:
        fail(f"{what}: mean difference {mean:.2f} (max {mean_max}), worst {tile}px tile {worst:.2f} (max {tile_max})")
    return mean, worst


# ── video ─────────────────────────────────────────────────────────────────────
def probe(path):
    """ffprobe facts about the first video stream: codec, pix_fmt, width, height, fps, frames, seconds."""
    proc = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                "stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_read_frames:format=duration",
                "-of", "json", str(path)], timeout=300)
    data = json.loads(proc.stdout)
    s = data["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return {"codec": s["codec_name"], "pix_fmt": s["pix_fmt"], "width": int(s["width"]), "height": int(s["height"]),
            "fps": float(num) / float(den), "frames": int(s["nb_read_frames"]),
            "seconds": float(data["format"]["duration"])}


def faststart(path):
    """True when the moov box comes before the mdat box (top level)."""
    data = pathlib.Path(path).read_bytes()
    pos, order = 0, []
    while pos + 8 <= len(data):
        size = int.from_bytes(data[pos:pos + 4], "big")
        kind = data[pos + 4:pos + 8].decode("latin-1")
        if size == 1:
            size = int.from_bytes(data[pos + 8:pos + 16], "big")
        elif size == 0:
            size = len(data) - pos
        order.append(kind)
        if size < 8:
            break
        pos += size
    return "moov" in order and "mdat" in order and order.index("moov") < order.index("mdat")


def clip_frame(path, which, out_png):
    """Extract the first or last frame of a clip as PNG with the ffmpeg CLI."""
    if which == "first":
        argv = ["ffmpeg", "-v", "error", "-y", "-i", str(path), "-frames:v", "1", str(out_png)]
    else:
        argv = ["ffmpeg", "-v", "error", "-y", "-sseof", "-0.5", "-i", str(path), "-update", "1", "-q:v", "1",
                str(out_png)]
    run(argv, timeout=300)
    return out_png


def check_clip(path, width, height, what):
    facts = probe(path)
    if facts["codec"] != "h264" or facts["pix_fmt"] != "yuv420p":
        fail(f"{what}: {facts['codec']} {facts['pix_fmt']}, expected h264 yuv420p")
    if (facts["width"], facts["height"]) != (width, height):
        fail(f"{what}: {facts['width']}x{facts['height']}, expected {width}x{height}")
    if abs(facts["fps"] - 30) > 0.01:
        fail(f"{what}: {facts['fps']} fps, expected 30")
    if not faststart(path):
        fail(f"{what}: not +faststart (moov after mdat)")
    return facts


def cleanup(*paths):
    for p in paths:
        shutil.rmtree(p, ignore_errors=True)
