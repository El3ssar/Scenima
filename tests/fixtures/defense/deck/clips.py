"""Videos of the blocks. A clip is identified by what its frames contain: every frame is computed (positions, shapes,
colours: fast) but only drawn (slow) if no clip with the same content exists yet. So an edit redraws exactly the clips
it changes, and undoing it redraws nothing.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from manim import ValueTracker, VMobject, config, tempconfig
from manim.renderer.cairo_renderer import CairoRenderer
from PIL import Image

from deck import stage
from deck.paths import BUILD, ROOT
from deck.say import say

STORE = BUILD / "blocks"
MANIM, FPS = Path(sys.executable).parent / "manim", 30
SIZE = {True: "860,410", False: "3440,1640"}        # draft, final


# ── content of the frames ────────────────────────────────────────────────────
class Reader(CairoRenderer):
    """Goes through a scene like Manim does, but describes every frame instead of drawing it."""

    def init(self):
        self.hashes, self.scene_ = {}, None
        self.clip(0)

    def clip(self, k):
        paper = str(config.background_color).upper()
        self.hashes[k] = self.h = hashlib.sha1(b"" if paper == "#FFFFFF" else paper.encode())

    def update_frame(self, scene, mobjects=None, **kw):
        self.scene_ = scene

    def save_static_frame_data(self, scene, static_mobjects):
        self.scene_ = scene

    def get_frame(self):
        return None

    def add_frame(self, frame, num_frames=1):
        if self.skip_animations:
            return
        self.time += num_frames / FPS
        for m in self.camera.get_mobjects_to_display(self.scene_.mobjects):
            if isinstance(m, ValueTracker):
                continue                                                # never drawn
            self.h.update(np.round(m.points, 5).tobytes())
            if isinstance(m, VMobject):
                for a in (m.get_fill_rgbas(), m.get_stroke_rgbas(), m.get_stroke_rgbas(True), m.get_stroke_width(),
                          m.get_stroke_width(True), m.get_sheen_direction(), m.get_sheen_factor()):
                    self.h.update(np.round(np.asarray(a, float), 4).tobytes())
                self.h.update(f"{m.joint_type}{m.cap_style}".encode())
            else:                                                       # images, point clouds
                for a in ("pixel_array", "rgbas", "stroke_width"):
                    if a in m.__dict__:
                        self.h.update(np.asarray(m.__dict__[a]).tobytes())
            self.h.update(b"|")
        self.h.update(f"x{num_frames};".encode())


def _read(cls, seg: str) -> dict[int, str]:
    old = os.environ.get("SEG")
    os.environ["SEG"] = seg
    try:
        with tempconfig({"dry_run": True, "disable_caching": True, "progress_bar": "none", "verbosity": "ERROR",
                         "frame_rate": FPS, "pixel_width": 860, "pixel_height": 410}):
            r = Reader()
            r.init()
            scene = cls(renderer=r)
            scene.setup()
            scene.construct()
    finally:
        os.environ.pop("SEG") if old is None else os.environ.update(SEG=old)
    return {k: h.hexdigest()[:20] for k, h in r.hashes.items()}


def contents(f, script) -> list[str]:
    """Content hash of every click's clip of a slide."""
    out = [""] * len(script._clicks)
    if any(c.moments for c in script._clicks):
        for k, h in _read(type("Block", (stage.Stage,), {"block": staticmethod(f)}), "all").items():
            out[k] = h
    return out


# ── drawing ──────────────────────────────────────────────────────────────────
def encode(frames: list[Path], mp4: Path, work: Path) -> None:
    work.mkdir()
    for k, f in enumerate(frames):
        os.link(f, work / f"f{k:05d}.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(work / "f%05d.png"),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p",
                    "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2:color=white", "-movflags", "+faststart", "-an",
                    str(mp4)], check=True)
    shutil.rmtree(work)


def _frames(f, click: int, draft: bool, work: Path) -> list[Path]:
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONWARNINGS="ignore")
    env["PATH"] = "/Library/TeX/texbin:/opt/homebrew/bin:" + env.get("PATH", "")
    file, name = ROOT / "deck" / "block_scene.py", "Block"
    env.update(SEG=str(click), BLOCK=f"{f.__module__}:{f.__name__}")
    r = subprocess.run([str(MANIM), "render", str(file), name, "-r", SIZE[draft], "--fps", str(FPS), "--format",
                        "png-sequence", "--media_dir", str(work), "--disable_caching", "--progress_bar", "none", "-v",
                        "WARNING"], env=env, cwd=work, capture_output=True, text=True)
    frames = sorted((work / "images").rglob("*.png"), key=lambda p: int(p.stem))
    if r.returncode or not frames:
        raise SystemExit(f"{f.__name__}, click {click}:\n{r.stdout[-2500:]}\n{r.stderr[-1500:]}")
    return frames


def _join(f, a: Path, b: Path, k: int) -> None:
    A, B = (np.asarray(Image.open(p).convert("RGB"), dtype=int) for p in (a, b))
    if A.shape != B.shape:                  # one of them is a draft
        return
    if abs(A - B).max():
        say(f"  warning: {f.__name__} jumps between click {k} and {k + 1} (max difference {abs(A - B).max()})")


def videos(f, script, draft: bool) -> dict[int, Path]:
    """Clip of every click of a slide that has any animation; only new ones are drawn."""
    last = next((k for k, c in enumerate(script._clicks) if c.no_video or c.film), len(script._clicks))
    for c in script._clicks[last:]:
        if c.animated:
            raise SystemExit(f"{f.__name__}, click {c.name!r}: a click with self.play_movie or self.clear_video, and the clicks after it, "
                             "cannot have self.play (or self.show_now, self.pause...)")
    if not any(c.animated for c in script._clicks):
        return {}
    from deck.inputs import fingerprint
    store = STORE / ("draft" if draft else "full")
    store.mkdir(parents=True, exist_ok=True)
    memo, inputs = STORE / "contents" / f"{f.__module__}.{f.__name__}.json", fingerprint(f)
    try:
        known = json.loads(memo.read_text())
    except (OSError, ValueError):
        known = {}
    if known.get("inputs") != inputs:
        known = {"inputs": inputs, "clips": contents(f, script)}
        memo.parent.mkdir(parents=True, exist_ok=True)
        memo.write_text(json.dumps(known))
    hashes = known["clips"][:last]
    out = {k: store / f"{h}.mp4" for k, h in enumerate(hashes)}
    if draft:                               # a clip that already exists in full quality is never replaced
        out = {k: STORE / "full" / p.name if (STORE / "full" / p.name).exists() else p for k, p in out.items()}
    new = [k for k, p in out.items() if not p.exists() and hashes.index(hashes[k]) == k]     # equal clips are drawn once
    if not new:
        return out
    say(f"drawing {f.__name__}: {', '.join(script._clicks[k].name for k in new)} ({len(new)} of {len(out)} clips)")

    def job(k):
        work = store / f"work_{hashes[k]}"
        frames = _frames(f, k, draft, work)
        shutil.copy(frames[0], out[k].with_suffix(".first.png"))
        shutil.copy(frames[-1], out[k].with_suffix(".last.png"))
        tmp = work / "clip.mp4"
        encode(frames, tmp, work / "enc")
        tmp.rename(out[k])
        shutil.rmtree(work)

    with ThreadPoolExecutor(int(os.environ.get("RENDER_JOBS", "4"))) as ex:
        jobs = {ex.submit(job, k): k for k in new}
        for n, j in enumerate(as_completed(jobs), 1):
            j.result()
            say(f"  {n}/{len(new)} done: {script._clicks[jobs[j]].name}")
    for k in range(len(out) - 1):
        if k in new or k + 1 in new:
            _join(f, out[k].with_suffix(".last.png"), out[k + 1].with_suffix(".first.png"), k)
    return out
