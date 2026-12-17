"""Videos drawn by a script of their own (matplotlib), of any length: every frame is drawn for the length asked for.

Such a script (sections/<section>/figures/<name>.py) has
    SECONDS     the length its own times are written for
    LOOP        True if the last frame is followed by the first one (default False)
    FFMPEG      options of ffmpeg for the colours
    frames(draft)  -> a function of the time t (0 .. SECONDS) that gives the frame, a (height, width, 3) array of bytes
A video is made once for every version of the script (with the code and data it uses) and length, and kept.
"""
from __future__ import annotations

import hashlib
import importlib
import os
import subprocess
import sys
from pathlib import Path

from deck.inputs import code_and_data
from deck.paths import BUILD, ROOT
from deck.say import say

FPS, JOBS = 30, 8
STORE = BUILD / "movies"


def script(name: str, section) -> Path:
    """"figures/x.py": of this section; "sections/...": from the root of the project."""
    p = ROOT / name if name.startswith("sections/") else section.dir / name
    if not p.exists():
        raise SystemExit(f"no such script: {p}")
    return p


def path_of(file: Path, seconds: float, draft: bool) -> Path:
    if not seconds:
        raise SystemExit(f"{file.name}: write seconds= in the start or click where it is played")
    full = STORE / f"{file.stem}_{seconds:g}s_{code_and_data(file)}.mp4"
    return full.with_name(full.stem + "_draft.mp4") if draft and not full.exists() else full


def make(file: Path, seconds: float, draft: bool = False) -> Path:
    out = path_of(file, seconds, draft)
    if out.exists():
        return out
    STORE.mkdir(parents=True, exist_ok=True)
    n = max(2, round(seconds * FPS))
    jobs = min(JOBS, max(1, n // 15))
    say(f"drawing {file.name}: {n} frames")
    work = out.with_suffix("")
    work.mkdir(exist_ok=True)
    cuts = [n * k // jobs for k in range(jobs + 1)]
    parts = [work / f"part{k}.mp4" for k in range(jobs)]
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONWARNINGS="ignore", OMP_NUM_THREADS="1")
    running = [subprocess.Popen([sys.executable, "-m", "deck.movies", str(file), str(a), str(b), str(n), str(int(draft)), str(p)],
                                env=env, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
               for a, b, p in zip(cuts, cuts[1:], parts)]
    said = [p.communicate()[0] for p in running]
    for p, words in zip(running, said):
        if p.returncode:
            raise SystemExit(f"{file.name}:\n{words[-2500:]}")
    (work / "list.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    tmp = work / "all.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(work / "list.txt"), "-c", "copy",
                    "-movflags", "+faststart", str(tmp)], check=True)
    tmp.rename(out)
    for p in [*parts, work / "list.txt"]:
        p.unlink()
    work.rmdir()
    return out


def _part(file: Path, a: int, b: int, n: int, draft: bool, out: Path) -> None:
    """Frames a .. b - 1 of n."""
    sys.path.insert(0, str(ROOT))
    m = importlib.import_module(".".join(file.relative_to(ROOT).with_suffix("").parts))
    natural = round(m.SECONDS * FPS)
    loop = getattr(m, "LOOP", False)
    frame = m.frames(draft)
    pipe = None
    for i in range(a, b):
        t = i * (natural / n if loop else (natural - 1) / (n - 1)) / FPS
        im = frame(t)
        if pipe is None:
            h, w = im.shape[:2]
            pipe = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                                     "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-pix_fmt", "yuv420p",
                                     *m.FFMPEG, "-threads", "2", "-an", str(out)], stdin=subprocess.PIPE)
        pipe.stdin.write(im.tobytes())
    pipe.stdin.close()
    if pipe.wait():
        raise SystemExit("ffmpeg failed")


if __name__ == "__main__":
    f, *numbers, out_ = sys.argv[1:]
    a_, b_, n_, d_ = map(int, numbers)
    _part(Path(f), a_, b_, n_, bool(d_), Path(out_))
