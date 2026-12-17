from runpy import run_path
from time import perf_counter

from manim import UL, Camera

from .language import HEIGHT, PPU, WIDTH, Slide


def bounds(name, item, visible):
    x, y, _ = item.get_corner(UL)
    return {
        "name": name,
        "visible": visible,
        "x": WIDTH / 2 + x * PPU,
        "y": HEIGHT / 2 - y * PPU,
        "w": item.width * PPU,
        "h": item.height * PPU,
    }


def render_frame(file, slide, step, out):
    started = perf_counter()
    # Read the source afresh so edits are visible even within one timestamp tick.
    cls = run_path(file).get(slide)
    if not isinstance(cls, type) or not issubclass(cls, Slide):
        raise ValueError(f"No slide {slide!r} in {file}")
    objects, visible = cls().state_at(step)
    camera = Camera(
        pixel_width=WIDTH, pixel_height=HEIGHT,
        frame_width=WIDTH / PPU, frame_height=HEIGHT / PPU,
    )
    camera.capture_mobjects(list(visible))
    camera.get_image().save(out, format="PNG")
    return {
        "png": out,
        "width": WIDTH,
        "height": HEIGHT,
        "objects": [bounds(k, v, v in visible) for k, v in objects.items()],
        "ms": (perf_counter() - started) * 1000,
    }
