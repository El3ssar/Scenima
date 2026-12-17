"""Black box reservoir: the state (8 x 6 cells) of a leaky ESN driven by an illustrative input, a sum of sines; the
output is another such sum, no readout is trained."""

from types import SimpleNamespace

from deck.manim import esn as E
from deck.manim.base import *
from deck.stage import redrawn, value

# network and signals
N_STEPS, COLUMNS, ROWS = 10000, 8, 6
N = COLUMNS * ROWS
RHO, SIGMA, LEAK, SEED = 0.9, 0.6, 0.35, 3
# periods (steps), amplitudes, phases: incommensurate, so nothing repeats on screen
INPUT = ([173.0, 71.3, 41.9, 23.7], [1.0, 0.6, 0.35, 0.18], [0.3, 1.9, 4.1, 0.8])
OUTPUT = ([131.0, 57.7, 33.1, 19.3], [1.0, 0.55, 0.4, 0.2], [2.2, 0.4, 3.3, 5.0])

NODE_R = 18.0  # px


def _sines(periods, amplitudes, phases):
    n = np.arange(N_STEPS, dtype=float)
    v = sum(a * np.sin(2 * np.pi * n / T + f) for T, a, f in zip(periods, amplitudes, phases))
    return (v - v.mean()) / v.std()


def _simulate(u):
    rng = np.random.default_rng(SEED)
    W0 = rng.uniform(-1, 1, (N, N)) * (rng.random((N, N)) < 0.2)
    W = RHO * W0 / max(abs(np.linalg.eigvals(W0)))
    w_in = SIGMA * rng.uniform(-1, 1, N)
    bias = 0.2 * rng.uniform(-1, 1, N)
    X, x = np.zeros((len(u), N)), np.zeros(N)
    for k in range(len(u)):
        x = (1 - LEAK) * x + LEAK * np.tanh(w_in * u[k] + W @ x + bias)
        X[k] = x
    return X


def _at(series, step):
    """Linear interpolation between steps."""
    step = np.clip(step, 0, len(series) - 1.001)
    i = np.floor(step).astype(int)
    f = step - i
    return (1 - f) * series[i] + f * series[i + 1]


def black_box_reservoir(
    at=(960, 585),
    width=540,
    height=420,
    cell_size=44,
    cell_gap=14,
    input_from=150,
    node_x=1338,
    output_to=1800,
    amplitude=40,
    step_px=2.05,
    steps=(8900, 9172),
):
    """at, width, height: middle and size of the box; cell_size, cell_gap: of the cells inside; input_from, node_x,
    output_to: where the input starts, the readout node is and the output ends; amplitude: px of one standard deviation
    of the signals; step_px: px of one step on the strips; steps: first and last step shown.
    step: the running time, up to last_step; input_opacity, output_opacity: of the two strips."""
    middle_x, middle_y = at
    in_x0, in_x1, out_x0, out_x1 = input_from, middle_x - width / 2, node_x + NODE_R + 10, output_to

    def strip(xs, values, opacity, color):
        points = [P(x, middle_y - amplitude * v) for x, v in zip(xs, values)]
        m = VMobject(stroke_color=color, stroke_width=3.2, stroke_opacity=opacity).set_points_as_corners(points)
        return m, points

    def cell_xy(k):
        row, column = divmod(k, COLUMNS)
        return (
            middle_x + (column - (COLUMNS - 1) / 2) * (cell_size + cell_gap),
            middle_y + (row - (ROWS - 1) / 2) * (cell_size + cell_gap),
        )

    u, y = _sines(*INPUT), _sines(*OUTPUT)
    X = _simulate(u)
    full_shade = float(np.percentile(np.abs(X), 97))
    step, input_opacity, output_opacity = value(steps[0]), value(0), value(0)

    def shade(m, k):
        x = _at(X[:, k], step.get_value())
        m.set_fill(E.node_color(min(abs(x) / full_shade, 1.0)), 1)

    def cell(k):
        m = RoundedRectangle(
            corner_radius=U(7), width=U(cell_size), height=U(cell_size), stroke_color=WHITE, stroke_width=1.5, fill_opacity=1
        ).move_to(P(*cell_xy(k)))
        shade(m, k)
        return m.add_updater(lambda m: shade(m, k))

    def input_strip():
        opacity = input_opacity.get_value()
        xs = np.arange(in_x0, in_x1 + 0.1, 2.0)
        curve, points = strip(xs, _at(u, step.get_value() - (in_x1 - xs) / step_px), opacity, INK)
        head = Dot(points[-1], radius=U(6.5), fill_color=INK, fill_opacity=opacity, stroke_width=0)
        return VGroup(curve, head).set_z_index(4)

    def output_strip():
        opacity = output_opacity.get_value()
        xs = np.arange(out_x0, out_x1 + 0.1, 2.0)
        curve, points = strip(xs, _at(y, step.get_value() - (xs - out_x0) / step_px), opacity, ORANGE)
        start = P(node_x + NODE_R - 2, middle_y)
        link = Line(start, points[0], stroke_color=ORANGE, stroke_width=3.2, stroke_opacity=opacity)
        return VGroup(link, curve).set_z_index(4)

    box = RoundedRectangle(
        corner_radius=U(30),
        width=U(width),
        height=U(height),
        stroke_color=INK,
        stroke_width=3.4,
        fill_color=E.BLOB_FILL,
        fill_opacity=1,
    ).move_to(P(middle_x, middle_y))
    readout = VGroup(
        *[
            Line(
                P(middle_x + width / 2 + 2, cell_xy(row * COLUMNS)[1]),
                P(node_x - NODE_R - 1, middle_y),
                stroke_color=ORANGE,
                stroke_width=2.6,
                stroke_opacity=0.85,
            )
            for row in range(ROWS)
        ]
    )
    node = Circle(radius=U(NODE_R), fill_color=ORANGE, fill_opacity=1, stroke_color=WHITE, stroke_width=2.5)
    return SimpleNamespace(
        step=step,
        last_step=steps[1],
        input_opacity=input_opacity,
        output_opacity=output_opacity,
        input=redrawn(input_strip),
        output=redrawn(output_strip),
        box=box.set_z_index(1),
        cells=VGroup(*[cell(k) for k in range(N)]).set_z_index(2),
        readout=readout.set_z_index(3),
        node=node.move_to(P(node_x, middle_y)).set_z_index(5),
    )
