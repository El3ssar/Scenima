"""From the bound on the sagitta to the step, on the arc of sagitta_arc.py (illustrative, no data): the triplet that
opens and moves with a bound ε, and the same on fine samples with the sagitta against the span m."""

from types import SimpleNamespace

from scipy.optimize import brentq

from deck.manim.base import INK, LIGHT, MUTED, PI, WHITE, Arrow, Circle, DashedLine, P, U, VGroup, ManimColor, interpolate_color, np, place, smooth
from deck.sagitta import ACC_FILL, COARSE_FILL
from deck.stage import formula, look
from slides.drawings.sagitta_arc import H, ORANGE, T0, _area, _line, _point, construction, curve
from slides.style import BLUE, GREEN, RED

BOUND = 89.0  # ε on the samples, px
FINE = 0.06  # step between samples
SAMPLES = range(-24, 25)
OK_FILL = "#E2F1E7"
OVER_FILL = "#F4C3CB"


def sagitta(t, h):
    """Outer samples, middle one, foot of the sagitta, its length (px)."""
    a, b, c = (curve(t + k * h) for k in (-1, 0, 1))
    u = (c - a) / np.linalg.norm(c - a)
    foot = a + u * ((b - a) @ u)
    return a, b, c, foot, float(np.linalg.norm(b - foot))


def whole_arc():
    return _line(curve(np.linspace(0.02, PI - 0.02, 300)), LIGHT, 4.5)


def _dashes(a, c, color=MUTED, n=25, share=0.56):
    gap = 1 / (n - 1 + share)
    return VGroup(*[_line([a + (c - a) * k * gap, a + (c - a) * (k + share) * gap], color, 3.6) for k in range(n)])


# ── the bound ────────────────────────────────────────────────────────────────
# Here places on the arc, and h, are lengths along it (px): the trajectory is traced at constant speed.
EPSILON = 55.0  # ε, px
_t = np.linspace(0.02, PI - 0.02, 20000)
_lengths = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(curve(_t), axis=0), axis=1))])


def along(t):
    return float(np.interp(t, _t, _lengths))


def _at(x):
    return curve(np.interp(x, _lengths, _t))


MIDDLE, BENT, FLAT = along(T0), along(1.05), along(2.15)  # where the triplet goes
_LEFT, _RIGHT = MIDDLE - along(T0 - H), along(T0 + H) - MIDDLE  # the triplet of the previous slide
OPEN = (_LEFT + _RIGHT) / 2  # its h


def _ends(x, h):
    """The outer points; only near OPEN the two sides differ, as on the previous slide."""
    w = float(np.clip((h - 300) / (OPEN - 300), 0, 1))
    return x - h + w * (OPEN - _LEFT), x + h + w * (_RIGHT - OPEN)


def _triplet(x, h):
    p, q = _ends(x, h)
    a, b, c = _at(p), _at(x), _at(q)
    u = (c - a) / np.linalg.norm(c - a)
    foot = a + u * ((b - a) @ u)
    return a, b, c, foot, float(np.linalg.norm(b - foot))


def largest(x, epsilon=EPSILON):
    """The h whose sagitta is ε."""
    return brentq(lambda h: _triplet(x, h)[-1] - epsilon, 20, min(290, x, _lengths[-1] - x) if x != FLAT else 320)


def _mix(a, b, f):
    return interpolate_color(ManimColor(a), ManimColor(b), f)


def triplet_drawing(epsilon=EPSILON, font_size=34):
    """Function of place, h, marked (0: dashed chord; 1: h marked on the arc, and orange that turns red as the sagitta
    passes ε) and the opacity of the marks h."""
    name = formula("h")
    look(name, size=font_size, color=BLUE)

    def at(x, h, marked, marks=1.0):
        a, b, c, foot, length = _triplet(x, h)
        arc = _at(np.linspace(*_ends(x, h), 200))
        over = marked * float(np.clip((length / epsilon - 1) / 0.65, 0, 1))
        out = VGroup(
            _area(arc).set_fill(_mix(ACC_FILL, OVER_FILL, over)).set_z_index(-1),
            _line(arc, _mix(INK, BLUE, marked), 5.4 + 0.6 * marked).set_z_index(1),
            _dashes(a, c, _mix(_mix(MUTED, ORANGE, marked), RED, over), share=0.56 + 0.44 * marked).set_z_index(2),
            _line([foot, b], ORANGE, 8.2).set_z_index(3),
            *[_point(q).set_z_index(5) for q in (a, b, c)],
        )
        for side in (-1, 1):  # always there, so that the pieces stay the same ones
            m = x + side * h / 2
            d = _at(m + 1) - _at(m - 1)
            up = np.array([d[1], -d[0]]) / np.linalg.norm(d)
            out.add(name.copy().move_to(P(*(_at(m) + 32 * up))).set_opacity(marked * marks).set_z_index(6))
        return out

    return at


def away(x, start, h):
    """Opacity of the marks h of a triplet that stays at `start` while another one leaves it and is at x."""
    return float(1 - np.clip((x - start) / 40, 0, 1) + np.clip((x - start - 2 * h + 10) / 70, 0, 1))


def triplet_labels(font_size=30.5):
    """Function of h: y(t-h), y(t), y(t+h), from their places on the previous slide to outside the arc."""
    first = construction(font_size).labels
    marks = [formula(point=n, eq="=", y=y) for n, y in zip("ABC", ("y(t-h)", "y(t)", "y(t+h)"))]
    look(*marks, size=font_size)
    far = [m.copy().move_to(x) for m, x in zip(marks, first)]
    offsets = [(m.get_center()[:2] * 100) * [1, -1] for m in far]
    offsets = [o + [960, 585] - q for o, q in zip(offsets, _triplet(MIDDLE, OPEN)[:3])]
    near = [(-76, -34), (34, -44), (70, -34)]

    def at(h):
        x = float(np.clip((h - 300) / (OPEN - 300), 0, 1))
        out = VGroup()
        for mark, q, o, n in zip(marks, _triplet(MIDDLE, h)[:3], offsets, near):
            m = mark.copy().move_to(P(*(q + x * o + (1 - x) * np.array(n))))
            m.set_opacity(min(1, abs(2 * x - 1) ** 2 * 1.2) if n[0] != near[1][0] else 1)  # not while it crosses the arc
            m.submobjects[0].set_opacity(max(0, 3 * x - 2))
            m.submobjects[1].set_opacity(max(0, 3 * x - 2))
            # without "A =", the rest is centred
            m.shift((1 - x) * (m.get_center() - m.submobjects[2].get_center()))
            out.add(m)
        return out.set_z_index(6)

    return at


def bound_mark(epsilon=EPSILON, font_size=38):
    """Function of place, h, how much of it is drawn: the length ε beside the sagitta, hanging from the arc."""
    name = formula(r"\varepsilon")
    look(name, size=font_size, color=RED)

    def at(x, h, drawn):
        _, b, _, foot, _ = _triplet(x, h)
        w = (foot - b) / np.linalg.norm(foot - b)
        n = np.array([w[1], -w[0]])
        p, q = b + 28 * n, b + 28 * n + epsilon * drawn * w
        cap = lambda z: _line([z - 9 * n, z + 9 * n], RED, 4)
        mark = name.copy().move_to(P(*(q + 28 * w))).set_opacity(drawn)
        shown = min(1, 5 * drawn)
        return VGroup(_line([p, q + 1e-3 * w], RED, 5).set_stroke(opacity=shown),
                      *[cap(z).set_stroke(opacity=shown) for z in (p, q)], mark).set_z_index(6)

    return at


# ── the samples ──────────────────────────────────────────────────────────────
def small(q, color=INK, r=5.5):
    return Circle(radius=U(r), fill_color=color, fill_opacity=1, stroke_color=WHITE, stroke_width=1.2).move_to(P(*q))


def fine_samples():
    return VGroup(*[small(curve(T0 + k * FINE)) for k in SAMPLES]).set_z_index(3)


def fine_step():
    """The distance between two samples, above the arc: line and the middle between them."""
    a, c = curve(T0 - 5 * FINE), curve(T0 - 4 * FINE)
    up = np.array([0, -18])
    return _line([a + up, c + up], BLUE, 5), (a + c) / 2


def passes(m, i=0):
    return sagitta(T0 + i * FINE, m * FINE)[-1] <= BOUND


M_STAR = max(m for m in range(1, 20) if passes(m))


def chord(m, i=0.0):
    """Triplet of samples i - m, i, i + m, green below the bound and red above."""
    t, h = T0 + i * FINE, m * FINE
    a, b, c, foot, _ = sagitta(t, h)
    ok = passes(m, i)
    color = GREEN if ok else RED
    return VGroup(
        _area(curve(np.linspace(t - h, t + h, 120))).set_fill(OK_FILL if ok else COARSE_FILL).set_z_index(-1),
        _line([a, c], color, 4.5).set_z_index(1),
        sagitta_line(m, i),
        *[_point(q, color).set_z_index(5) for q in (a, c)],
        _point(b).set_z_index(6),
    )


def sagitta_line(m, i=0.0):
    _, b, _, foot, _ = sagitta(T0 + i * FINE, m * FINE)
    return _line([foot, b], ORANGE, 7).set_z_index(4)


def sample_labels(font_size=27):
    """Function of m: the names of the three samples."""
    names = {}
    for m in range(1, M_STAR + 2):
        names[m] = [formula(f"y_{{i{sign}}}") for sign in (f"-{m}", "", f"+{m}")]
        look(*names[m], size=font_size)

    def at(m):
        a, b, c, *_ = sagitta(T0, m * FINE)
        out = VGroup()
        close = max(0.0, 1 - (m - 1) / 3)  # three neighbours: the names go apart
        for x, q, d in zip(names[int(round(m))], (a, b, c), ((-40, -26 - 20 * close), (14, -38 - 36 * close), (48, -26 + 2 * close))):
            out.add(x.copy().move_to(P(*(q + d))))
        return out.set_z_index(6)

    return at


def coarse():
    """The trajectory with steps of m* samples: line and points."""
    q = [curve(T0 + k * M_STAR * FINE) for k in range(-2, 3)]
    return _line(q, ORANGE, 5).set_z_index(4), VGroup(*[_point(x, ORANGE) for x in q]).set_z_index(6), (q[0] + q[1]) / 2


# ── the sagitta against the span ─────────────────────────────────────────────
# at: the origin; spacing: px between two m; scale: px of height per px of sagitta; height: of the vertical axis
def axes(at=(1110, 800), spacing=46, scale=2.1, height=430, font_size=32):
    (X0, Y0), UP_, WIDE = at, scale, 14.2 * spacing
    axis = lambda end: Arrow(P(X0, Y0), P(*end), buff=0, color=MUTED, stroke_width=2.5, tip_length=0.16)
    bound = DashedLine(P(X0, Y0 - UP_ * BOUND), P(X0 + WIDE - 20, Y0 - UP_ * BOUND), color=RED, stroke_width=3)
    names = SimpleNamespace(
        m=formula("m"), s=formula("s(m)"), e=formula(r"\varepsilon")
    )
    look(names.m, names.s, names.e, size=font_size)
    look(names.s, color=ORANGE)
    look(names.e, color=RED)
    place(names.m, X0 + WIDE - 6, Y0 + 30, "center")
    place(names.s, X0 + 18, Y0 - height + 18, "left")
    place(names.e, X0 - 16, Y0 - UP_ * BOUND, "right")
    return SimpleNamespace(axes=VGroup(axis((X0 + WIDE, Y0)), axis((X0, Y0 - height))), bound=bound, names=names)


def stems(at=(1110, 800), spacing=46, scale=2.1, font_size=25):
    """For m = 1 .. m* + 1: line, point, number."""
    out, (X0, Y0) = [], at
    for m in range(1, M_STAR + 2):
        x, y = X0 + m * spacing, Y0 - scale * sagitta(T0, m * FINE)[-1]
        color = GREEN if passes(m) else RED
        number = formula(str(m))
        look(number, size=font_size, color=MUTED)
        place(number, x, Y0 + 28, "center")
        out.append(SimpleNamespace(
            line=_line([(x, Y0), (x, y)], color, 5).set_z_index(2), point=small((x, y), color, 9).set_z_index(3),
            number=number, at=(x, y), axis=Y0,
        ))
    return out


def grown_stems(all_, grown):
    """The stems up to span `grown`; the last one is growing from the axis."""
    out = VGroup()
    for m, b in enumerate(all_, 1):
        x = min(1.0, grown - m + 1)
        if x <= 0:
            continue
        top = (b.at[0], b.axis + (b.at[1] - b.axis) * x)
        point = b.point.copy().move_to(P(*top))
        number = b.number.copy()
        if x < 1:
            for g in (point, number):
                g.set_opacity(min(1, 4 * x))
        color = b.line.get_stroke_color()
        out.add(_line([(top[0], b.axis), top], color, 5).set_z_index(2), point, number)
    return out


def one_by_one(n):
    """Rate: n equal steps, each one starting and ending still."""
    def rate(x):
        k = min(int(x * n), n - 1)
        return (k + smooth(x * n - k)) / n
    return rate


def chosen(stem, font_size=34, radius=19):
    ring = Circle(radius=U(radius), stroke_color=INK, stroke_width=3).move_to(P(*stem.at)).set_z_index(5)
    name = formula("m^{*}")
    look(name, size=font_size)
    place(name, stem.at[0], stem.axis + 28, "center")
    return ring, name
