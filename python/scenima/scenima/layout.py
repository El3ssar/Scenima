"""Placement in slide pixels."""
from . import manim_base as B
from .manim_base import P, U, np
from manim import ImageMobject


def look(*items, size=None, color=None, weight=None, at=None, anchor=None, w=None):
    """Align the left edge and equals sign by default, or the top left for plots."""
    for m in items:
        if w is not None:
            m.width = U(w)
        if isinstance(m, ImageMobject) and at is not None and anchor is None:
            m.place = (at, "tl")
        if size or weight:
            if not hasattr(m, "make"):
                raise ValueError("look: size and weight are for a whole formula or text, not for a piece of it")
            m.made.update({k: v for k, v in (("size", size), ("weight", weight)) if v})
            for old, new in zip(m.get_family(), m.make(**m.made).get_family(), strict=True):
                old.points = new.points.copy()
        if color:
            m.set_color(color)
        if at is not None or anchor:
            if at is None and not hasattr(m, "place"):
                raise ValueError(f"look: anchor needs at=(x, y)")
            m.place = (m.place[0] if at is None else at, anchor or (m.place[1] if hasattr(m, "place") else "left"))
        if hasattr(m, "place") and (at is not None or anchor or size or weight):
            at_, anchor_ = m.place
            if anchor_ == "left":
                ref = m.eq if "eq" in getattr(m, "names", ()) else m
                m.shift(P(*at_) - np.array([m.get_left()[0], ref.get_center()[1], 0]))
            else:
                B.place(m, *at_, anchor_)


def right_of(m, ref, gap, y_of=None, on=None):
    """Left edge `gap` px right of ref; the part `on` of m (m itself) vertically centred on y_of (ref)."""
    c = (y_of or ref).get_center()[1]
    return m.shift(np.array([ref.get_right()[0] + U(gap) - m.get_left()[0], c - (on or m).get_center()[1], 0]))


def tail(text: str, bridge: str | None = None, not_spoken: str | None = None) -> str:
    """Note text with the bridge to the next slide and the NOT SPOKEN material (numbers, prepared answers)."""
    parts = [text.strip()]
    if bridge:
        parts.append("→ BRIDGE: " + bridge)
    if not_spoken:
        parts.append("▸ NOT SPOKEN — " + not_spoken)
    return "\n\n".join(parts)
