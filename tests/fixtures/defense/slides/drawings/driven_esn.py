"""Small echo state network driven by a periodic input (one step per frame): graph and weights of deck.manim.esn, u(t)
into three nodes on the left, readout from five on the right. 8 s loop, after its transient."""

from functools import cache

from deck.manim import esn as E
from deck.manim.base import *
from deck.stage import redrawn

FPS, N_FRAMES, N_PERIODS = 30, 240, 40
LEAK = 0.1
SCALE = 0.62
NODE_R = 17.0


@cache
def _levels():
    """Shade |x| of the nodes in every frame of the last period."""
    th = 2 * np.pi * np.arange(N_FRAMES) / N_FRAMES
    u = np.column_stack(
        [
            np.sin(3 * th) + 0.6 * np.sin(7 * th + 1.0),
            np.sin(4 * th + 2.1) + 0.5 * np.cos(9 * th),
            np.cos(5 * th + 0.7) + 0.5 * np.sin(11 * th + 0.3),
        ]
    )
    x, states = np.zeros(E.N), np.zeros((N_FRAMES, E.N))
    for _ in range(N_PERIODS):
        for n in range(N_FRAMES):
            x = (1 - LEAK) * x + LEAK * np.tanh(E.WIN @ u[n] + E.WMAT @ x)
            states[n] = x
    return np.minimum(np.abs(states) / np.percentile(np.abs(states), 97), 1.0)


def driven_esn(clock, at, size=1):
    """clock: the running time (s); at: centre of the panel (slide px); size: scale around it."""
    centre = np.array([at[0] - 25.0, at[1]])
    nodes = centre + SCALE * (E.NODES - E.BLOB_C)
    u_end, y_node = np.array([at[0] - 212.0, at[1]]), np.array([at[0] + 216.0, at[1]])
    radius = E.R_RES * SCALE + 1.5
    levels = _levels()

    def small(m):
        m.scale(SCALE, about_point=P(*E.BLOB_C)).shift(P(*centre) - P(*E.BLOB_C))
        for x in m.get_family():
            if x.get_stroke_width() > 0:
                x.set_stroke(width=x.get_stroke_width() * 0.85)
        return m

    def sized(m):
        return m if size == 1 else m.scale(size, about_point=P(*at))

    def driven_nodes():
        k = int(round(clock.get_value() * FPS)) % N_FRAMES
        return sized(small(VGroup(*[E.res_node(i, a) for i, a in enumerate(levels[k])]))).set_z_index(22)

    def edge(p, q, r_p, r_q, **style):
        p, q = E.shrink_ends(p, q, r_p, r_q)
        return Line(P(*p), P(*q), stroke_width=1.6, **style)

    leftmost, rightmost = np.argsort(nodes[:, 0])[:3], np.argsort(-nodes[:, 0])[:5]
    blob, recurrent = small(VGroup(E.blob(), VGroup(*[E.rec_edge(j, i) for j, i in E.EDGES])))
    inputs = VGroup(*[edge(u_end, nodes[i], 0, radius, stroke_color=INK, stroke_opacity=0.5) for i in leftmost])
    readout = VGroup(
        *[edge(nodes[i], y_node, radius, NODE_R, stroke_color=ORANGE, stroke_opacity=0.85) for i in rightmost]
    )
    output = Circle(radius=U(NODE_R), fill_color=WHITE, fill_opacity=1, stroke_color=ORANGE, stroke_width=3.0)
    output.move_to(P(*y_node))
    sized(VGroup(blob, recurrent, inputs, readout, output))
    return VGroup(
        blob.set_z_index(20),
        recurrent.set_z_index(21),
        inputs.set_z_index(23),
        readout.set_z_index(21),
        output.set_z_index(24),
        redrawn(driven_nodes),
    )
