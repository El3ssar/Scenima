"""Native Keynote objects of a block. They are defined like the others, styled with look() and shown with s.add()."""
from __future__ import annotations

from functools import cached_property
from pathlib import Path

from deck import movies, plots, stage
from deck.equations import Equations
from deck.keynote import Image, Movie, Text
from deck.layout import bar, bullets as _bullets, card as _card, footer as _footer
from deck.paths import SHARED, section
from deck.theme import INK, SEC, TEXT

__all__ = ["image", "video", "plot", "label", "accent", "bullets", "card", "equation", "footer"]


class Static:
    def __init__(self, make, **props):
        self.make, self.props = make, props

    def set(self, **props):
        for k, v in props.items():
            if v is None:
                continue
            if k not in self.props:
                raise SystemExit(f"look: {k} does not apply here; possible: {', '.join(self.props)}")
            self.props[k] = v

    @cached_property
    def elements(self) -> list:
        out = self.make(**self.props)
        return list(out) if isinstance(out, (list, tuple)) else [out]


def _here():
    return section(stage._section["id"])


def _file(path, folder: str) -> Path:
    """A file name alone is looked up in the section ("shared/name": in the shared assets)."""
    path = str(path)
    p = (Path(path) if Path(path).is_absolute() else SHARED / path.removeprefix("shared/") if path.startswith("shared/")
         else getattr(_here(), folder) / path)
    if not p.exists():
        raise SystemExit(f"no such file: {p}")
    return p


def image(path):
    p = _file(path, "figs")
    return Static(lambda at, w: Image(p, *at, w=w), at=(100, 190), w=800)


def video(path):
    """A premade video that waits for a press, on the same page as the others (the one already playing goes on)."""
    p = _file(path, "figs")
    return Static(lambda at, w: Movie(p, *at, w=w), at=(100, 190), w=800)


def plot(script, name="draw", **options):
    """A plot drawn by a script (matplotlib), "figures/x.py" of the section (or "sections/..."): its function draw(**options),
    or the one called `name`. Drawn again whenever the script changes (deck/plots.py)."""
    p = plots.make(movies.script(script, _here()), name, options)
    return Static(lambda at, w: Image(p, *at, w=w), at=(100, 190), w=800)


def label(words):
    """Text box; **bold** works, in the colour `em`."""
    return Static(lambda at, w, size, color, font, em: Text(words, *at, w, size=size, color=color, font=font, em_color=em),
                  at=(100, 190), w=1000, size=26, color=TEXT, font="regular", em=None)


def accent(topic=None):
    """Short bar in the colour of the section (or of another one)."""
    b = bar(topic or _here().topic)
    return Static(lambda at, w: Image(b, *at, w=w), at=(100, 190), w=56)


def bullets(*items, topic=None, dot=None):
    dot = dot or SEC[topic or _here().topic]
    return Static(lambda at, w, size, gap: _bullets(items, *at, w, size=size, dot=dot, em=INK, gap=gap),
                  at=(100, 190), w=1000, size=26, gap=0.45)


def card(head, body, topic=None):
    topic = topic or _here().topic
    return Static(lambda at, w, head_size, size: _card(*at, w, head, body, topic, head_size=head_size, body_size=size),
                  at=(100, 190), w=540, head_size=30, size=26)


def equation(name, latex):
    """A formula as a Keynote picture. at: its top left corner; y_mid=: left end at at[0] and middle at that height;
    center=True: centred on the slide, top at at[1]. 1 LaTeX point is `scale` px."""
    eqs = Equations(_here(), {name: latex})
    eqs.render()

    def make(at, scale, y_mid, center):
        if center:
            return eqs.centred(name, at[1], scale)
        return eqs.left(name, at[0], y_mid, scale) if y_mid is not None else eqs.eq(name, *at, scale)
    out = Static(make, at=(100, 190), scale=3.4, y_mid=None, center=False)
    out.width = lambda scale: eqs.size(name, scale)[0]
    return out


def footer():
    f = _footer(_here().topic)
    return Static(lambda: Image(f, 0, 1016, w=1920))
