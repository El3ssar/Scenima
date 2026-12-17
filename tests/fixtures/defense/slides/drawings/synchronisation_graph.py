"""Distance between two copies of one reservoir at rho = 1.1, mean over 20 initial states, for several input scalings
(data/p4_saturation.json), drawn up to the time t."""

from types import SimpleNamespace

from sections.part1_transients.figures.common import *
from slides.style import SLATE

HORIZON, D_MIN, D_MAX = 400, 1e-9, 1e5
EPS = 1e-7
SCALINGS = [1.0, 0.75, 0.5, 0.25]
COLORS = {1.0: GREEN_DARK, 0.75: "#23877A", 0.5: "#45B1A2", 0.25: GREEN_LIGHT}
TEXT_COLORS = {1.0: GREEN_DARK, 0.75: "#1E7A6E", 0.5: "#2E897D", 0.25: "#3E8F83"}
DASH, GAP = U(12), U(7)


def results():
    return json.loads((DATA / "p4_saturation.json").read_text())


def _cut(d, lowest):
    """t and d until d leaves [lowest, D_MAX]; the last point is on that limit (0 counts as below)."""
    t = np.arange(len(d))
    outside = np.flatnonzero((d < lowest) | (d > D_MAX))
    if not len(outside):
        return t, d
    n = outside[0]
    limit = D_MAX if d[n] > D_MAX else lowest
    f = np.log(limit / d[n - 1]) / np.log(d[n] / d[n - 1]) if d[n] > 0 else 1.0
    return np.r_[t[:n], t[n - 1] + f], np.r_[d[:n], limit]


def _set_dashes(m, points):
    """Dashes of fixed length from the start of the polyline."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    m.clear_points()
    for a in np.arange(0, s[-1], DASH + GAP):
        b = min(a + DASH, s[-1])
        if b - a > 1e-6:
            at = np.linspace(a, b, 6)
            dash = np.column_stack([np.interp(at, s, points[:, j]) for j in range(3)])
            m.start_new_path(dash[0])
            for p in dash[1:]:
                m.add_line_to(p)
    if not m.has_points():
        m.set_points_as_corners([points[0], points[0]])


def _running_curve(t, times, points, color, width, dashed=False):
    """The polyline up to the value t."""
    m = VMobject().set_stroke(color, width).set_fill(opacity=0).set_z_index(2)

    def update(m):
        now = min(t.get_value(), times[-1])
        n = max(np.searchsorted(times, now, side="right"), 1)
        end = [np.interp(now, times, points[:, j]) for j in range(3)]
        drawn = np.vstack([points[:n], end])
        if dashed:
            _set_dashes(m, drawn)
        else:
            m.set_points_as_corners(drawn)

    update(m)
    return m.add_updater(update)


def synchronisation_graph(t, at=(1010, 215), size=(720, 380)):
    """at: top left corner of the axes, size: their width and height."""
    left, top, right, bottom = at[0], at[1], at[0] + size[0], at[1] + size[1]
    ax = Axes2D(
        (*at, *size),
        (0, HORIZON),
        (D_MIN, D_MAX),
        ylog=True,
        xticks=[0, 100, 200, 300, 400],
        yticks=[1e-8, 1e-4, 1, 1e4],
        ytick_labels=[r"$10^{-8}$", r"$10^{-4}$", "$1$", r"$10^{4}$"],
        em=24,
    )
    data = results()

    def curve(key, color, width=3.4, lowest=D_MIN, dashed=False):
        times, d = _cut(np.array(data["curves"][key]), lowest)
        points = np.array([ax.p(*x) for x in zip(times, d)])
        end = SimpleNamespace(x=ax.px(times[-1], None)[0], y=ax.px(None, d[-1])[1])
        return _running_curve(t, times, points, color, width, dashed), end

    linear, linear_end = curve("lin", SLATE, 3.0, dashed=True)
    zero, zero_end = curve("zero", ORANGE)
    driven = [curve(f"a{a:g}", COLORS[a], lowest=EPS) for a in SCALINGS]
    eps_y = ax.px(None, EPS)[1]
    eps_line = DashedLine(
        P(left, eps_y), P(right, eps_y), dash_length=U(9), stroke_color=MUTED, stroke_width=1.8
    )
    return SimpleNamespace(
        axes=VGroup(ax.mob, eps_line),
        left=left,
        top=top,
        right=right,
        bottom=bottom,
        eps_y=eps_y,
        y=lambda d: ax.px(None, d)[1],
        curves=[linear, zero, *[c for c, _ in driven]],
        linear_end=linear_end,
        zero_end=zero_end,
        driven_ends=[end for _, end in driven],
        colors=list(TEXT_COLORS.values()),
        D0=data["D0"],
    )
