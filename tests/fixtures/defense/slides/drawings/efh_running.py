"""What the two pages of the reference error share: EFH and VPT, dashed curves, live readouts and sliders."""

from sections.part3_efh.figures.common import *

EM = 27.0  # readouts
TAU_RANGE, DELTA_RANGE = (0.07, 1.1), (0.0004, 0.085)  # slider tracks
READOUT_X, TRACK = 1520.0, (1670.0, 1805.0)


def survival_and_vpt(tau, delta, e=E):
    """Survival s_t of the error e (its sum is the EFH) and VPT, as in the thesis code."""
    gate = expit((tau - e) / delta)
    s = np.exp(np.cumsum(np.log(np.clip(gate, 1e-300, None))))
    return s, int(np.argmax(e > tau)) if np.any(e > tau) else T


def cruise(t, ease=0.1):
    """Constant speed with a short start and stop."""
    v = 1.0 / (1.0 - ease)
    if t < ease:
        return 0.5 * v * t * t / ease
    if t > 1 - ease:
        return 1.0 - 0.5 * v * (1 - t) ** 2 / ease
    return 0.5 * v * ease + v * (t - ease)


def mix(c0, c1, a):
    return interpolate_color(ManimColor(c0), ManimColor(c1), float(np.clip(a, 0, 1)))


def live(draw):
    """Group whose members are drawn again every frame (always_redraw is too slow with this many)."""
    g = VGroup()
    g.add_updater(lambda m: setattr(m, "submobjects", draw()))
    return g


def dashed(points, color, width, period=15.0, ratio=0.55):
    """Dashes of fixed length measured from the start of the line, so that they stay still while it grows."""
    p = np.asarray(points, float)
    g = VGroup()
    if len(p) < 2:
        return g
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    for a in np.arange(0.0, s[-1], period):
        b = min(a + ratio * period, s[-1])
        if b - a <= 0.5:
            continue
        ends = [[np.interp(v, s, p[:, 0]), np.interp(v, s, p[:, 1])] for v in (a, b)]
        dash = VMobject().set_points_as_corners([P(*q) for q in (ends[0], *p[(s > a) & (s < b)], ends[1])])
        g.add(dash.set_stroke(color, width).set_fill(opacity=0))
    return g


class Readout:
    """A formula "name = 88.8" whose digits are replaced by those of a number."""

    def __init__(self, name, digits, color, em=EM):
        self.form = tex(name, "=", digits, em=em, color=color)
        self.glyphs = {c: tex(c, em=em, color=color) for c in "0123456789."}

    @property
    def eq_x(self):
        return self.form[1].get_center()[0] * 100 + CX

    def eq_at(self, x):
        self.form.shift(RIGHT * U(x - self.eq_x))
        return self

    def __call__(self, number, y, opacity=1.0):
        name, eq, digits = form = self.form.copy()
        form.shift(UP * (P(0, y)[1] - eq.get_center()[1]))
        g = VGroup(name, eq)
        whole = len(number.partition(".")[0])
        pairs = list(zip(number, digits[-len(number) :]))
        for c, slot in pairs[:whole][::-1] + pairs[whole:]:  # drawn outwards from the units: digits touch
            m = self.glyphs[c].copy()
            m.move_to(np.array([slot.get_center()[0], 0, 0]))
            g.add(m.shift(UP * (slot.get_bottom()[1] - m.get_bottom()[1])))
        return g.set_opacity(opacity).set_z_index(6)


def parameter_readouts(delta_digits="0.000"):
    """Readouts of tau and delta, with their equal signs aligned."""
    tau = Readout(r"\tau", "0.00", INK)
    place(tau.form, READOUT_X, 0, "left")
    return tau, Readout(r"\delta", delta_digits, INK).eq_at(tau.eq_x)


def slider(readout, number, value, span, y, opacity, lit):
    """Readout with a log track and a dot at the value; grey, or coloured when lit = 1."""
    x0, x1 = TRACK
    f = (np.log(value) - np.log(span[0])) / (np.log(span[1]) - np.log(span[0]))
    x = x0 + float(np.clip(f, 0, 1)) * (x1 - x0)
    track = Line(P(x0, y), P(x1, y), stroke_color=mix(LIGHT, PLUM_LIGHT, lit), stroke_width=3.0, stroke_opacity=opacity)
    return [
        readout(number, y).set_color(mix(MUTED, INK, lit)).set_opacity(opacity),
        track.set_z_index(5),
        Dot(P(x, y), radius=U(9), color=mix(MUTED, PLUM, lit)).set_opacity(opacity).set_z_index(6),
    ]
