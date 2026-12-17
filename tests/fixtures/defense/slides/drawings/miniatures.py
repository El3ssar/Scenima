"""Small drawings of the three parts: the dendrocycle, the sagitta and the gate of the EFH (illustrative)."""

from types import SimpleNamespace

from sections.part4_hpo.figures.common import *
from slides.drawings.nodes import direction, edge, node

# ── dendrocycle ──────────────────────────────────────────────────────────────
N_CORE, RING, NODE, STEP = 9, 70.0, 9.0, 31.0  # core nodes; radii and spacing in px
CHAINS = {0: (3, 6), 1: (1, -6), 2: (2, 5), 3: (3, -4), 5: (2, 6), 6: (1, -5), 7: (3, 4)}  # nodes and tilt (degrees)


def _edge(p, q, color):
    return edge(p, q, color, gap=NODE + 2, width=1.8, tip=7.5, half_tip=3.25, overlap=0.8)


def dendrocycle(x, y):
    """drawing (centre of the ring at x, y); ends: the last node of every driven chain, relative to the centre."""
    angle = [90 - 360 * (k + 0.5) / N_CORE for k in range(N_CORE)]
    core = [RING * direction(a) for a in angle]
    chains = {
        k: [core[k] + ((m + 1) * STEP + 6) * direction(angle[k] + tilt) for m in range(n)]
        for k, (n, tilt) in CHAINS.items()
    }
    centre = np.array([x, y])
    m = VGroup()
    for p, q in zip(core, core[1:] + core[:1]):
        m.add(_edge(centre + p, centre + q, CORE).set_z_index(1))
    for k, chain in chains.items():
        for p, q, color in zip([core[k], *chain], chain, [CORE] + [DRIVEN] * len(chain)):  # colour of the tail node
            m.add(_edge(centre + p, centre + q, color))
    for p, color in [(p, CORE) for p in core] + [(p, DRIVEN) for chain in chains.values() for p in chain]:
        m.add(node(centre + p, color, NODE, border=1.6))
    return SimpleNamespace(drawing=m, ends={k: chain[-1] for k, chain in chains.items()})


# ── sagitta ──────────────────────────────────────────────────────────────────
CURVE_GREY, SAGITTA_DARK = "#D3D8E2", "#A3541A"


def _arc(t):
    return 0.56 * np.array([275 * (t - 0.25 * t * t), -205 * t * t])  # px, y up


def _at(p):
    return P(p[0], -p[1])


def sagitta(x, y):
    """Curve, its samples A, B, C, the chord AC and the sagitta from B; centred at (x, y)."""
    A, B, C = _arc(-1), _arc(0), _arc(1)
    u = (C - A) / np.linalg.norm(C - A)
    foot = A + u * np.dot(B - A, u)
    up = (B - foot) / np.linalg.norm(B - foot)

    curve = VMobject().set_points_smoothly([_at(_arc(t)) for t in np.linspace(-1.18, 1.30, 120)])
    curve.set_stroke(CURVE_GREY, 7.0).set_fill(opacity=0)
    chord = DashedLine(
        _at(A - u * 26), _at(C + u * 26), dash_length=U(9), dashed_ratio=0.55, stroke_color=INK, stroke_width=2.2
    )
    height = Line(_at(B), _at(foot), stroke_color=SAG, stroke_width=5.2)
    corner = VMobject().set_points_as_corners([_at(foot + u * 11), _at(foot + u * 11 + up * 11), _at(foot + up * 11)])
    corner.set_stroke(SAGITTA_DARK, 1.8)
    samples = VGroup(
        *[
            Dot(_at(p), radius=U(8.5), fill_color=SAG, fill_opacity=1, stroke_color=WHITE, stroke_width=2.6)
            for p in (A, B, C)
        ]
    )
    m = VGroup(
        curve.set_z_index(0),
        chord.set_z_index(1),
        height.set_z_index(2),
        corner.set_z_index(2),
        samples.set_z_index(3),
    )
    return m.shift(P(x, y) - m.get_center())


# ── gate ─────────────────────────────────────────────────────────────────────
GATE_W, GATE_H = 320.0, 160.0


def gate(x, y):
    """Step and sigmoid against the error e, with the threshold tau; the plot box is centred at (x, y)."""
    x0, y0 = x - GATE_W / 2, y + GATE_H / 2  # origin of the axes
    top, x_tau = y0 - 0.86 * GATE_H, x0 + 0.52 * GATE_W
    axes = VGroup(
        Line(P(x0, y0 + 2), P(x0, y0 - GATE_H - 4), stroke_color=MUTED, stroke_width=2.0),
        Line(P(x0 - 2, y0), P(x0 + GATE_W + 6, y0), stroke_color=MUTED, stroke_width=2.0),
    )
    step = VGroup(
        Line(P(x0, top), P(x_tau, top), stroke_color=LIGHT, stroke_width=3.0),
        Line(P(x_tau, y0 - 3), P(x0 + GATE_W, y0 - 3), stroke_color=LIGHT, stroke_width=3.0),
    )
    xs = np.linspace(x0, x0 + GATE_W, 160)
    sigmoid = 1 / (1 + np.exp(-(x_tau - xs) / (0.055 * GATE_W)))
    curve = VMobject().set_points_smoothly([P(a, y0 - 3 - (y0 - 3 - top) * b) for a, b in zip(xs, sigmoid)])
    curve.set_stroke(EFHC, 4.0).set_fill(opacity=0)
    tau_line = DashedLine(
        P(x_tau, y0),
        P(x_tau, y0 - GATE_H - 2),
        dash_length=U(7),
        dashed_ratio=0.5,
        stroke_color=MUTED,
        stroke_width=1.8,
    )
    return VGroup(
        axes.set_z_index(0),
        step.set_z_index(0),
        tau_line.set_z_index(1),
        curve.set_z_index(2),
        tex(r"\tau", em=24).move_to(P(x_tau, y0 + 20)),
        tex("e", em=24).move_to(P(x0 + GATE_W + 22, y0)),
    )
