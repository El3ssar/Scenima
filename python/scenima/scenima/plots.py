"""Render deck figures once per set of inputs, including imported helpers and data."""
import hashlib
import importlib
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from manim import ImageMobject
from . import assets


def plot(script, name="draw", **options):
    module = ".".join(("lib", *Path(script).with_suffix("").parts))
    key = hashlib.sha256(repr((module, name, sorted(options.items()))).encode())
    for directory in ("lib", "assets", "theme.toml"):
        root = assets.root / directory
        for path in sorted(root.rglob("*")) if root.is_dir() else [root]:
            if path.is_file() and "__pycache__" not in path.parts:
                data = path.read_bytes()
                key.update(str(path.relative_to(assets.root)).encode() + b"\0")
                key.update(hashlib.sha256(data).digest())

    # The managed venv is shared across workers and scoped to the runtime version.
    cache = Path(sys.prefix) / "scenima-cache" / "plots"
    cache.mkdir(parents=True, exist_ok=True)
    png = cache / f"{key.hexdigest()}.png"
    if not png.exists():
        from matplotlib import pyplot as plt
        fig = getattr(importlib.import_module(module), name)(**options)
        try:
            with TemporaryDirectory(dir=cache) as directory:
                tmp = Path(directory) / "figure.png"
                fig.savefig(tmp, format="png", dpi=200, transparent=True, facecolor="none")
                tmp.replace(png)
        finally:
            plt.close(fig)
    image = ImageMobject(str(png))
    image.width = image.pixel_array.shape[1] / 200
    return image
