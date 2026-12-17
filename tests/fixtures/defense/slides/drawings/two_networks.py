"""Two copies of the drawn 30-node network (rescaled to rho = 0.5) fed by the same Ulam input u(t); the nodes are
shaded by their state (illustrative)."""

from types import SimpleNamespace

from deck.manim import esn as E
from sections.part1_transients.figures.common import *
from slides.drawings.distance_graph import RHO, T_AXIS, polyline, ulam_input, up_to



def _levels(x, u):
    """Shading of the nodes at every time, from the initial state x."""
    W = E.WMAT * (RHO / np.max(np.abs(np.linalg.eigvals(E.WMAT))))
    W_in = E.WIN[:, 1]  # only the middle input node is drawn
    out = [E.act_level(x)]
    for t in range(T_AXIS):
        x = np.tanh(W_in * u[t] + W @ x)
        out.append(E.act_level(x))
    return out


def _network(anchor, scale, levels):
    d = E.esn_drawing(scale, anchor, levels=levels)
    d["ins"] = VGroup(*[edge for edge, (k, _) in zip(d["ins"], E.IN_EDGES) if k == 1])
    d["inp"] = VGroup(d["inp"][1])
    return d


def _fork(box, anchors, scale):
    """The line from u(t) to the two input nodes."""
    x0, y0, w, h = box
    x, y = x0 + w + 30, y0 + h / 2
    inputs = [a + scale * (np.array([E.X_IN, E.IO_Y[1]]) - E.A5) for a in anchors]
    fork = VGroup(Line(P(x0 + w + 8, y), P(x, y)))
    tips = VGroup()
    for xi, yi in inputs:
        arrow = Line(P(x, yi), P(xi - E.R_IO * scale - 3, yi))
        fork.add(Line(P(x, y), P(x, yi)), arrow)
        tip = Triangle(fill_color=E.EDGE_IN, fill_opacity=1, stroke_width=0).scale(U(6)).rotate(-PI / 2)
        tips.add(tip.move_to(arrow.get_end() + LEFT * U(4)))
    fork.set_stroke(E.EDGE_IN, 2.0)
    return fork.add(*tips).set_z_index(0.5)


def two_networks(at=((390, 386), (390, 641)), scale=0.375, input_at=(180, 611), input_size=(150, 90)):
    """at: where each copy is (the middle of its left side); input_at, input_size: top left corner, width and height of
    the graph of u(t)."""
    anchors = [np.array(a, float) for a in at]
    box = (*input_at, *input_size)
    u = ulam_input()
    x0, y0, w, h = box
    frame = VGroup(
        Line(P(x0, y0 + h), P(x0 + w, y0 + h), stroke_color=MUTED, stroke_width=2.0),
        Line(P(x0, y0), P(x0, y0 + h), stroke_color=MUTED, stroke_width=2.0),
    )

    def input_curve(t):
        points = [P(x0 + 6 + (w - 12) * x / T_AXIS, y0 + h / 2 - (h / 2 - 8) * v) for x, v in zip(*up_to(t, u))]
        return polyline(points, INK, 2.0)

    states = np.random.default_rng(1).uniform(-1, 1, E.N), np.zeros(E.N)
    levels = [_levels(x, u) for x in states]
    networks = [_network(a, scale, lev[0]) for a, lev in zip(anchors, levels)]

    def shade(t):
        for network, lev in zip(networks, levels):
            E.set_levels(network["nodes"], lev[int(t)])

    return SimpleNamespace(
        networks=VGroup(*[VGroup(*network.values()) for network in networks]),
        shade=shade,
        right_ends=[tuple(a + scale * np.array([1040, 340])) for a in anchors],  # middle of the right side of each
        input_frame=frame,
        fork=_fork(box, anchors, scale),
        input_curve=input_curve,
    )
