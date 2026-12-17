"""Ripple tank (liquid state machine): the frames of sections/motivation/data/ripple.mp4, an 8 s loop."""

import os
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image

from deck.manim.base import *
from deck.paths import BUILD

FRAMES, N_FRAMES, FPS = BUILD / "ripple", 240, 30
VIDEO = section("motivation").data / "ripple.mp4"


def _extract():
    """Decode the video into FRAMES, unless they are there and newer than it."""
    last = FRAMES / f"r{N_FRAMES - 1:04d}.png"
    if last.exists() and VIDEO.exists() and last.stat().st_mtime >= VIDEO.stat().st_mtime:
        return
    if not VIDEO.exists():
        from sections.motivation.figures import ripple

        ripple.draw(VIDEO)
    FRAMES.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=BUILD) as tmp:
        frames = os.path.join(tmp, "r%04d.png")
        command = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(VIDEO), "-start_number", "0", frames]
        subprocess.run(command, check=True)
        for name in sorted(os.listdir(tmp)):
            os.replace(os.path.join(tmp, name), FRAMES / name)


def _frame(k):
    # the decoded white background is 253: rescaled so that it is exactly 255
    a = np.asarray(Image.open(FRAMES / f"r{k % N_FRAMES:04d}.png").convert("RGB")).astype(float)
    a = np.clip(np.round(a * 255.0 / 253.0), 0, 255).astype(np.uint8)
    return np.dstack([a, np.full(a.shape[:2], 255, np.uint8)])


def ripple_tank(clock, at, height=400):
    """clock: the running time (s); at: centre of the panel, height: of the picture (slide px)."""
    _extract()
    m = ImageMobject(_frame(0)).set_z_index(9)
    m.set_height(U(height)).move_to(P(*at))
    m.add_updater(lambda m: setattr(m, "pixel_array", _frame(int(round(clock.get_value() * FPS)))))
    return m
