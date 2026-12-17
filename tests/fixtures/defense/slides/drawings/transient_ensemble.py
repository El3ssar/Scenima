"""Mean transient times of the 10^4 reservoirs of each spectral radius (data of thesis Fig. 2.5): exceedance curves and
spread. T_lin is the "linear estimate" column of thesis Table 2.1."""

import csv
from types import SimpleNamespace

from sections.part1_transients.figures.common import *

COLORS = {0.5: "#9ED8CD", 0.75: "#5DBBAC", 0.9: GREEN, 0.99: "#1F7F73"}
TEXT_COLORS = COLORS | {  # the light ones darkened to be legible
    0.5: interpolate_color(ManimColor(COLORS[0.5]), ManimColor(GREEN_DARK), 0.45),
    0.75: interpolate_color(ManimColor(COLORS[0.75]), ManimColor(GREEN_DARK), 0.25),
}
TICK = "#6B7385"
GRID = "#E3E6EB"

T_MIN, T_MAX = 10.0, 1.6e4

SPREAD_T = (10.0, 2500.0)


def linear_estimates():
    with open(DATA / "ccdf_rho_benchmarks.csv") as f:
        return {float(r["rho"]): float(r["table_value"]) for r in csv.DictReader(f)}


def _exceedance(rho):
    """t and the number of reservoirs with T >= t."""
    with open(DATA / "ccdf_rho.csv") as f:
        rows = [(float(r["t"]), float(r["count"])) for r in csv.DictReader(f) if float(r["value"]) == rho]
    return np.array(rows).T


def _curve(rho):
    """Exceedance counts from the left edge of the axes."""
    t, n = _exceedance(rho)
    n = np.round(n)
    t, n = t[n >= 1], n[n >= 1]
    before = n[t <= T_MIN]
    start = before[-1] if len(before) else n[0]
    return np.r_[T_MIN, t[t > T_MIN]], np.r_[start, n[t > T_MIN]]


def _spread(rho):
    """Min, 1st percentile, median, 99th percentile and max of the transient times, from the exceedance counts n(t):
    the first vertex (start of the axis) and the end artefact (count < 0.5) are dropped, log n is interpolated in log t
    at every integer t, and n(t) - n(t + 1) reservoirs have T = t; all have T >= first t - 1."""
    t, n = _exceedance(rho)
    keep = n >= 0.5
    t, n = np.round(t[keep][1:]), n[keep][1:]
    longest = int(t.max())
    times = np.arange(int(t.min()), longest + 2)
    count = np.where(times <= longest, 10 ** np.interp(np.log10(times), np.log10(t), np.log10(n)), 0.0)
    count = np.r_[1e4, count]
    times = np.r_[times[0] - 1, times[:-1]]
    having = count[:-1] - count[1:]
    cumulative = np.cumsum(having) / having.sum()
    p01, median, p99 = (int(times[np.searchsorted(cumulative, q)]) for q in (0.01, 0.5, 0.99))
    return SimpleNamespace(min=int(times[having > 0.5][0]), p01=p01, median=median, p99=p99, max=longest)


def exceedance_graph(at=(250, 238), size=(780, 532)):
    """at: top left corner of the axes, size: their width and height."""
    ax = Axes2D(
        (*at, *size),
        (T_MIN, T_MAX),
        (1.0, 1.25e4),
        xlog=True,
        ylog=True,
        xticks=[10, 100, 1000, 1e4],
        xtick_labels=["$10$", "$10^{2}$", "$10^{3}$", "$10^{4}$"],
        yticks=[1, 10, 100, 1000, 1e4],
        ytick_labels=["$1$", "$10$", "$10^{2}$", "$10^{3}$", "$10^{4}$"],
        em=24,
        grid_y=True,
    )
    top, bottom = at[1], at[1] + size[1]
    curves, ticks, tick_x = [], [], []
    for rho, t_lin in linear_estimates().items():
        x = ax.px(t_lin, None)[0]
        curves.append(ax.curve(*_curve(rho), color=COLORS[rho], width=3.4).set_z_index(3))
        ticks.append(
            DashedLine(
                P(x, bottom),
                P(x, top - 6),
                dash_length=U(9),
                dashed_ratio=0.55,
                stroke_color=COLORS[rho],
                stroke_width=2.0,
            ).set_z_index(2)
        )
        tick_x.append(x)
    return SimpleNamespace(
        axes=ax.mob,
        curves=curves,
        ticks=ticks,
        tick_x=tick_x,
        y=lambda n: ax.px(None, n)[1],
        left=at[0],
        top=top,
        right=at[0] + size[0],
        bottom=bottom,
    )


def _bar(a, b, y, color, width):
    return Line(P(a, y), P(b, y), stroke_color=color, stroke_width=width)


def _dot(x, y, color):
    return Dot(P(x, y), radius=U(8), color=WHITE).set_stroke(color, width=3.0)


def _tick(x, y, half):
    return Line(P(x, y - half), P(x, y + half), stroke_color=TICK, stroke_width=3.5)


def _band(a, b, y, height):
    return Rectangle(width=U(b - a), height=U(height), fill_color=WASH_GREY, fill_opacity=0.75, stroke_width=0).move_to(
        P((a + b) / 2, y)
    )


def _axis(_x, left, right, axis_y, first_row):
    g = VGroup(_bar(left - 10, right + 10, axis_y, MUTED, 2.0))

    def vertical(t, dy, color, width):
        return Line(P(_x(t), axis_y), P(_x(t), axis_y + dy), stroke_color=color, stroke_width=width)

    for t, words in (10, "10"), (100, "10^{2}"), (1000, "10^{3}"):
        g.add(vertical(t, 7, MUTED, 1.6))
        g.add(place(tex(words, em=24, color=MUTED), _x(t), axis_y + 14, "top"))
        g.add(vertical(t, first_row - 45 - axis_y, GRID, 1.2).set_z_index(-1))
    for t in (20, 30, 50, 200, 300, 500, 2000):
        g.add(vertical(t, 4, MUTED, 1.2))
    return g


def spread_graph(left=1215, width=525, first_row=330, row_gap=110, axis_y=770, key_at=(1135, 258), band_height=30):
    """One row per spectral radius, and the symbols of the key (the block puts them next to their texts). first_row,
    axis_y: heights (y) of the first row and of the axis; key_at: left end of the key."""
    right = left + width

    def _x(t):
        a, b = np.log10(SPREAD_T)
        return left + (np.log10(t) - a) / (b - a) * (right - left)

    t_lin = linear_estimates()
    rows = []
    for k, rho in enumerate(COLORS):
        y = first_row + k * row_gap
        s = _spread(rho)
        rows.append(
            SimpleNamespace(
                y=y,
                tick_x=_x(t_lin[rho]),
                thin=_bar(_x(s.min), _x(s.max), y, COLORS[rho], 2.2).set_z_index(2),
                thick=_bar(_x(s.p01), _x(s.p99), y, COLORS[rho], 11).set_z_index(3),
                median=_dot(_x(s.median), y, TEXT_COLORS[rho]).set_z_index(4),
                tick=_tick(_x(t_lin[rho]), y, 20).set_z_index(5),
                band=_band(_x(s.p99), _x(t_lin[rho]), y, band_height).set_z_index(1),
            )
        )
    x, y = key_at
    key = SimpleNamespace(
        thin=_bar(x, x + 30, y, MUTED, 2.2),
        thick=_bar(x, x + 30, y, MUTED, 11),
        median=_dot(x, y, MUTED),
        tick=_tick(x, y, 13),
        band=_band(x, x + 30, y, band_height * 0.75),
    )
    return SimpleNamespace(
        axis=_axis(_x, left, right, axis_y, first_row), rows=rows, key=key, left=left, middle=(left + right) / 2, bottom=axis_y
    )
