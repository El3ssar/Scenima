"""Slides as classes: the items that go on a slide, the verbs that animate them, and the slide itself.

    class MySlide(Slide):
        title = "Title"

        def objects(self):                      # what is on the slide
            self.a = formula(lhs="x", eq="=", rhs="1")

        def layout(self):                       # sizes, colours, places
            look(self.a, size=60, at=(120, 500))
            look(self.a.rhs, color=PLUM)

        def script(self):                       # what happens, in order
            self.start(seconds=1, autoplay=False)           # the video of the first page: its length, how it starts
            self.play(write(self.a, time=0.7))              # one line = one moment

            self.click("gone", seconds=1.2, autoplay=False) # the next press of the space bar
            self.play(hide(self.a))

        def speaker_notes(self):                # by click name
            self.notes(start="what I say first", gone="what I say next")

A slide is read completely (Slide) before anything is drawn (Stage).
Coordinates are slide px (x right, y down), sizes are px, times are seconds on screen.
"""
from __future__ import annotations

import os
import re
import sys
from types import SimpleNamespace

from deck.manim import base as B
from deck.manim.base import (Create, FadeIn, FadeOut, FadeTransform, Line, ManimColor, NORMAL, P, Rectangle,  # noqa: F401
                             ReplacementTransform, RoundedRectangle, Scene, Succession, Transform, U, VGroup, Wait,
                             Write, np, smooth)

SETTLE = 0.225          # still time at the end of every click


# ── objects ──────────────────────────────────────────────────────────────────
# Every animated object is a Manim object, so anything drawn elsewhere (drawings/) works with the same verbs.
FORMULAS: list = []         # formulas of the block being read
FRAMES: list = []           # highlights of the block being read


class parts:
    """A formula piece whose glyphs have names, in drawing order: parts(r"e_k", "e k") -> f.err.e, f.err.k"""

    def __init__(self, tex, glyphs):
        self.tex, self.glyphs = tex, glyphs.split()


def _name(owner, name, m):
    if hasattr(type(owner), name) or name in owner.__dict__:
        raise SystemExit(f"a piece cannot be called {name!r} (the name is taken): choose another one")
    object.__setattr__(owner, name, m)


def formula(*one, **pieces):
    """formula(lhs="x", eq="=", rhs="1"): math from named pieces, then f.lhs, f.eq, f.rhs. Pieces with the same name
    become each other in morph(). formula(r"x=1") when no piece is needed."""
    pieces = pieces or {"whole": one[0]}
    strings = [v.tex if isinstance(v, parts) else v for v in pieces.values()]
    make = lambda size: B.tex(*strings, em=size)
    m = make(33)
    m.names, m.make = list(pieces), lambda **k: make(k.get("size", 33))
    m.made = {}
    for (n, v), sub in zip(pieces.items(), m.submobjects, strict=True):
        _name(m, n, sub)
        if isinstance(v, parts):
            if len(v.glyphs) != len(sub.submobjects):
                raise SystemExit(f"{v.tex} has {len(sub.submobjects)} glyphs, but {len(v.glyphs)} names were given")
            for g, x in zip(v.glyphs, sub.submobjects):
                _name(sub, g, x)
    FORMULAS.append(m)
    return m


def text(s):
    """Text inside a video (for text that Keynote shows by itself: label)."""
    make = lambda size=26, weight=NORMAL: B.txt(s, size, B.TEXT, weight)
    m = make()
    m.make, m.made = make, {}
    return m


def glyphs(m):
    """Glyphs of a formula with one piece: first, *rest = glyphs(f)."""
    return list(m.submobjects[0].submobjects if hasattr(m, "names") else m.submobjects)


def line(a, b, color=B.MUTED, width=2.0):
    return Line(P(*a), P(*b), stroke_color=color, stroke_width=width)


def box(at, w, h, color, layer=0):
    """Filled rectangle; `at` is the middle of its left side."""
    return (Rectangle(width=U(w), height=U(h), stroke_width=0, fill_color=color, fill_opacity=1)
            .move_to(P(at[0] + w / 2, at[1])).set_z_index(layer))


def highlight(*items):
    """Rounded box around items; it takes their final position, wherever it is written."""
    r = RoundedRectangle().set_z_index(-1)
    r.around, r.colors = items, (B.INK, B.INK)
    FRAMES.append(r)
    return r


def _frame(r, left=12, pad=12):
    m = VGroup(*r.around) if len(r.around) > 1 else r.around[0]
    x0, x1 = m.get_left()[0] - U(left), m.get_right()[0] + U(pad)
    y0, y1 = m.get_bottom()[1] - U(pad), m.get_top()[1] + U(pad)
    r.become(RoundedRectangle(width=x1 - x0, height=y1 - y0, corner_radius=U(12), stroke_color=r.colors[0],
                              stroke_width=2.6, fill_color=r.colors[1], fill_opacity=0.55)
             .move_to(np.array([(x0 + x1) / 2, (y0 + y1) / 2, 0])))


group = VGroup


# ── look ─────────────────────────────────────────────────────────────────────
def look(*items, size=None, color=None, fill=None, weight=None, at=None, anchor=None, **native):
    """Appearance and position of one or several items. at=(x, y): left end of the item, with its piece `eq` (or its
    middle) at that height; anchor="center", "right", "top", "bottom", "tl", "tr", "bl", "br": that point there instead. Native Keynote items
    also take w= and font=."""
    for m in items:
        if hasattr(m, "props"):                                    # a native Keynote item (statics.py)
            m.set(size=size, color=color, at=at, **native)
            continue
        if native:
            raise SystemExit(f"look: {', '.join(native)} only works on Keynote items (image, label, card...)")
        if hasattr(m, "around"):
            m.colors = (color or m.colors[0], fill or m.colors[1])
            continue
        if size or weight:
            if not hasattr(m, "make"):
                raise SystemExit("look: size and weight are for a whole formula or text, not for a piece of it")
            m.made.update({k: v for k, v in (("size", size), ("weight", weight)) if v})
            for old, new in zip(m.get_family(), m.make(**m.made).get_family(), strict=True):
                old.points = new.points.copy()
        if color:
            m.set_color(color)
        if at is not None or anchor:
            if at is None and not hasattr(m, "place"):
                raise SystemExit(f"look: anchor needs at=(x, y){_where()}")
            m.place = (m.place[0] if at is None else at, anchor or (m.place[1] if hasattr(m, "place") else "left"))
        if hasattr(m, "place") and (at is not None or anchor or size or weight):
            at_, anchor_ = m.place
            if anchor_ == "left":
                ref = m.eq if "eq" in getattr(m, "names", ()) else m
                m.shift(P(*at_) - np.array([m.get_left()[0], ref.get_center()[1], 0]))
            else:
                B.place(m, *at_, anchor_)


# ── placing items relative to each other ─────────────────────────────────────
def left_of(m, ref, gap, y_of=None):
    """Right edge `gap` px left of ref, vertically centred on y_of (ref)."""
    c = (y_of or ref).get_center()[1]
    return m.shift(np.array([ref.get_left()[0] - U(gap) - m.get_right()[0], c - m.get_center()[1], 0]))


def right_of(m, ref, gap, y_of=None, on=None):
    """Left edge `gap` px right of ref; the part `on` of m (m itself) vertically centred on y_of (ref)."""
    c = (y_of or ref).get_center()[1]
    return m.shift(np.array([ref.get_right()[0] + U(gap) - m.get_left()[0], c - (on or m).get_center()[1], 0]))


def below(m, ref, gap):
    """Same left edge as ref, `gap` px under it."""
    return m.shift(np.array([ref.get_left()[0] - m.get_left()[0], ref.get_bottom()[1] - U(gap) - m.get_top()[1], 0]))


def stack(*items, gap=14):
    return VGroup(*items).arrange(B.DOWN, buff=U(gap), aligned_edge=B.LEFT)


def rows(*lines, gap=64, y=570, equals=None):
    """Lines under each other, centred on y, their `eq` aligned (under the one of the formula `equals`)."""
    x = (equals or lines[0]).eq.get_left()[0]
    top = y - (sum(m.height * 100 for m in lines) + (len(lines) - 1) * gap) / 2
    for m in lines:
        m.shift(np.array([x - m.eq.get_left()[0], P(0, top)[1] - m.get_top()[1], 0]))
        top += m.height * 100 + gap
    return lines


# ── verbs ────────────────────────────────────────────────────────────────────
# Every verb waits `after` and then lasts `time`.
#   self.play(show(a, time=0.5), ...)       seconds; a verb without time lasts 1 s; the line lasts until its last verb ends
#   self.play(2, show(a, time=0.5), ...)    the line lasts 2 s and the times inside are fractions of it (0.5 = half); a verb
#                                        without time lasts until the end; the last verb must end at exactly 1
class Move:
    """anims(t, a, w) -> Manim animations: t seconds, a seconds of delay, w = seconds of `start`; before / after: what
    to do with the scene around them; pairs: shapes that turn into each other."""

    def __init__(self, verb, time, after, anims, before=None, done=None, pairs=(), start=0):
        for name, v, ok in (("time", time, "more than 0"), ("after", after, "0 or more"), ("start", start, "0 or more")):
            if name == "time" and v is None:
                continue
            if not _number(v) or v < 0 or (name == "time" and not v):
                raise SystemExit(f"{verb}: {name}={v!r} must be a number, {ok}{_where()}")
        self.verb, self.time, self.delay, self.start = verb, time, after, start
        self.anims, self.before, self.after, self.pairs = anims, before, done, pairs

    def timed(self, total):
        """(t, a, w) in seconds."""
        if total is None:
            return (1 if self.time is None else self.time), self.delay, self.start
        t = 1 - self.delay - self.start if self.time is None else self.time
        end = t + self.delay + self.start
        if t <= 1e-9 or end > 1 + 1e-9:
            raise SystemExit(f"{self.verb}: with a total duration, the times are fractions of it and cannot go past 1; "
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
    return items[0] if len(items) == 1 else VGroup(*items)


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


def write(m, time=None, after=0):
    return Move("write", time, after, lambda t, lag, w: [_wait(lag, Write(m, run_time=t, rate_func=smooth))])


def draw(m, time=None, after=0, steady=False, rate=smooth):
    """Trace a curve; steady=True at constant speed."""
    f = (lambda a: a) if steady else rate
    return Move("draw", time, after, lambda t, lag, w: [_wait(lag, Create(m, run_time=t, rate_func=f))])


def grow(*items, time=None, after=0):
    """Bars grow from their left side."""
    def anims(t, lag, w):
        pairs = [ReplacementTransform(m.copy().stretch(1e-3, 0, about_edge=B.LEFT), m, rate_func=smooth) for m in items]
        return [_wait(lag, B.AnimationGroup(*pairs, run_time=t))]
    return Move("grow", time, after, anims)


def move(m, dx=0, dy=0, to=None, of=None, time=None, after=0, rate=None):
    """Shift by (dx, dy) px, or vertically so that its part `of` comes level with the item `to`."""
    def anims(t, lag, w):
        v = np.array([dx / 100, -dy / 100, 0])
        if to is not None:
            v = np.array([0, to.get_center()[1] - (of or m).get_center()[1], 0])
        d = lag + t
        return [m.animate(run_time=d, rate_func=_late(lag, d, rate)).shift(v)]
    return Move("move", time, after, anims)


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


def into(a, b, time=None, after=0, rate=None):
    """a keeps its identity and takes the shape of b (boxes)."""
    def anims(t, lag, w):
        d = lag + t
        return [Transform(a, b, run_time=d, rate_func=_late(lag, d, rate))]
    return Move("into", time, after, anims, pairs=[(a, b)])


def swap(a, b, time=None, after=0, rate=None):
    """Cross-fade while moving from a to b."""
    def anims(t, lag, w):
        d = lag + t
        return [FadeTransform(a, b, run_time=d, rate_func=_late(lag, d, rate))]
    return Move("swap", time, after, anims, before=_detach(a))


def morph(*items, pairs=None, new=(), keep=False, time=None, after=0):
    """morph(a, b) or morph(a1, a2, b): pieces of b with the same name in a source travel from there, the rest fade in.
    pairs={"old": "new"}: also these; new=("eq",): these fade in although the name matches; keep=True: sources stay."""
    *src, target = items
    back = {v: k for k, v in (pairs or {}).items()}
    origin = {}
    for f in src:
        for k, n in enumerate(f.names):
            origin.setdefault(n, (f, k))
    match = {n: back.get(n, n) for n in target.names if n not in new and back.get(n, n) in origin}
    subs = {}

    def before(scene):
        copies = {id(f): f.copy().set_opacity(0) if keep else f for f in src}
        subs.update({n: copies[id(f)].submobjects[k] for n, (f, k) in origin.items()})
        if not keep:
            for f in src:
                scene.remove(f)
                scene.add(*f.submobjects)

    def anims(t, lag, w):
        out, late = [], lag
        for n, m in zip(target.names, target.submobjects):
            if n in match:
                out.append(ReplacementTransform(subs[match[n]], m, run_time=late + t, rate_func=_late(late, late + t)))
            else:
                out.append(Succession(Wait(late + 0.35 * t),
                                      FadeIn(m, shift=B.UP * 0.06, run_time=0.65 * t, rate_func=smooth)))
        if not keep:
            out += [_wait(late, FadeOut(sub, run_time=0.55 * t, rate_func=smooth)) for n, sub in subs.items()
                    if n not in match.values()]
        return out

    def done(scene):
        scene.remove(*target.submobjects)
        if not keep:
            scene.remove(*[x for f in src for x in f.submobjects])
        scene.add(target)
    shapes = [] if keep else [(origin[k][0].submobjects[origin[k][1]], target.submobjects[target.names.index(n)])
                              for n, k in match.items()]
    return Move("morph", time, after, anims, before, done, shapes)


# Things that run: a value, and whatever is redrawn from it.
value = B.ValueTracker                  # x = value(0); x.get_value()


def redrawn(make):
    """Object drawn again every frame: redrawn(lambda: curve(x.get_value()))"""
    return B.always_redraw(make)


def run(x, to, time=None, after=0, rate=smooth):
    """The value x goes to `to`; everything redrawn from it follows. steady progress: rate=linear"""
    def anims(t, lag, w):
        d = lag + t
        return [x.animate(run_time=d, rate_func=_late(lag, d, rate)).set_value(to)]
    return Move("run", time, after, anims)


def each_frame(m, f, time=None, after=0, rate=smooth):
    """f(m, progress) is called at every frame, progress from 0 to 1."""
    return Move("each_frame", time, after,
                lambda t, lag, w: [_wait(lag, B.UpdateFromAlphaFunc(m, f, run_time=t, rate_func=rate))])


def custom(f, time=None, after=0, before=None, done=None):
    """Any Manim animation: f(t) returns a list of them, for a duration of t seconds. before / done: functions of the
    scene, called before and after."""
    return Move("custom", time, after, lambda t, lag, w: [_wait(lag, x) for x in f(t)], before, done)


linear = B.linear


# ── the slide ────────────────────────────────────────────────────────────────
SLIDES: list = []


def snake(name):
    """BoundToStep -> bound_to_step"""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


_section = {"id": None}


def section(id):
    """The slides below belong to this section (its colour, tag and footer)."""
    _section["id"] = id
    _section.setdefault("files", {})[sys._getframe(1).f_globals["__name__"]] = id


class Click:
    """What happens between two presses of the space bar."""

    def __init__(self, name, transition=None, duration=0.6):
        self.name, self.transition, self.duration = name, transition, duration
        self.moments, self.added, self.removed = [], [], []
        self.text, self.bridge, self.extra = None, None, None
        self.film, self.loop, self.no_video, self.settle, self.next = None, False, False, SETTLE, None
        self.autoplay, self.lasts, self.natural = False, None, None

    @property
    def animated(self):
        return bool(self.moments)

    def length(self):
        """Seconds that the animation lasts, without the still time at its end."""
        return sum(max(t + a + w for _, t, a, w in x) if isinstance(x, list) else 0 if callable(x) else x
                   for x in self.moments)

    def stretch(self):
        """Every time of the animation by the same factor, so that the whole video lasts `lasts` seconds."""
        if not self.lasts or not self.animated:
            return
        free, now = self.lasts - self.settle, self.length()
        self.natural = now + self.settle
        if abs(free - now) < 0.006:                 # (seconds is written with two decimals)
            return
        if free <= 0 or not now:
            raise SystemExit(f"click {self.name!r}: seconds={self.lasts} must be longer than its still end "
                             f"({self.settle:.3g} s), and the click must have something to play")
        k = free / now
        self.moments = [[(m, t * k, a * k, w * k) for m, t, a, w in x] if isinstance(x, list) else
                        x if callable(x) else x * k for x in self.moments]


def _prose(s):
    """Notes are written over several lines: these are one paragraph. A blank line starts another, and so does a line
    that starts with "[c1]", or with "- " after the end of a sentence."""
    out = ""
    for x in (x.strip(" \t") for x in s.strip().split("\n")):
        new = (not x or not out or out.endswith("\n") or x.startswith("[c")
               or x.startswith("- ") and out.endswith((".", ":", ";")))
        out += ("\n" if new else " ") * bool(out) + x
    return out


class Slide:
    """A slide of the deck: a class under this one, in file order. Its name is the name of the slide: BoundToStep is
    bound_to_step for talk.py.

    Class attributes: title; settings: small grey line under it; skip: hidden in the show; transition and
    transition_seconds: how the next slide comes in; bare: no title, tag, footer or ring.
    objects(): what is on it, as attributes (self.x = ...). layout(): sizes, colours, places.
    script(): what happens, in order: self.start(...) is the first page, every self.click("name", ...) the next press of
    the space bar, both with the length of their video and how it starts. speaker_notes(): what is said.

    Nothing is drawn while a slide is read."""

    title, settings, skip, bare, divider = "", None, False, False, None
    transition, transition_seconds = "dissolve", 0.6

    def __init_subclass__(cls):
        if cls.__module__ == __name__:
            return
        cls.__name__ = snake(cls.__name__)
        if any(g.__name__ == cls.__name__ for g in SLIDES):
            raise SystemExit(f"two slides are called {cls.__name__}: rename one")
        if cls.__module__ not in _section.setdefault("files", {}):
            raise SystemExit(f"{cls.__module__}: write section(...) at the top of the file")
        cls.slide = SimpleNamespace(title=cls.title, skip=cls.skip, section=_section["files"][cls.__module__],
                                    settings=cls.settings, transition=cls.transition, duration=cls.transition_seconds,
                                    bare=cls.bare, divider=cls.divider)
        SLIDES.append(cls)

    def objects(self):
        pass

    def layout(self):
        pass

    def script(self):
        pass

    def speaker_notes(self):
        pass

    def __setattr__(self, name, x):
        if callable(getattr(Slide, name, None)):
            raise SystemExit(f"{type(self).__name__}: self.{name} is a command of the slides; give that object another name")
        object.__setattr__(self, name, x)

    def __init__(self):
        f = type(self)
        FORMULAS.clear()
        FRAMES.clear()
        _section["id"] = f.slide.section
        self._clicks, self._placed, self._said, self._repeat = [Click("start")], False, [], False
        self.objects()
        self.layout()
        self.script()
        self.speaker_notes()
        for c in self._clicks:
            c.stretch()
        for on, kind, words in self._said:
            hit = [c for c in self._clicks if c.name == on] or (self._clicks[-1:] if on is None else [])
            if not hit:
                raise SystemExit(f"{f.__name__}: no click called {on!r}; clicks: {', '.join(c.name for c in self._clicks)}")
            setattr(hit[0], kind, words)

    @property
    def _now(self):
        return self._clicks[-1]

    def play(self, *moves):
        """One moment of the video: everything on the line starts together. self.play(show(a, time=0.5), ...): times in
        seconds, the line lasts until its last verb ends. self.play(2, show(a, time=0.5), ...): the line lasts 2 s and the
        times are fractions of it."""
        total = None
        if moves and not isinstance(moves[0], Move):
            total, *moves = moves
            if not _number(total) or total <= 0:
                raise SystemExit(f"self.play: the duration must be a number of seconds, more than 0, not {total!r}{_where()}")
        if not moves or not all(isinstance(m, Move) for m in moves):
            raise SystemExit(f"self.play: nothing to play, or something that is not a verb{_where()}"
                             " (to stay still: self.pause)")
        self._place()
        timed = [(m, *m.timed(total)) for m in moves]
        if total is not None and abs(max(sum(x[1:]) for x in timed) / total - 1) > 1e-6:
            end = max(sum(x[1:]) for x in timed) / total
            raise SystemExit(f"self.play: with a total duration, the times are fractions of it and the last one must end "
                             f"at 1; here it ends at {end:.4g}{_where()}")
        self._now.moments.append(timed)

    def pause(self, t):
        if not _number(t) or t <= 0:
            raise SystemExit(f"self.pause: {t!r} must be a number of seconds, more than 0{_where()}")
        self._now.moments.append(t)

    def show_now(self, *items):
        """Show at once, without animation."""
        self.run_code(lambda scene: scene.add(*items))

    def hide_now(self, *items):
        """Remove at once, without animation."""
        self.run_code(lambda scene: scene.remove(*items))

    def run_code(self, f):
        """Call f(scene) at this point of the video (anything without duration)."""
        self._place()
        self._now.moments.append(f)

    def hold_end(self, t):
        """The last frame of this click stays still for t seconds (0.225 s unless said)."""
        self._now.settle = t

    def start(self, seconds=None, autoplay=False, loop=False):
        """The rules of the first page.

        seconds: how long its video lasts in total; all its times are scaled to it (None: what its times add up to).
        autoplay: the video starts by itself when its page appears; otherwise it waits for a press.
        loop: the video repeats until the next press."""
        self._now.lasts, self._now.autoplay, self._now.loop = seconds, autoplay, loop

    def click(self, name, seconds=None, autoplay=False, loop=False, transition=None, transition_seconds=0.6):
        """Wait for a press of the space bar; the rules of the page that comes then (as in start).

        transition: "dissolve", or None (videos join without a cut; native items fade in); transition_seconds: how long."""
        if any(c.name == name for c in self._clicks):
            raise SystemExit(f"two clicks of the slide are called {name!r}")
        self._clicks.append(Click(name, transition, transition_seconds))
        self._now.lasts, self._now.autoplay, self._now.loop = seconds, autoplay, loop

    def play_movie(self, script, at=(100, 175), w=1720):
        """The video of this click is drawn by a script of its own, "figures/butterfly.py" (of the section, or
        "sections/..."), again whenever the script or the seconds change (deck/movies.py). at: its top left corner, w: width."""
        self._now.film = (script, at, w)

    def clear_video(self):
        """The video leaves the slide at this click, and there is none from here on."""
        self._now.no_video = True

    def advance_after(self, seconds):
        """Go to the next click without a press, after these seconds."""
        self._now.next = seconds

    def add(self, *items):
        """Show native Keynote items (image, label, bullets, card, video): they stay editable in Keynote."""
        for x in items:
            self._now.added += x.elements

    def remove(self, *items):
        for x in items:
            self._now.removed += x.elements

    def notes(self, start=None, /, repeat=False, **clicks):
        """self.notes("...") or self.notes(start="...", indicator="..."): what is said at each click, by click name.
        repeat=True: clicks without a note show the first one again (otherwise nothing)."""
        self._repeat = repeat
        for n, words in ({"start": start} if start else clicks).items():
            self._said.append((n, "text", _prose(words)))

    def bridge(self, words, on=None):
        """Sentence that leads to the next slide (on: click name; the last one by default)."""
        self._said.append((on, "bridge", _prose(words)))

    def not_spoken(self, words, on=None):
        self._said.append((on, "extra", _prose(words)))

    def _place(self):
        if not self._placed:
            self._placed = True
            for r in FRAMES:
                _frame(r)


class Divider(Slide):
    """The opening slide of a part: number, title, question."""
    number, question, transition_seconds = "", "", 0.8

    def __init_subclass__(cls):
        cls.divider = (cls.number, cls.question)
        super().__init_subclass__()


class Stage(Scene):
    """Manim scene of a block. Env SEG = the clip to draw; the clicks before it are fast-forwarded."""
    block = None

    def setup(self):
        ticker = B.Mobject()
        ticker.add_updater(lambda m, dt: None)      # full redraw every frame: exact joins
        self.add(ticker)

    def regroup(self):
        """A formula whose pieces are all on stage becomes one item again."""
        there = {id(x) for m in self.mobjects for x in m.get_family()}
        for f in self.formulas:
            glyphs = f.family_members_with_points()
            if all(id(x) in there for x in glyphs) and id(f) not in there:
                self.remove(*glyphs)
                self.add(f)

    def construct(self):
        script = type(self).block()
        clicks = [c.moments for c in script._clicks]
        for steps in clicks:                 # shapes that turn into each other get the same points up front
            for moves in steps:
                for m, *_ in moves if isinstance(moves, list) else ():
                    for a, b in m.pairs:
                        a.align_data(b.copy())
        self.formulas = list(FORMULAS)
        want = os.environ.get("SEG", "all")
        for k, steps in enumerate(clicks):
            if script._clicks[k].no_video:
                break
            skip = want not in ("all", str(k))
            self.renderer._original_skipping_status = self.renderer.skip_animations = skip
            if hasattr(self.renderer, "clip"):           # only computing what the frames will be
                self.renderer.clip(k)
            for x in steps:
                self.step(x)
            self.wait(script._clicks[k].settle)

    def get_moving_and_static_mobjects(self, animations):
        # everything is drawn at every frame, with the families as they are then (an object may change its children)
        return B.list_update(self.mobjects, self.foreground_mobjects), []

    def step(self, x):
        """A line of self.play (list of verbs), self.pause (seconds) or run_code (function)."""
        if callable(x):
            return x(self)
        if not isinstance(x, list):
            return self.wait(x)
        for m, *_ in x:
            if m.before:
                m.before(self)
        self.play(*[anim for m, t, a, w in x for anim in m.anims(t, a, w)])
        for m, *_ in x:
            if m.after:
                m.after(self)
        self.regroup()
