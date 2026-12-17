"""The arc of the sagitta slides (illustrative, no data): straight steps on it with a zoom into one of them, and the
construction of the sagitta. Same curve and place as the film A_sagitta_construction.mp4 (figures/construction.py)."""

from types import SimpleNamespace

from deck.manim.base import MUTED, PI, WHITE, Circle, DashedLine, P, Polygon, U, VGroup, VMobject, np
from deck.manim.base import INK, LIGHT, ManimColor, place
from deck.sagitta import ACC_FILL
from deck.stage import formula, look
from deck.theme import SEC

ORANGE = SEC["sagitta"]
SAMPLES = np.linspace(0.15, 2.95, 6)
ONE = (SAMPLES[1], SAMPLES[2])  # the step of the zoom: the second arc from the left
MIDDLE = sum(ONE) / 2
ZOOMED = dict(at=(500, 600), width=640)  # middle and length of its chord after the zoom
T0, H = PI / 2, 1.10  # the triplet of the sagitta drawing


# ── the curve, in slide px ───────────────────────────────────────────────────
def curve(t):
    t = np.asarray(t, float)
    return np.stack([540 - 420 * np.cos(t), 890 - 200 * (2.45 * np.sin(t) + 0.42 * np.sin(2 * t))], axis=-1)


def _velocity(t):
    return np.array([420 * np.sin(t), -200 * (2.45 * np.cos(t) + 0.84 * np.cos(2 * t))])


def _acceleration(t):
    return np.array([420 * np.cos(t), 200 * (2.45 * np.sin(t) + 1.68 * np.sin(2 * t))])


def _line(points, color, width):
    return VMobject().set_points_as_corners([P(*q) for q in points]).set_stroke(color, width).set_fill(opacity=0)


def _area(points):
    return Polygon(*[P(*q) for q in points], fill_color=ACC_FILL, fill_opacity=1, stroke_width=0)


def _point(q, color=INK):
    return Circle(radius=U(8), fill_color=color, fill_opacity=1, stroke_color=WHITE, stroke_width=2.4).move_to(P(*q))


def arrow(start, end, color, width=7.0, tip=30.0):
    start, end = np.asarray(start, float), np.asarray(end, float)
    length = np.linalg.norm(end - start)
    u = (end - start) / length
    n = np.array([-u[1], u[0]])
    tip = min(tip, 0.55 * length)
    neck, w, b = end - tip * u, width / 2, 0.42 * tip
    corners = [start + w * n, neck + w * n, neck + b * n, end, neck - b * n, neck - w * n, start - w * n]
    return Polygon(*[P(*q) for q in corners], fill_color=color, fill_opacity=1, stroke_width=0).set_z_index(4)


def ring(m, radius=31):
    """Circle around a symbol."""
    return Circle(radius=U(radius), color=ORANGE, stroke_width=4.5, fill_opacity=0).move_to(m).set_z_index(7)


# ── the steps ────────────────────────────────────────────────────────────────
def _view(zoom, at, width):
    """Slide px of a point of the curve: zoom 0 (all the steps) to 1 (only one)."""
    a, c = curve(ONE[0]), curve(ONE[1])
    start = (a + c) / 2
    full = width / np.linalg.norm(c - a)
    k = full**zoom
    to = start + (np.array(at, float) - start) * ((k - 1) / (full - 1))
    return lambda q: to + k * (q - start)


def _reach(drawn):
    """Where a pen at constant speed along the curve is (parameter of the curve)."""
    t = np.linspace(0.02, PI - 0.02, 800)
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(curve(t), axis=0), axis=1))])
    return float(np.interp(drawn * length[-1], length, t))


def pen(drawn):
    """The curve of steps(0), drawn until a fraction of its length."""
    end = _reach(drawn)
    arc = lambda a, b: curve(np.linspace(a, min(b, end), 300))
    out = VGroup(_line(arc(0.02, PI - 0.02), LIGHT, 4.5))
    if end > SAMPLES[0]:
        out.add(_line(arc(SAMPLES[0], SAMPLES[-1]), INK, 5.4).set_z_index(1))
    return out


def straight(drawn):
    """The chords of steps(0), drawn until a fraction of their length."""
    q = curve(SAMPLES)
    length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    end = drawn * length[-1]
    last = [np.interp(end, length, q[:, k]) for k in (0, 1)]
    return _line([*q[length < end], last], ORANGE, 5.0).set_z_index(2)


def steps(zoom, zoomed=ZOOMED):
    """tail, areas, curve, chords, points; everything outside the step of the zoom fades with it."""
    view = _view(zoom, **zoomed)
    rest = float(np.clip(1 - zoom / 0.7, 0, 1))
    pieces = list(zip(SAMPLES, SAMPLES[1:]))
    arc = lambda a, b: view(curve(np.linspace(a, b, 80)))
    faded = lambda m, opacity: m.set_stroke(opacity=opacity)

    tails = VGroup(
        faded(_line(arc(0.02, ONE[0] - 0.13), LIGHT, 4.5), rest),
        faded(_line(arc(ONE[1] + 0.12, PI - 0.02), LIGHT, 4.5), rest),
        _line(arc(ONE[0] - 0.13, ONE[0]), LIGHT, 4.5),
        _line(arc(ONE[1], ONE[1] + 0.12), LIGHT, 4.5),
    ).set_z_index(0)
    areas, curves, chords, points = VGroup(), VGroup(), VGroup(), VGroup()
    for a, b in pieces:
        shown = 1 if a == ONE[0] else rest
        areas.add(_area(arc(a, b)).set_fill(opacity=shown))
        curves.add(faded(_line(arc(a, b), INK, 5.4), shown))
        chords.add(faded(_line([view(curve(a)), view(curve(b))], ORANGE, 5.0), shown))
    for t in SAMPLES:
        shown = 1 if t in ONE else rest
        points.add(_point(view(curve(t))).set_opacity(shown))
    out = VGroup(
        tails, areas.set_z_index(-1), curves.set_z_index(1), chords.set_z_index(2), points.set_z_index(5)
    )
    out.tails, out.areas, out.curves, out.chords, out.points_ = tails, areas, curves, chords, points
    return out


def one_step(zoomed=ZOOMED, v_length=270, a_scale=0.42):
    """What is drawn on the zoomed step (the place given to steps): middle (point), v, a, along, across (arrows), sagitta, and their tips (px)."""
    view = _view(1, **zoomed)
    a, b, c = (view(curve(t)) for t in (ONE[0], MIDDLE, ONE[1]))
    v, acc = _velocity(MIDDLE), _acceleration(MIDDLE)
    v_hat, u = v / np.linalg.norm(v), (c - a) / np.linalg.norm(c - a)
    v, acc = v_length * v_hat, a_scale * acc
    along = (acc @ v_hat) * v_hat
    across = acc - along
    foot = a + u * ((b - a) @ u)
    side = lambda q, w: VGroup(DashedLine(P(*(b + q)), P(*(b + w)), dash_length=U(9), color=MUTED, stroke_width=2))
    return SimpleNamespace(
        middle=_point(b).set_z_index(6),
        v=arrow(b, b + v, SEC["intro"]),
        a=arrow(b, b + acc, INK),
        along=arrow(b, b + along, MUTED, tip=24).set_z_index(5),
        across=arrow(b, b + across, ORANGE, 8.5, 34).set_z_index(5),
        sides=VGroup(side(along, acc), side(across, acc)),
        sagitta=_line([foot, b], ORANGE, 9).set_z_index(4),
        sagitta_shape=arrow(b, foot, ORANGE, 8.5, 1e-3).set_z_index(5),
        tips=SimpleNamespace(v=b + v, a=b + acc, along=b + along, across=b + across),
        ends=(a, b, c),
        half=(b + foot) / 2,
    )


# ── the sagitta ──────────────────────────────────────────────────────────────
def construction(font_size=30.5, s_size=33.3):
    """The drawing of the sagitta, as the first frame of the film: shapes, corner (right angle, foot), labels."""
    a, b, c = (curve(T0 + k * H) for k in (-1, 0, 1))
    u = (c - a) / np.linalg.norm(c - a)
    foot = a + u * ((b - a) @ u)
    w = (b - foot) / np.linalg.norm(b - foot)
    k = 17.0
    square = [foot + k * u, foot + k * u + k * w, foot + k * w]
    # labels at the places of figures/construction.py (200 px per unit)
    middle = (b + foot) / 2
    label = lambda name, at: formula(point=name, eq="=", y=at)
    labels = VGroup(label("A", "y(t-h)"), label("B", "y(t)"), label("C", "y(t+h)"), formula(s="s", of="(t;h)"))
    look(*labels[:3], size=font_size)
    look(labels[3], size=s_size, color=ORANGE)
    place(labels[0], a[0] + 12, a[1] + 60, "left")
    place(labels[1], *(b + 52 * np.array([0.3714, -0.9285]) + [0, -8]), "center")
    place(labels[2], c[0] - 12, c[1] + 56, "right")
    place(labels[3], middle[0] + 24, middle[1] - 4, "left")
    shapes = from_step(1)
    corner = VGroup(
        _line(square, INK, 2.1).set_z_index(2),
        Circle(radius=U(5), fill_color=ORANGE, fill_opacity=1, stroke_color=WHITE, stroke_width=1.6).move_to(P(*foot)).set_z_index(3),
    )
    out = VGroup(shapes, corner, labels.set_z_index(5))
    out.shapes, out.corner, out.labels = shapes, corner, labels
    return out


def triangle(u_length=170):
    """Arrows on the drawing of the sagitta: whole (A to B), u, along (A to foot), across (foot to B), the middle of
    whole and the place of the label of u (px)."""
    a, b, c = (curve(T0 + k * H) for k in (-1, 0, 1))
    u = (c - a) / np.linalg.norm(c - a)
    foot = a + u * ((b - a) @ u)
    up = np.array([u[1], -u[0]])
    return SimpleNamespace(
        whole=arrow(a, b, INK),
        u=arrow(a, a + u_length * u, SEC["intro"], 7, 28),
        along=arrow(a, foot, SEC["intro"], 8),
        across=arrow(foot, b, ORANGE, 9, 32),
        whole_at=(a + b) / 2,
        u_at=a + (u_length - 50) * u + 34 * up,
    )


def _triplet(p):
    return [x + (T0 + k * H - x) * p for x, k in zip((ONE[0], MIDDLE, ONE[1]), (-1, 0, 1))]


def beside_point(mark, target, k, zoomed=ZOOMED):
    """For each_frame: the mark of point k follows it, turning around it to the place of target."""
    at = lambda p: P(*_view(1 - _ahead(p), **zoomed)(curve(_triplet(p)[k])))
    polar = lambda q: (np.hypot(q[0], q[1]), np.arctan2(q[1], q[0]))
    ends = []

    def follow(m, p):
        if not ends:
            ends.extend([polar(m.get_center() - at(0)), polar(target.get_center() - at(1))])
        (r0, f0), (r1, f1) = ends
        turn = (f1 - f0 + PI) % (2 * PI) - PI
        r, f = r0 + (r1 - r0) * _ahead(p), f0 + turn * _ahead(p)
        m.move_to(at(p) + r * np.array([np.cos(f), np.sin(f), 0]))
        m.shift(np.array([max(0, P(108, 0)[0] - m.get_left()[0]), 0, 0]))  # inside the clip

    return follow


def _ahead(p):
    return 1 - (1 - p) ** 2


def from_step(p, zoomed=ZOOMED):
    """The zoomed step (p = 0) becomes the arc of the sagitta (p = 1): the view moves back while the step widens."""
    view = _view(1 - _ahead(p), **zoomed)
    mix = lambda x, y: x + (y - x) * p
    t = _triplet(p)
    a, b, c = (view(curve(x)) for x in t)
    u = (c - a) / np.linalg.norm(c - a)
    foot = a + u * ((b - a) @ u)
    arc = view(curve(np.linspace(t[0], t[2], 200)))
    wide = p**3  # the tails come last, so that they do not cross the text
    ends = ONE[0] - 0.13 + (0.02 - ONE[0] + 0.13) * wide, ONE[1] + 0.12 + (PI - 0.02 - ONE[1] - 0.12) * wide
    tail = view(curve(np.linspace(*ends, 300)))
    # dashes at fixed fractions of the chord, joined at p = 0
    n, ratio = 25, mix(1.0, 0.56)
    color = ManimColor(ORANGE).interpolate(ManimColor(MUTED), p)
    if p == 0:
        chord = VGroup(_line([a, c], color, 5.0))
    else:
        gap = 1 / (n - 1 + ratio)
        chord = VGroup(*[
            _line([a + (c - a) * k * gap, a + (c - a) * (k + ratio) * gap], color, mix(5.0, 3.6)) for k in range(n)
        ])
    return VGroup(
        _area(arc).set_z_index(-1),
        _line(tail, LIGHT, 4.5),
        _line(arc, INK, 5.4).set_z_index(1),
        chord.set_z_index(2),
        _line([foot, b], ORANGE, 8.2).set_z_index(2),
        *[_point(q).set_z_index(5) for q in (a, b, c)],
    )
