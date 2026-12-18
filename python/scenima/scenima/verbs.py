"""Timed Manim animations for slide scripts."""
import os
import sys
import numpy as np
from manim import FadeIn, FadeOut, Group, LaggedStart, ReplacementTransform, Succession, Wait, linear, smooth


class Move:
    """anims(t, a, w) -> Manim animations: t seconds, a seconds of delay, w = seconds of `start`; before / after: what
    to do with the scene around them; pairs: shapes that turn into each other."""

    def __init__(self, verb, time, after, anims, before=None, done=None, pairs=(), start=0):
        for name, v, ok in (("time", time, "more than 0"), ("after", after, "0 or more"), ("start", start, "0 or more")):
            if name == "time" and v is None:
                continue
            if not _number(v) or v < 0 or (name == "time" and not v):
                raise ValueError(f"{verb}: {name}={v!r} must be a number, {ok}{_where()}")
        self.verb, self.time, self.delay, self.start = verb, time, after, start
        self.anims, self.before, self.after, self.pairs = anims, before, done, pairs

    def timed(self, total):
        """(t, a, w) in seconds."""
        if total is None:
            return (1 if self.time is None else self.time), self.delay, self.start
        t = 1 - self.delay - self.start if self.time is None else self.time
        end = t + self.delay + self.start
        if t <= 1e-9 or end > 1 + 1e-9:
            raise ValueError(f"{self.verb}: with a total duration, the times are fractions of it and cannot go past 1; "
                             f"this one ends at {max(end, self.delay + self.start):.4g}{_where()}")
        return t * total, self.delay * total, self.start * total


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and np.isfinite(v)


def _where():
    """File and line of the block being read."""
    f = sys._getframe(1)
    while f and f.f_code.co_filename == __file__:
        f = f.f_back
    return f" ({os.path.basename(f.f_code.co_filename)}, line {f.f_lineno})" if f else ""


def _late(after, total, rate=None):
    """Progress that starts `after` seconds into a move of `total` seconds."""
    f = rate or smooth
    return f if not after else lambda x: f(min(1.0, max(0.0, (x - after / total) / (1 - after / total))))


def _wait(after, anim):
    return Succession(Wait(after), anim) if after else anim


def _one(items):
    return items[0] if len(items) == 1 else Group(*items)


def show(*items, rise=0, shift=None, scale=1, time=None, after=0, rate=smooth):
    v = np.array([shift[0] / 100, -shift[1] / 100, 0]) if shift else np.array([0, rise / 100, 0])
    kw = dict(shift=v) if v.any() else {}
    if scale != 1:
        kw["scale"] = scale
    m = _one(items)
    return Move("show", time, after,
                lambda t, lag, w: [_wait(lag, FadeIn(m, run_time=t, rate_func=rate, **kw))])


def hide(*items, time=None, after=0, rate=smooth):
    m = _one(items)
    return Move("hide", time, after, lambda t, lag, w: [_wait(lag, FadeOut(m, run_time=t, rate_func=rate))])

def restyle(*items, color=None, scale=1, time=None, after=0, rate=None):
    """Change the colour or the scale of visible items."""
    def anims(t, lag, w):
        out, d = [], lag + t
        for m in items:
            x = m.animate(run_time=d, rate_func=_late(lag, d, rate))
            x = x.scale(scale) if scale != 1 else x
            out.append(x.set_fill(color) if color else x)
        return out
    return Move("restyle", time, after, anims)


def _glyphs(m):
    return m.submobjects if m.submobjects else [m]


def _detach(*items):
    """The items leave the groups they belong to (Manim would otherwise put the new shape inside the old group)."""
    def before(scene):
        for m in items:
            scene.remove(m)
            scene.add(m)
    return before


def reshape(a, b, arc=0, time=None, after=0, start=0, rate=None):
    """a becomes b, its shape deforming along the way; glyph by glyph when both have the same number of glyphs.
    after: stays still for a while; start: appears only then (for a copy that flies out of a visible item)."""
    ga, gb = _glyphs(a), _glyphs(b)
    pairs = list(zip(ga, gb)) if len(ga) == len(gb) else [(a, b)]

    def anims(t, lag, w):
        d = lag + t
        return [_wait(w, ReplacementTransform(x, y, path_arc=arc, run_time=d, rate_func=_late(lag, d, rate)))
                for x, y in pairs]
    before = None if start else _detach(*[x for x, _ in pairs])
    return Move("reshape", time, after, anims, before, pairs=pairs, start=start)


def custom(f, time=None, after=0, before=None, done=None):
    """Any Manim animation: f(t) returns a list of them, for a duration of t seconds. before / done: functions of the
    scene, called before and after."""
    return Move("custom", time, after, lambda t, lag, w: [_wait(lag, x) for x in f(t)], before, done)


def _in_turn(animations, lag, rate, when):
    return custom(lambda t: [LaggedStart(*animations(), lag_ratio=lag, run_time=t, rate_func=rate)], **when)


def show_one_by_one(items, lag, scale=1, rate=linear, **when):
    """scale: size the items fade in from."""
    return _in_turn(lambda: [FadeIn(m, scale=scale) for m in items], lag, rate, when)


def shrink_away(*items, scale, **when):
    """The items fade out while they shrink to `scale` of their size."""
    return custom(lambda t: [FadeOut(m, scale=scale, run_time=t) for m in items], **when)
