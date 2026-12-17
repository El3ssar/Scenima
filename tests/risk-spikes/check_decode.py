"""S4 acceptance: both decoders turn a 1080p60 H.264 clip into correct BGRA frames, and the GPUI player reports its pacing."""
import json
import platform
import subprocess

import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from common import ROOT, command, fail, findings, run

CLIPS = ROOT / "target/spike-clips"
CLIP = CLIPS / "testsrc2_1080p60.mp4"
FRAMES, W, H, PROBE, TILE = 600, 1920, 1080, 300, 120
BENCH = command("SPIKE_DECODE_BENCH",
                ["cargo", "run", "-q", "--release", "-p", "spike-decode", "--features", "ffmpeg", "--bin", "decode-bench", "--"])
PLAY = command("SPIKE_DECODE_PLAY",
               ["cargo", "run", "-q", "--release", "-p", "spike-decode", "--features", "ffmpeg", "--bin", "decode-play", "--"])
BACKENDS = ["avf", "ffmpeg"] if platform.system() == "Darwin" else ["ffmpeg"]

CLIPS.mkdir(parents=True, exist_ok=True)
if not CLIP.exists():
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=60", "-t", "10",
         "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", str(CLIP)])
reference = subprocess.run(
    ["ffmpeg", "-v", "error", "-i", str(CLIP), "-vf", f"select=eq(n\\,{PROBE})", "-frames:v", "1",
     "-f", "rawvideo", "-pix_fmt", "bgra", "-"], capture_output=True, check=True).stdout
if len(reference) != W * H * 4:
    fail("could not decode the reference frame with the ffmpeg CLI")

for backend in BACKENDS:
    dump = CLIPS / f"{backend}_{PROBE}.bgra"
    dump.unlink(missing_ok=True)
    stats = json.loads(run([*BENCH, "--backend", backend, "--frame", str(PROBE), "--dump", str(dump), str(CLIP)]))
    need = {"backend", "frames", "width", "height", "seconds", "fps", "p50_ms", "p99_ms"}
    if not need <= stats.keys():
        fail(f"{backend}: bench output lacks {sorted(need - stats.keys())}")
    if (stats["backend"], stats["frames"], stats["width"], stats["height"]) != (backend, FRAMES, W, H):
        fail(f"{backend}: decoded {stats}, expected {FRAMES} frames of {W}x{H}")
    data = dump.read_bytes() if dump.exists() else b""
    if len(data) != W * H * 4:
        fail(f"{backend}: frame dump has {len(data)} bytes, expected {W * H * 4} (tightly packed BGRA)")
    # Every pixel is compared, per 120 x 120 tile: the mean colour error must stay low overall and in every tile,
    # so a corrupt region cannot hide behind a good average. Measured AVFoundation: 9.6 overall, 18.5 worst tile.
    total, worst, worst_at = 0, 0.0, (0, 0)
    for ty in range(H // TILE):
        for tx in range(W // TILE):
            tile = 0
            for y in range(ty * TILE, (ty + 1) * TILE):
                o = (y * W + tx * TILE) * 4
                a, b = data[o:o + TILE * 4], reference[o:o + TILE * 4]
                tile += sum(abs(a[i] - b[i]) for i in range(TILE * 4) if i % 4 != 3)
            total += tile
            if tile / (TILE * TILE * 3) > worst:
                worst, worst_at = tile / (TILE * TILE * 3), (tx * TILE, ty * TILE)
    diff = total / (W * H * 3)
    if diff > 12:
        fail(f"{backend}: frame {PROBE} differs from the reference by {diff:.1f} on average (BGRA order? stride?)")
    if worst > 30:
        fail(f"{backend}: frame {PROBE} differs by {worst:.1f} in the tile at {worst_at} (corrupt region?)")
    print(f"ok: {backend} {stats['fps']:.0f} fps decode, p99 {stats['p99_ms']:.2f} ms, frame error {diff:.1f} "
          f"(worst tile {worst:.1f})")

    play = json.loads(run([*PLAY, "--backend", backend, "--seconds", "5", str(CLIP)]))
    need = {"backend", "presented", "late", "dropped", "fps"}
    if not need <= play.keys() or not all(isinstance(play[k], (int, float)) for k in need - {"backend"}):
        fail(f"{backend}: player output {play} lacks numeric {sorted(need - {'backend'})}")
    due = 5 * 60  # 5 s of a 60 fps clip
    if not (0.9 * due <= play["presented"] + play["dropped"] <= 1.1 * due) or not 0 <= play["late"] <= play["presented"]:
        fail(f"{backend}: player numbers are inconsistent with 5 s at 60 fps (presented + dropped ~ {due}): {play}")
    if play["presented"] < 0.9 * due or play["dropped"] > 0.1 * due:
        fail(f"{backend}: the player must show at least {0.9 * due:.0f} of {due} frames and drop at most "
             f"{0.1 * due:.0f}: {play}")
    print(f"ok: {backend} player presented {play['presented']}, late {play['late']}, dropped {play['dropped']}")

findings("docs/spikes/s4-decode.md", must_mention=["AVFoundation", "FFmpeg", "licen"])
print("decode ok")
