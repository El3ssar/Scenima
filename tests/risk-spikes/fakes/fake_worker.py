"""Stand-in worker for the negative controls. FAKE_MODE: good, offset (panel 10 px off), noerror, colour, slow."""
import json
import os
import sys

from PIL import Image, ImageDraw

mode = os.environ.get("FAKE_MODE", "good")
for line in sys.stdin:
    req = json.loads(line)
    i, params = req["id"], req["params"]
    if req["method"] == "shutdown":
        print(json.dumps({"id": i, "result": {}}), flush=True)
        break
    if params["slide"] != "Probe" and mode != "noerror":
        print(json.dumps({"id": i, "error": {"message": "no slide Missing"}}), flush=True)
        continue
    step = params["step"]
    px, py = (760, 440) if step == 0 else (960, 340)
    if mode == "offset":
        px += 10
    img = Image.new("RGB", (1920, 1080), "black")
    ImageDraw.Draw(img).rectangle([px, py, px + 400, py + 200], fill="#ff0000" if mode == "colour" else "#3366ff")
    img.save(params["out"])
    objects = [{"name": "panel", "visible": True, "x": px, "y": py, "w": 400, "h": 200},
               {"name": "title", "visible": step < 2, "x": 120, "y": 100, "w": 200, "h": 50},
               {"name": "eq", "visible": step >= 1, "x": 120, "y": 300, "w": 300, "h": 60}]
    print(json.dumps({"id": i, "result": {"png": params["out"], "width": 1920, "height": 1080, "ms": 5000.0 if mode == "slow" else 1.0,
                                          "objects": objects}}), flush=True)
