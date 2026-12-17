"""Stand-in decoder for the negative controls. FAKE_MODE: good, rgba (wrong channel order), short (599 frames),
oneframe (the player shows one frame), alldropped (the player drops every frame),
patch (one 240 x 240 region of the frame is corrupted).
Bench: fake_decode.py bench --backend B --frame N --dump PATH CLIP. Player: fake_decode.py play --backend B ..."""
import json
import os
import subprocess
import sys

mode = os.environ.get("FAKE_MODE", "good")
args = sys.argv[1:]
backend = args[args.index("--backend") + 1]
if args[0] == "play":
    shown, dropped = {"oneframe": (1, 3), "alldropped": (0, 300)}.get(mode, (297, 3))
    print(json.dumps({"backend": backend, "presented": shown, "late": min(2, shown), "dropped": dropped,
                      "fps": 59.6 if shown else 0.0}))
    sys.exit()
frame, dump, clip = int(args[args.index("--frame") + 1]), args[args.index("--dump") + 1], args[-1]
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", clip, "-vf", f"select=eq(n\\,{frame})", "-frames:v", "1",
                      "-f", "rawvideo", "-pix_fmt", "rgba" if mode == "rgba" else "bgra", "-"],
                     capture_output=True, check=True).stdout
if mode == "patch":
    raw = bytearray(raw)
    for y in range(600, 840):
        o = (y * 1920 + 900) * 4
        raw[o:o + 240 * 4] = bytes(255 - v for v in raw[o:o + 240 * 4])
open(dump, "wb").write(raw)
print(json.dumps({"backend": backend, "frames": 599 if mode == "short" else 600, "width": 1920, "height": 1080,
                  "seconds": 2.0, "fps": 300.0, "p50_ms": 3.0, "p99_ms": 5.0}))
