"""D(t), the distance between two copies of one reservoir (N = 100, 200 links, rho = 0.5) driven by the same Ulam
input, on a log axis. x1(0) is random in [-1, 1], x2(0) = 0. Seed 0 is a typical reservoir: its T = 21 is the median
of the seeds 0..199."""

from types import SimpleNamespace

from deck import synchronisation as res
from sections.part1_transients.figures.common import *

T_AXIS = 40
LOWEST = 1e-14
N, RHO = 100, 0.5


def ulam_input():
    return res.ulam(400, seed=3)


def reservoir():
    return res.reservoir(N=N, n_links=200, rho=RHO, seed=0)


def _distance():
    W, W_in = reservoir()
    x1 = np.random.default_rng(1).uniform(-1, 1, N)
    return res.distance(W, W_in, ulam_input(), x1)


def up_to(t, values):
    """Samples 0, 1, 2 ... of the values up to time t, the last one interpolated."""
    k = int(np.floor(t))
    xs, ys = list(map(float, range(k + 1))), list(values[: k + 1])
    if t > k:
        xs.append(t)
        ys.append(values[k] + (t - k) * (values[k + 1] - values[k]))
    return xs, ys


def polyline(points, color, width):
    if len(points) < 2:
        points = [points[0], points[0] + RIGHT * 1e-4]
    return VMobject().set_points_as_corners(points).set_stroke(color, width).set_fill(opacity=0).set_z_index(3)


def distance_graph(at=(1215, 250), size=(545, 560)):
    """at: top left corner of the axes, size: their width and height."""
    D = _distance()
    T = int(res.first_below(D, res.EPS))
    log_d = np.log10(np.maximum(D, 1e-300))
    floor = np.log10(LOWEST)
    last = int(np.nonzero(log_d >= floor)[0][-1])
    t_end = last + (floor - log_d[last]) / (log_d[last + 1] - log_d[last])  # where the curve leaves the axis

    ax = Axes2D(
        (*at, *size),
        (0, T_AXIS),
        (LOWEST, 1e2),
        ylog=True,
        xticks=(0, 10, 20, 30, 40),
        yticks=(1e0, 1e-5, 1e-10),
        ytick_labels=("$10^{0}$", "$10^{-5}$", "$10^{-10}$"),
        em=24,
    )
    eps_line = DashedLine(
        ax.p(0, res.EPS),
        ax.p(T_AXIS, res.EPS),
        dash_length=U(10),
        dashed_ratio=0.55,
        stroke_color=TEXT,
        stroke_width=2.0,
    )

    def curve(t=T_AXIS):
        xs, ys = up_to(min(t, t_end, T_AXIS), log_d)
        return polyline([ax.p(x, 10**y) for x, y in zip(xs, ys)], GREEN, 4.0)

    def dashes(start, end, color):
        return DashedLine(
            start, end, dash_length=U(8), dashed_ratio=0.5, stroke_color=color, stroke_width=2.0
        ).set_z_index(4)

    def marker(t, d, color):
        """Dot at (t, d) and dashed line down to the time axis."""
        dot = Dot(ax.p(t, d), radius=U(7), color=color).set_z_index(5)
        return SimpleNamespace(dot=dot, drop=dashes(ax.p(t, d), ax.p(t, LOWEST), color))

    def envelope(d0, color):
        """The bound rho^t d0, and a dot at its start."""
        ts = np.linspace(0, T_AXIS, 240)
        bound = ax.curve(ts, d0 * RHO**ts, color, 2.6)
        return SimpleNamespace(
            dot=Dot(ax.p(0, d0), radius=U(6), color=color).set_z_index(5),
            curve=DashedVMobject(bound, num_dashes=60, dashed_ratio=0.55).set_z_index(2),
        )

    def data_bar(y, height=26):
        """Grey [0, T] and green [T, 40] under the axis, and the dashed line from the axis to it."""

        def piece(a, b, color):
            (xa, _), (xb, _) = ax.px(a, None), ax.px(b, None)
            return Rectangle(
                width=U(xb - xa), height=U(height), fill_color=color, fill_opacity=1, stroke_width=0
            ).move_to(P((xa + xb) / 2, y))

        x, bottom = ax.px(T, LOWEST)
        return SimpleNamespace(
            washout=piece(0, T, WASH_GREY),
            training=piece(T, T_AXIS, GREEN),
            drop=dashes(P(x, bottom), P(x, y - height / 2), GREEN_DARK),
        )

    return SimpleNamespace(
        axes=ax.mob,
        left=at[0],
        top=at[1],
        right=at[0] + size[0],
        bottom=at[1] + size[1],
        N=N,
        rho=RHO,
        eps=res.EPS,
        t_end=T_AXIS,
        eps_line=eps_line,
        T=T,
        at_T=marker(T, D[T], GREEN_DARK),
        x=lambda t: ax.px(t, None)[0],
        y=lambda d: ax.px(None, d)[1],
        curve=curve,
        marker=marker,
        envelope=envelope,
        data_bar=data_bar,
    )
