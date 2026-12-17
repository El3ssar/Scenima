"""The echo state network of the motivation: nodes, edges and closed loop (geometry and weights of deck.manim.esn),
full size on the slide and small at its top left."""

from types import SimpleNamespace

from deck.manim.esn import *
from sections.motivation.figures.common import DRAWN_LEVELS

SMALL_STROKE = 0.8  # factor of the line widths
SMALL_LABEL = 0.75  # labels are 40 px on the full-size drawing and 30 px on the small one
LABEL_AT = SimpleNamespace(  # middle of the labels, full size (slide px)
    u=(330, 878), x=(960, 878), y=(1590, 878), W_in=(560, 368), W=(960, 358), W_out=(1370, 368)
)
ACCENT = theme.SEC["transient"]


def to_small(*items, at=(120, 182), scale=0.57, label_scale=SMALL_LABEL):
    """The items (full size) take their size and place in the small layout: top left corner at, scale; labels:
    label_scale."""
    for m in items:
        _to_small(m, at, scale, label_scale)


def small(m, at=(120, 182), scale=0.57):
    """Copy of m (full size) in the small layout."""
    return _to_small(m.copy(), at, scale)


def _to_small(m, at, scale, label_scale=SMALL_LABEL):
    m.scale(scale, about_point=P(*A5)).shift(P(*at) - P(*A5))
    for x in m.get_family():
        if x.get_stroke_width() > 0:
            x.set_stroke(width=x.get_stroke_width() * SMALL_STROKE, family=False)
    return m.scale(label_scale / scale) if isinstance(m, MathTex) else m


def paint(nodes, levels):
    for node, level in zip(nodes, levels):
        node.set_fill(node_color(level), 1)
    return nodes


def accent_label(label, color):
    """The label takes the colour, 1.4 times larger."""
    label.set_color(color).scale(1.4, about_edge=DOWN).shift(UP * U(5))


def _feedback_loop(small):
    xo, xi = X_OUT + R_IO + 2, X_IN - R_IO - 3
    bus = rounded_path(
        [(xo, IO_Y[2]), (BUS_R, IO_Y[2]), (BUS_R, LOOP_Y), (BUS_L, LOOP_Y), (BUS_L, IO_Y[2]), (xi - 10, IO_Y[2])]
    )
    right = [Line(P(xo, y), P(BUS_R, y)) for y in IO_Y[:2]]
    left = [Line(P(BUS_L, y), P(xi - 10, y)) for y in IO_Y[:2]]
    for m in (bus, *right, *left):
        m.set_stroke(ORANGE, 2.6)
    loop = dict(
        right=VGroup(*[DashedVMobject(m, num_dashes=2, dashed_ratio=0.6) for m in right]),
        bus=DashedVMobject(bus, num_dashes=150, dashed_ratio=0.55),
        left=VGroup(*[DashedVMobject(m, num_dashes=3, dashed_ratio=0.6) for m in left]),
        tips=VGroup(*[tri_tip(xi + 2, y) for y in IO_Y]),
    )
    return SimpleNamespace(**{k: small(m.set_z_index(1.5)) for k, m in loop.items()})


def _feedback_paths(small):
    xo, xi = X_OUT + R_IO + 2, X_IN - R_IO - 3
    return [
        small(rounded_path([(xo, y), (BUS_R, y), (BUS_R, LOOP_Y), (BUS_L, LOOP_Y), (BUS_L, y), (xi, y)])) for y in IO_Y
    ]


def _arrows(small):
    arrows = small(VGroup(*[rec_edge(j, i, tip=True, color=ACCENT) for j, i in EDGES]).set_z_index(1.2))
    for a in arrows:
        a.set_stroke(width=2.0)
        a.get_tip().set_stroke(width=0)
    return arrows


def _rings(small):
    return small(
        VGroup(
            *[
                Circle(radius=U(R_RES + 6), stroke_color="#7F9CC0", stroke_width=1.4, fill_opacity=0).move_to(P(*xy))
                for xy in NODES
            ]
        ).set_z_index(2)
    )


def esn_network(small_at=(120, 182), small_scale=0.57):
    """small_at, small_scale: top left corner and scale of the small drawing.
    Full size: label_at; blob, recurrent, inputs, readout (edges); nodes, input_nodes, output_nodes.
    Small: loop, arrows (recurrent edges with direction), rings; step for the pulses of the autonomous run."""
    small = lambda m: _to_small(m.copy(), small_at, small_scale)
    net = SimpleNamespace(
        label_at=LABEL_AT,
        blob=blob().set_z_index(0),
        recurrent=VGroup(*[rec_edge(j, i) for j, i in EDGES]).set_z_index(1.2),
        inputs=VGroup(*[in_edge(k, i) for k, i in IN_EDGES]).set_z_index(1.1),
        readout=VGroup(*[out_edge(NODES[i], k, R_RES + 2) for i in READ_NODES for k in range(3)]).set_z_index(1),
        nodes=VGroup(*[res_node(i, level) for i, level in enumerate(DRAWN_LEVELS)]).set_z_index(3),
        input_nodes=VGroup(*[io_node(k, X_IN, INK) for k in range(3)]).set_z_index(4),
        output_nodes=VGroup(*[io_node(k, X_OUT, ORANGE) for k in range(3)]).set_z_index(4),
        loop=_feedback_loop(small),
        arrows=_arrows(small),
        rings=_rings(small),
    )
    net.pulses, net.step = _pulses(net, small)
    return net


def _pulses(net, small):
    """Dots that travel along the feedback, the input edges and the readout; step(old, new) moves them during one step
    of 1.17 s in which the node levels go from old to new."""
    T = 1.17
    feedback, inputs, readout = _feedback_paths(small), small(net.inputs), small(net.readout)
    plan = [(p, 0, 0.495, 0.95) for p in feedback]  # path, start and end (s), opacity
    plan += [(e, 0.45, 0.72, 0.9) for e in inputs]
    plan += [(e, 0.7875, 1.1025, 0.9) for e in readout]
    dots = VGroup(*[Dot(radius=U(4.5), color=ORANGE, fill_opacity=0) for _ in plan]).set_z_index(2.5)

    def step(old, new):
        def at(dots, progress):
            t = T * progress
            for dot, (path, start, end, opacity) in zip(dots, plan):
                dot.set_fill(opacity=0)
                if start <= t <= end and progress < 1:
                    x = smooth((t - start) / (end - start))
                    dot.move_to(path.point_from_proportion(x))
                    dot.set_fill(opacity=opacity * min(1.0, 6 * min(x, 1 - x) + 0.15))
            a = smooth(np.clip((t - 0.585) / 0.2025, 0, 1))
            paint(net.nodes, (1 - a) * old + a * new)

        return at

    return dots, step
