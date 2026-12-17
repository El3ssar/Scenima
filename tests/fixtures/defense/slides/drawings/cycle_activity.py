"""Activity of the hand-made network without input: every value of every node as a cross in its column, and two nodes
(i core, j driven) over time.

The activity is synthetic and quasi-periodic. Core node k: tanh(sin(W1 (t - k)) + 0.9 sin(W2 (t - k) + 0.9)), the signal
one step later at each node of the ring. Driven node: low-pass of its parent one step earlier, through tanh with its own
gain. Quiescent nodes: exactly 0."""

from types import SimpleNamespace

from deck.manim.base import (
    INK,
    MUTED,
    TEXT,
    Axes2D,
    DashedLine,
    Line,
    P,
    RoundedRectangle,
    U,
    VGroup,
    VMobject,
    np,
    place,
    tex,
)
from slides.drawings.cycle_network import CORE, PARENT, QUIESCENT, ROLES

# node index 0, 1, ...: roles mixed, as in the thesis figure
ORDER = "d1a c1 qa d2a c4 c5 qe d0a qf c2 d3a d2c qb c6 d2b qc qg d4a c0 d4b qd c3 d0b d2d".split()
EXAMPLES = {"c2": "i", "d4a": "j"}

W1 = 2 * np.pi / 7.3
W2 = W1 * (1 + 1 / (2 * (1 + 5**0.5)))  # beating
GAIN = {
    "d0a": 1.6,
    "d0b": 1.2,
    "d2a": 1.1,
    "d2b": 1.3,
    "d2c": 2.6,
    "d2d": 0.9,
    "d3a": 0.8,
    "d4a": 1.9,
    "d4b": 1.1,
    "d1a": 1.4,
}
LOW_PASS = 0.45  # per step
DT = 0.125
STEP = round(1 / DT)  # grid points per step
BURN_IN, WINDOW, SAMPLES = 40, 100, 60  # steps

ARM = 5.5  # half arm of a cross


def _activity():
    """node -> its values in the window, every DT"""
    t = np.arange(0.0, BURN_IN + WINDOW + DT / 2, DT)
    x = {v: np.tanh(np.sin(W1 * (t - k)) + 0.9 * np.sin(W2 * (t - k) + 0.9)) for k, v in enumerate(CORE)}
    a = 1 - (1 - LOW_PASS) ** DT
    for v, parent in PARENT.items():
        u = np.concatenate([np.zeros(STEP), x[parent][:-STEP]])
        y = np.zeros_like(t)
        for n in range(1, len(t)):
            y[n] = y[n - 1] + a * (u[n] - y[n - 1])
        x[v] = np.tanh(GAIN[v] * y)
    for v in QUIESCENT:
        x[v] = np.zeros_like(t)
    return {v: values[BURN_IN * STEP :] for v, values in x.items()}


def _crosses(x, ys):
    m = VMobject()
    for y in ys:
        for slope in (1, -1):
            m.start_new_path(P(x - ARM, y - slope * ARM))
            m.add_line_to(P(x + ARM, y + slope * ARM))
    return m.set_stroke(INK, 1.9).set_fill(opacity=0).set_z_index(2)


def _trace(values, x, y, width, unit):
    n = len(values)
    points = [P(x + width * k / (n - 1), y - unit * v) for k, v in enumerate(values)]
    return VMobject().set_points_as_corners(points).set_stroke(INK, 2.6).set_fill(opacity=0).set_z_index(2)


def _trace_axes(letter, x, y, width, unit):
    x0, x1, top, bottom = x - 10, x + width, y - unit - 8, y + unit + 8
    return VGroup(
        Line(P(x0, top), P(x0, bottom), stroke_color=MUTED, stroke_width=2.0),
        Line(P(x0, bottom), P(x1, bottom), stroke_color=MUTED, stroke_width=2.0),
        DashedLine(P(x, y), P(x1, y), dash_length=U(6), stroke_color="#D5D9E0", stroke_width=1.4).set_z_index(1),
        place(tex(rf"x_{letter}(t)", em=28, color=TEXT), x0, top - 10, "bottom"),
        place(tex("t", em=26, color=TEXT), x1 + 14, bottom, "left"),
    )


def cycle_activity(
    at=(240, 320), size=(760, 520), traces_at=((1180, 440), (1180, 742)), traces_width=600, traces_unit=92
):
    """at, size: top left corner, width and height of the plot with the crosses. traces_at: where each of the two time
    series starts (left, middle), traces_unit: the height of a value of 1, in px."""
    x = _activity()
    _, top, _, h = *at, *size
    ax = Axes2D(
        (*at, *size),
        (-0.8, len(ORDER) - 0.2),
        (-1.12, 1.12),
        yticks=(-1, 0, 1),
        ytick_labels=["-1", "0", "1"],
        xlabel=r"$\text{node index}\ i$",
        ylabel="$x_i(t)$",
        em=24,
    )
    column_x = {v: ax.px(k, 0)[0] for k, v in enumerate(ORDER)}
    columns = {}
    for v in ORDER:
        values = np.unique(np.round(x[v][::STEP][:SAMPLES], 4))
        columns[v] = _crosses(column_x[v], [ax.px(0, value)[1] for value in values])

    bands, letters, traces, trace_axes = VGroup(), {}, {}, VGroup()
    for (v, letter), place_at in zip(EXAMPLES.items(), traces_at):
        band = RoundedRectangle(
            corner_radius=U(8), width=U(22), height=U(h + 8), fill_color="#E6E9EE", fill_opacity=1, stroke_width=0
        )
        bands.add(band.move_to(P(column_x[v], top + h / 2)))
        letters[v] = place(tex(letter, em=28, color=TEXT), column_x[v], top + h + 12, "top")
        traces[v] = _trace(x[v], *place_at, traces_width, traces_unit)
        trace_axes.add(_trace_axes(letter, *place_at, traces_width, traces_unit))

    axes = VGroup(ax.mob, trace_axes)
    examples = VGroup(bands, *letters.values(), *traces.values())
    by_role = {
        role: VGroup(*[d[v] for d in (columns, traces, letters) for v in members if v in d])
        for role, members in ROLES.items()
    }
    return SimpleNamespace(
        axes=axes,
        columns=list(columns.values()),
        examples=examples,
        by_role=by_role,
        all=VGroup(bands, *letters.values(), axes, *columns.values(), *traces.values()),
    )
