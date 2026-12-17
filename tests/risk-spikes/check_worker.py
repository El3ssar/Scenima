"""S3 acceptance: the worker renders the frame at each step and returns per-object bounds in px.

Run with the spike's own Python (spikes/worker/python/.venv), which has Pillow through Manim."""
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from common import ROOT, command, fail, findings, run

PY = ROOT / "spikes/worker/python/.venv/bin/python"
WORKER = command("SPIKE_WORKER", [str(PY), "-m", "scenima_spike.worker"])
RUST = command("SPIKE_WORKER_RUST", ["cargo", "test", "-p", "spike-worker", "--", "--include-ignored"])
WARM_MS = 1500  # a warm frame must come from one captured frame, not a rendered video
FIXTURE = str(ROOT / "tests/risk-spikes/fixtures/worker_slide.py")
TOL = 3


def near(a, b):
    return abs(a - b) <= TOL


env = {**os.environ, "PYTHONPATH": str(ROOT / "spikes/worker/python")}
proc = subprocess.Popen(WORKER, cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)


def call(i, method, params):
    proc.stdin.write(json.dumps({"id": i, "method": method, "params": params}) + "\n")
    proc.stdin.flush()
    line = proc.stdout.readline()
    if not line:
        fail(f"worker closed its output on request {i}")
    reply = json.loads(line)
    if reply.get("id") != i:
        fail(f"reply id {reply.get('id')} != {i}")
    return reply


out = Path(tempfile.mkdtemp())
started = time.time()
frames = {}
warm = []
try:
    for step in (0, 1, 2):
        t = time.monotonic()
        reply = call(step + 1, "render_frame",
                     {"file": FIXTURE, "slide": "Probe", "step": step, "out": str(out / f"step{step}.png")})
        if "result" not in reply:
            fail(f"step {step}: {reply}")
        r = reply["result"]
        if (r.get("width"), r.get("height")) != (1920, 1080) or not isinstance(r.get("ms"), (int, float)):
            fail(f"step {step}: bad frame header {r}")
        frames[step] = {o["name"]: o for o in r["objects"]}
        if step:
            warm.append(r["ms"])
        print(f"step {step}: {r['ms']:.0f} ms reported, {1000 * (time.monotonic() - t):.0f} ms round trip")
    bad = call(9, "render_frame", {"file": FIXTURE, "slide": "Missing", "step": 0, "out": str(out / "x.png")})
    if "error" not in bad or not bad["error"].get("message"):
        fail(f"an unknown slide must give an error reply, got {bad}")
    alive = call(10, "render_frame", {"file": FIXTURE, "slide": "Probe", "step": 0, "out": str(out / "again.png")})
    if "result" not in alive:
        fail("the worker must keep serving after an error")
    warm.append(alive["result"]["ms"])
    call(11, "shutdown", {})
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        fail("the worker did not exit after shutdown")
finally:
    if proc.poll() is None:
        proc.kill()


def box(step, name, visible=True):
    o = frames[step].get(name)
    if o is None:
        fail(f"step {step}: object {name!r} is not reported")
    if o["visible"] is not visible:
        fail(f"step {step}: {name} visible={o['visible']}, expected {visible}")
    return o


p = box(0, "panel")
if not (near(p["x"], 760) and near(p["y"], 440) and near(p["w"], 400) and near(p["h"], 200)):
    fail(f"step 0 panel bounds {p}, expected x=760 y=440 w=400 h=200")
t = box(0, "title")
if not (near(t["x"], 120) and near(t["y"], 100) and t["w"] > 50 and t["h"] > 20):
    fail(f"step 0 title bounds {t}, expected its top left at (120, 100)")
box(0, "eq", visible=False)
p = box(1, "panel")
if not (near(p["x"], 960) and near(p["y"], 340)):
    fail(f"step 1 panel bounds {p}, expected x=960 y=340 after the move")
e = box(1, "eq")
if not (near(e["x"], 120) and near(e["y"], 300) and e["w"] > 50):
    fail(f"step 1 formula bounds {e}, expected its top left at (120, 300)")
box(2, "title", visible=False)
box(2, "panel")

from PIL import Image  # noqa: E402

for step, (x, y), colour in ((0, (960, 540), (0x33, 0x66, 0xFF)), (1, (1160, 440), (0x33, 0x66, 0xFF))):
    img = Image.open(out / f"step{step}.png").convert("RGB")
    if img.size != (1920, 1080):
        fail(f"step {step} PNG is {img.size}")
    px = img.getpixel((x, y))
    if any(abs(a - b) > 24 for a, b in zip(px, colour)):
        fail(f"step {step}: pixel {(x, y)} is {px}, expected the panel colour {colour}")

if max(warm) > WARM_MS:
    fail(f"warm frames took {warm} ms; at most {WARM_MS} ms each (render one frame, not the video)")
videos = [p for base in (ROOT, out, Path(tempfile.gettempdir())) for p in base.rglob("*.mp4")
          if "target" not in p.parts and p.stat().st_mtime >= started]
if videos:
    fail(f"rendering frames wrote video files: {videos[:3]}")
print(f"ok: warm frames {', '.join(f'{m:.0f}' for m in warm)} ms, no video written")

run(RUST)
print("ok: Rust WorkerClient integration test")

findings("docs/spikes/s3-worker.md", must_mention=["cold", "warm"])
print("worker ok")
