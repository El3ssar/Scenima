"""A stand-in for the render dev tool (README "Rendering"), for the negative controls. It reads the .scn itself,
keys a real content-hash cache in --cache, and makes frames and clips with fake_worker_methods (no Manim).
A slide whose code contains 'raise' fails. FAKE_MODE picks a flaw: good, nocache (never cached), overinvalidate
(a slide's key covers every slide's code), underinvalidate (lib files left out of the keys), nopriority (--visible
ignored), failcache (a failing slide still leaves a cache file), renderwrongopening (back_to_opening inverted)."""
import hashlib
import json
import os
import pathlib
import shutil
import sys
import tempfile
import time
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fake_worker_methods as worker  # noqa: E402

MODE = os.environ.get("FAKE_MODE", "good")
VERSION = "fake-runtime-0"


def die(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(1)


def digest(*parts):
    h = hashlib.sha256()
    for p in parts:
        b = p if isinstance(p, bytes) else str(p).encode()
        h.update(len(b).to_bytes(8, "little") + b)
    return h.hexdigest()


def same(a, b):
    """README "Rendering": no 80 px tile with a mean absolute RGB difference above 2."""
    import numpy as np
    from PIL import Image
    with Image.open(a) as ia, Image.open(b) as ib:
        x = np.asarray(ia.convert("RGB"), dtype=np.float32)
        y = np.asarray(ib.convert("RGB"), dtype=np.float32)
    if x.shape != y.shape:
        return False
    d = np.abs(x - y).mean(axis=2)
    h, w = d.shape
    return max(float(d[i:i + 80, j:j + 80].mean()) for i in range(0, h, 80) for j in range(0, w, 80)) <= 2


def atomic_copy(src, dest):
    tmp = dest.with_name(dest.name + ".part")
    shutil.copyfile(src, tmp)
    os.replace(tmp, dest)


def main(argv):
    opt, pos, i = {}, [], 0
    while i < len(argv):
        if argv[i].startswith("--"):
            opt[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    start = time.monotonic()
    cache = pathlib.Path(opt["cache"])
    cache.mkdir(parents=True, exist_ok=True)
    quality = opt.get("quality", "draft")
    z = zipfile.ZipFile(pos[0])
    manifest = json.loads(z.read("manifest.json"))
    files = {n: z.read(n) for n in z.namelist()}
    lib = b"".join(n.encode() + b"\0" + files[n] for n in sorted(files) if n.startswith("lib/"))
    assets = b"".join(n.encode() + b"\0" + files[n] for n in sorted(files) if n.startswith("assets/"))
    every_slide = b"".join(files[n] for n in sorted(files) if n.startswith("slides/"))
    base_extra = [assets, files.get("theme.toml", b""), VERSION]
    if MODE != "underinvalidate":
        base_extra.insert(0, lib)
    slides = [s for s in manifest["slides"] if "slide" not in opt or s["id"] == opt["slide"]]
    if not slides:
        die(f"no slide {opt.get('slide')!r}")
    with tempfile.TemporaryDirectory(prefix="fake-render-") as work:
        z.extractall(work)
        jobs = []                                       # (kind, slide, step index)
        for s in slides:
            code = every_slide if MODE == "overinvalidate" else files[s["file"]]
            if b"raise" in files[s["file"]]:
                if MODE == "failcache":
                    (cache / f"{digest(s['id'], code, 'frame', 0, quality)}.png").write_bytes(b"partial")
                die(f"slide {s['id']} failed: RuntimeError")
            s["key"] = digest(s["id"], code, *base_extra)
            steps = worker.spec(s["class"])["steps"]
            s["steps"] = [{"name": st["name"]} for st in steps]
            jobs += [("frame", s, k) for k in range(len(steps))] + [("clips", s, None)]
        if "visible" in opt and MODE != "nopriority":
            vid, vstep = opt["visible"].split(":")
            first = [j for j in jobs if j[0] == "frame" and j[1]["id"] == vid
                     and (str(j[2]) == vstep or j[1]["steps"][j[2]]["name"] == vstep)]
            jobs = first + [j for j in jobs if j not in first]
        order = []
        for kind, s, k in jobs:
            if kind == "frame":
                dest = cache / f"{digest(s['key'], 'frame', k, quality)}.png"
                hit = dest.exists() and MODE != "nocache"
                if not hit:
                    out = pathlib.Path(work) / f"{s['id']}.{k}.png"
                    worker.render_frame(work, s["id"], k, out)
                    atomic_copy(out, dest)
                s["steps"][k].update(frame=str(dest), frame_cached=hit)
                order.append(f"frame {s['id']} {k}")
            else:
                key = digest(s["key"], "clips", quality)
                dests = [cache / f"{key}.{k}.mp4" for k in range(len(s["steps"]))]
                hit = all(d.exists() for d in dests) and MODE != "nocache"
                if not hit:
                    made = worker.render_clips(work, s["id"], quality, pathlib.Path(work) / "clips")["clips"]
                    for clip, dest in zip(made, dests):
                        atomic_copy(clip["file"], dest)
                for st, dest in zip(s["steps"], dests):
                    st.update(clip=str(dest), clip_cached=hit)
                order.append(f"clips {s['id']}")
    out = [{"id": s["id"], "steps": s["steps"]} for s in slides]
    if "slide" not in opt:                                # README "Rendering": back_to_opening on full renders
        for n, (s, o) in enumerate(zip(slides, out)):
            opening, first = worker.opening_path(s["class"]), worker.frame_path(s["class"], 0)
            before = None if n == 0 else worker.frame_path(slides[n - 1]["class"], len(slides[n - 1]["steps"]) - 1)
            fact = not same(opening, first) and (before is None or not same(opening, before))
            o["back_to_opening"] = fact != (MODE == "renderwrongopening")
    print(json.dumps({"slides": out, "order": order, "ms": int((time.monotonic() - start) * 1000)}))


if __name__ == "__main__":
    main(sys.argv[1:])
