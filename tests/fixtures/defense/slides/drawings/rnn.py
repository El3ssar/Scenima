"""Recurrent network: folded, unrolled over five time steps, and folded again with fixed (grey) weights."""

from types import SimpleNamespace

from deck.manim import esn as E
from deck.manim.base import *

R_FOLDED, R_STATE, R_IO = 58.0, 50.0, 20.0
LOSS_S = 58.0
WIDTH = 3.0


def tip_at(end, direction, size, color):
    d = direction / np.linalg.norm(direction)
    n = np.array([-d[1], d[0], 0.0])
    base = end - d * size
    return Polygon(
        end, base + n * 0.42 * size, base - n * 0.42 * size, fill_color=color, fill_opacity=1, stroke_width=0
    )


def _arrow(p, q, color=INK, width=WIDTH, tip=16.0):
    a, b = P(*p), P(*q)
    d = b - a
    line = Line(a, b - d / np.linalg.norm(d) * U(tip) * 0.8, stroke_color=color, stroke_width=width)
    return VGroup(line, tip_at(b, d, U(tip), color)).set_z_index(1)


def arc_arrow(p, q, angle, color=INK, width=WIDTH, tip=16.0, opacity=1.0):
    b = P(*q)
    arc = ArcBetweenPoints(P(*p), b, angle=angle)
    cut = max(0.0, 1 - 0.8 * U(tip) / arc.get_arc_length())
    direction = arc.point_from_proportion(1.0) - arc.point_from_proportion(0.985)
    line = VMobject().pointwise_become_partial(arc, 0, cut).set_stroke(color, width, opacity)
    return VGroup(line, tip_at(b, direction, U(tip), color).set_fill(color, opacity)).set_z_index(1)


def on_circle(x, r, deg, y):
    """Point of the circle of radius r around the state at (x, y)."""
    t = np.deg2rad(deg)
    return np.array([x + r * np.cos(t), y - r * np.sin(t)])


def _state(x, y, r):
    # same start point, orientation and number of points as the blob of the ESN, into which it inflates
    th = np.linspace(0, 2 * np.pi, 240, endpoint=False)
    pts = np.column_stack([x + r * np.cos(th), y + r * np.sin(th)])
    m = VMobject(fill_color=E.BLOB_FILL, fill_opacity=1, stroke_color=E.BLOB_LINE, stroke_width=2.6)
    return m.set_points_smoothly([P(*q) for q in np.vstack([pts, pts[:1]])]).set_z_index(3)


def _node(x, y, color):
    m = Circle(radius=U(R_IO), fill_color=color, fill_opacity=1, stroke_color=WHITE, stroke_width=2.5)
    return m.move_to(P(x, y)).set_z_index(3)


def _column(x, r, at):
    """Input, state and output above each other, with their arrows."""
    return SimpleNamespace(
        state=_state(x, at.state_y, r),
        input=_node(x, at.in_y, INK),
        output=_node(x, at.out_y, ORANGE),
        arrow_in=_arrow((x, at.in_y - R_IO - 4), (x, at.state_y + r + 4)),
        arrow_out=_arrow((x, at.state_y - r - 4), (x, at.out_y + R_IO + 4)),
    )


def _folded(at):
    net = _column(at.folded_x, R_FOLDED, at)
    ends = [on_circle(at.folded_x, R_FOLDED + 4, deg, at.state_y) for deg in (32, -32)]
    net.loop = arc_arrow(*ends, angle=-4.5)
    return net


def _unrolled(at):
    columns = [_column(x, R_STATE, at) for x in at.step_x]
    net = SimpleNamespace(**{k: [getattr(c, k) for c in columns] for k in vars(columns[0])})
    gap, dots = R_STATE + 4, 48
    ends = [
        (at.step_x[0] + gap, at.step_x[1] - gap),
        (at.step_x[1] + gap, at.step_x[2] - gap),
        (at.step_x[2] + gap, at.dots_x - dots),
        (at.dots_x + dots, at.step_x[3] - gap),
        (at.step_x[3] + gap, at.step_x[4] - gap),
    ]
    net.chain_x = [(a + b) / 2 for a, b in ends]  # middles of the arrows
    net.chain = [_arrow((a, at.state_y), (b, at.state_y)) for a, b in ends]
    net.time = _arrow((at.step_x[0] - 45, at.time_y), (at.step_x[4] + 60, at.time_y), color=CITE, width=2.0, tip=13.0)
    above_outputs = at.out_y - 46 - 22
    net.to_loss = [
        Line(P(x, above_outputs), P(x, at.loss[1]), stroke_color=INK, stroke_width=2.0).set_z_index(1) for x in at.step_x
    ]
    net.to_loss.append(_arrow((at.step_x[0] - 1, at.loss[1]), (at.loss[0] - LOSS_S / 2 - 4, at.loss[1]), width=2.0, tip=14.0))
    net.loss_box = RoundedRectangle(
        width=U(LOSS_S),
        height=U(LOSS_S),
        corner_radius=U(9),
        stroke_color=INK,
        stroke_width=2.6,
        fill_color=WHITE,
        fill_opacity=1,
    ).move_to(P(at.loss[0], at.loss[1]))
    return net


def recolored(arrow, color, width=None):
    """Copy of an arrow in another colour."""
    m = arrow.copy()
    m[0].set_stroke(color, width)
    m[1].set_fill(color)
    return m


def _refolded(at):
    """Fixed weights in grey, trained readout in orange."""
    net = _folded(at)
    net.state.set_z_index(0)
    net.loop = recolored(net.loop, E.EDGE_REC)
    net.arrow_in = recolored(net.arrow_in, E.EDGE_IN)
    net.arrow_out = recolored(net.arrow_out, ORANGE, WIDTH + 0.6)
    return net


def _pulse(folded):
    """A signal that goes into the state, twice round the loop and out and the function that places it."""
    m = Dot(radius=U(7), color=INTRO, fill_opacity=0).set_z_index(4)
    legs = [
        (folded.arrow_in[0], 0.0, 0.18),
        (folded.loop[0], 0.30, 0.55),
        (folded.loop[0], 0.58, 0.83),
        (folded.arrow_out[0], 0.88, 1.0),
    ]

    def run(m, progress):
        m.set_fill(opacity=0)
        for path, start, end in legs:
            if start <= progress <= end and progress < 1:
                s = (progress - start) / (end - start)
                m.move_to(path.point_from_proportion(smooth(s)))
                m.set_fill(INTRO, opacity=min(1.0, 8 * min(s, 1 - s) + 0.2))
        glow = sum(np.exp(-(((progress - c) / 0.05) ** 2)) for c in (0.24, 0.565))
        folded.state.set_fill(interpolate_color(ManimColor(E.BLOB_FILL), ManimColor(PALE), min(1, glow)))

    return m, run


def rnn(
    folded_x=960,
    step_x=(330, 540, 750, 1110, 1320),
    dots_x=930,
    out_y=330,
    state_y=512,
    in_y=690,
    time_y=790,
    loss_at=(1530, 228),
):
    """folded_x: of the folded network; step_x: of the time steps t, t+1, t+2, t+T-1, t+T, dots_x: of the gap between
    the last two and the rest; out_y, state_y, in_y: heights of outputs, states and inputs; time_y: of the time arrow."""
    at = SimpleNamespace(
        folded_x=folded_x,
        step_x=step_x,
        dots_x=dots_x,
        out_y=out_y,
        state_y=state_y,
        in_y=in_y,
        time_y=time_y,
        loss=loss_at,
    )
    folded, unrolled = _folded(at), _unrolled(at)
    pulse, run_pulse = _pulse(folded)
    return SimpleNamespace(
        at=at,
        folded=folded,
        unrolled=unrolled,
        refolded=_refolded(at),
        pulse=pulse,
        run_pulse=run_pulse,
        fixed_chain=[recolored(a, E.EDGE_REC) for a in unrolled.chain],
        fixed_in=[recolored(a, E.EDGE_IN) for a in unrolled.arrow_in],
    )
