"""A stand-in for the render dev tool (README "Rendering", "Stored renders"), for the negative controls. It reads the
.scn itself, keys a real content-hash cache in --cache laid out like the real one (KEY.json step descriptions, KEY.png
frames, KEY.clips/ folders with one KEY.mp4 per step, opening.png and same_start.json), and makes frames and clips
with fake_worker_methods (no Manim). Rendering anything not cached "starts a worker": it needs the runtime, so it
calls SCENIMA_UV when set (a spy fails) and makes HOME/runtime. A slide whose code contains 'raise' fails.
--store and --restore read and write stored renders through fake_scn_tool. FAKE_MODE picks a flaw: good, nocache
(never cached), overinvalidate (a slide's key covers every slide's code), underinvalidate (lib files left out of the
keys), nopriority (--visible ignored), failcache (a failing slide still leaves a cache file), renderwrongopening
(back_to_opening inverted), storestale (--store and --restore keep renders of slides that changed), slowstore
(--store takes 3 s)."""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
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


def keys(files, manifest, quality, every=False):
    """{slide id: {"steps": NAME, "frames": [NAME...], "clips": DIR, "mp4": [NAME...]}} for the current slides."""
    lib = b"".join(n.encode() + b"\0" + files[n] for n in sorted(files) if n.startswith("lib/"))
    assets = b"".join(n.encode() + b"\0" + files[n] for n in sorted(files) if n.startswith("assets/"))
    every_slide = b"".join(files[n] for n in sorted(files) if n.startswith("slides/"))
    base = [assets, files.get("theme.toml", b""), VERSION, quality]
    if MODE != "underinvalidate":
        base.insert(0, lib)
    out = {}
    for s in manifest["slides"]:
        code = every_slide if MODE == "overinvalidate" else files[s["file"]]
        key = digest(s["id"], code, *base)
        n = len(worker.spec(s["class"])["steps"])
        clips = digest(key, "clips")
        out[s["id"]] = {"key": key, "steps": f"{digest(key, 'steps')}.json",
                        "frames": [f"{digest(key, 'frame', k)}.png" for k in range(n)],
                        "clips": f"{clips}.clips", "mp4": [f"{digest(clips, k)}.mp4" for k in range(n)]}
    return out


def names(entry):
    clips = entry["clips"]
    return [entry["steps"], *entry["frames"],
            *[f"{clips}/{m}" for m in entry["mp4"]], f"{clips}/opening.png", f"{clips}/same_start.json"]


def scn_tool():
    import fake_scn_tool
    fake_scn_tool.MODE = "good"
    return fake_scn_tool


def store(cache, deck, out, start):
    tool = scn_tool()
    d = tool.Deck.open(deck)
    files = {n: zipfile.ZipFile(deck).read(n) for n in zipfile.ZipFile(deck).namelist()}
    current = keys(files, json.loads(files["manifest.json"]), "final")
    wanted = {n for e in current.values() for n in names(e)}
    kept = {n: b for n, b in d.renders.items() if n in wanted or MODE == "storestale"}
    for e in current.values():
        clips = cache / e["clips"]
        whole = all((cache / n).is_file() for n in names(e) if n.startswith(e["clips"]))
        for n in names(e):
            if (cache / n).is_file() and (whole or not n.startswith(e["clips"])):
                kept[n] = (cache / n).read_bytes()
        del clips
    d.renders = kept
    if MODE == "slowstore":
        time.sleep(3)
    d.save(out)
    print(json.dumps({"path": str(out), "renders": sorted(kept), "ms": int((time.monotonic() - start) * 1000)}))


def restore(cache, deck, start):
    z = zipfile.ZipFile(deck)
    files = {n: z.read(n) for n in z.namelist()}
    current = keys(files, json.loads(files["manifest.json"]), "final")
    wanted = {n for e in current.values() for n in names(e)}
    copied = []
    for name in sorted(n[len("renders/"):] for n in files if n.startswith("renders/")):
        if (name in wanted or MODE == "storestale") and not (cache / name).exists():
            (cache / name).parent.mkdir(parents=True, exist_ok=True)
            (cache / name).write_bytes(files["renders/" + name])
            copied.append(name)
    print(json.dumps({"copied": copied, "ms": int((time.monotonic() - start) * 1000)}))


def start_worker(home):
    """The real renderer installs the runtime (with uv) before its first worker."""
    uv = os.environ.get("SCENIMA_UV")
    if uv and subprocess.run([uv, "sync", "--frozen"], capture_output=True).returncode != 0:
        die(f"uv failed: {uv}")
    if home:
        (pathlib.Path(home) / "runtime").mkdir(parents=True, exist_ok=True)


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
    if "store" in opt:
        return store(cache, pos[0], opt["store"], start)
    if "restore" in opt:
        return restore(cache, opt["restore"], start)
    quality = opt.get("quality", "draft")
    z = zipfile.ZipFile(pos[0])
    manifest = json.loads(z.read("manifest.json"))
    files = {n: z.read(n) for n in z.namelist() if not n.startswith("renders/")}
    names_of = keys(files, manifest, quality)
    slides = [s for s in manifest["slides"] if "slide" not in opt or s["id"] == opt["slide"]]
    if not slides:
        die(f"no slide {opt.get('slide')!r}")
    started = False
    with tempfile.TemporaryDirectory(prefix="fake-render-") as work:
        for n in files:
            (pathlib.Path(work) / n).parent.mkdir(parents=True, exist_ok=True)
            (pathlib.Path(work) / n).write_bytes(files[n])
        jobs = []                                       # (kind, slide, step index)
        for s in slides:
            e = names_of[s["id"]]
            if b"raise" in files[s["file"]]:
                if MODE == "failcache":
                    (cache / e["frames"][0] if e["frames"] else cache / "x.png").write_bytes(b"partial")
                die(f"slide {s['id']} failed: RuntimeError")
            steps = worker.spec(s["class"])["steps"]
            s["steps"] = [{"name": st["name"]} for st in steps]
            if not (cache / e["steps"]).is_file() or MODE == "nocache":
                if not started:
                    start_worker(opt.get("home"))
                    started = True
            jobs += [("frame", s, k) for k in range(len(steps))] + [("clips", s, None)]
        if "visible" in opt and MODE != "nopriority":
            vid, vstep = opt["visible"].split(":")
            first = [j for j in jobs if j[0] == "frame" and j[1]["id"] == vid
                     and (str(j[2]) == vstep or j[1]["steps"][j[2]]["name"] == vstep)]
            jobs = first + [j for j in jobs if j not in first]
        order = []
        for kind, s, k in jobs:
            e = names_of[s["id"]]
            if kind == "frame":
                dest = cache / e["frames"][k]
                hit = dest.exists() and MODE != "nocache"
                if not hit:
                    if not started:
                        start_worker(opt.get("home"))
                        started = True
                    out = pathlib.Path(work) / f"{s['id']}.{k}.png"
                    worker.render_frame(work, s["id"], k, out)
                    atomic_copy(out, dest)
                s["steps"][k].update(frame=str(dest), frame_cached=hit)
                order.append(f"frame {s['id']} {k}")
            else:
                folder = cache / e["clips"]
                dests = [folder / m for m in e["mp4"]]
                hit = all(d.exists() for d in dests) and (folder / "opening.png").exists() and MODE != "nocache"
                if not hit:
                    if not started:
                        start_worker(opt.get("home"))
                        started = True
                    made = worker.render_clips(work, s["id"], quality, pathlib.Path(work) / "clips")
                    folder.mkdir(parents=True, exist_ok=True)
                    for clip, dest in zip(made["clips"], dests):
                        atomic_copy(clip["file"], dest)
                    same_start = same(made["opening"], s["steps"][0]["frame"])
                    (folder / "same_start.json").write_text(json.dumps(same_start))
                    atomic_copy(made["opening"], folder / "opening.png")
                for st, dest in zip(s["steps"], dests):
                    st.update(clip=str(dest), clip_cached=hit)
                order.append(f"clips {s['id']}")
                desc = {"id": s["id"], "title": worker.spec(s["class"])["title"],
                        "steps": worker.spec(s["class"])["steps"]}
                (cache / e["steps"]).write_text(json.dumps(desc))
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
