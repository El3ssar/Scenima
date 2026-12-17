"""Pictures drawn by a script of their own (matplotlib), made again whenever the script changes.

    plot("figures/dt_regimes.py", panels=("too fine", "too coarse"))      calls draw(panels=...) of that script
    plot("figures/gaps.py", "vpt")                                        calls vpt()

The function gives a matplotlib figure, saved at twice its size with a transparent background (or a PIL image, kept as it is).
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

STORE = BUILD / "plots"


def make(file: Path, name: str = "draw", options: dict | None = None) -> Path:
    """The picture; named after what it looks like, so that a change of the code that changes nothing in it is not a new one."""
    options = options or {}
    key = hashlib.sha1(f"{code_and_data(file)}|{name}|{sorted(options.items())!r}".encode()).hexdigest()[:16]
    known = STORE / "known" / f"{file.stem}_{name}_{key}.txt"
    if known.exists() and (out := STORE / known.read_text()).exists():
        return out
    known.parent.mkdir(parents=True, exist_ok=True)
    say(f"drawing {file.name}{'' if name == 'draw' else ': ' + name}")
    tmp = STORE / f"tmp_{key}_{os.getpid()}.png"
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONWARNINGS="ignore")
    p = subprocess.run([sys.executable, "-m", "deck.plots", str(file), name, repr(options), str(tmp)],
                       env=env, cwd=ROOT, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(f"{file.name}:\n{(p.stdout + p.stderr)[-2500:]}")
    from PIL import Image
    with Image.open(tmp) as im:
        pixels = hashlib.sha1(im.convert("RGBA").tobytes() + repr(im.size).encode()).hexdigest()[:10]
    out = STORE / f"{file.stem}_{'' if name == 'draw' else name + '_'}{pixels}.png"
    if out.exists():
        tmp.unlink()
    else:
        tmp.rename(out)
    known.write_text(out.name)
    return out


def _draw(file: Path, name: str, options: dict, out: Path) -> None:
    sys.path.insert(0, str(ROOT))
    m = importlib.import_module(".".join(file.relative_to(ROOT).with_suffix("").parts))
    fig = getattr(m, name)(**options)
    if hasattr(fig, "savefig"):
        fig.savefig(out, dpi=200, transparent=getattr(fig, "see_through", True))
    else:
        fig.save(out)


if __name__ == "__main__":
    import ast
    f, n, o, out_ = sys.argv[1:]
    _draw(Path(f), n, ast.literal_eval(o), Path(out_))
