"""Exceedance curves over the spectral radius (data/ccdf_rho.csv, thesis Fig. 2.5), in log-log axes.

The curves are drawn as published: those of rho = 1.5 and 2.5 do not start at the counts of Table 2.1.
"""

from types import SimpleNamespace

import pandas as pd

from deck.manim.base import MUTED, Axes2D, Circle, DashedLine, P, U, np
from sections.part1_transients.figures.common import DATA

T_MIN, T_MAX = 10, 1.6e4
N_MAX = 1.25e4
CUT_OFF = 1e4
SLOWEST = 1630  # slowest reservoir at rho = 0.99: last point of its curve


def _counts(rhos):
    """rho -> (t, number of reservoirs with mean transient time >= t)"""
    table = pd.read_csv(DATA / "ccdf_rho.csv")
    out = {}
    for rho in rhos:
        g = table[(table["value"].astype(float) == rho) & (table["count"] >= 0.99)]  # without the drop to the floor
        out[rho] = g["t"].to_numpy(), g["count"].to_numpy()
    return out


def _from_t_min(t, n):
    n0 = float(10 ** np.interp(np.log10(T_MIN), np.log10(t), np.log10(n)))
    return np.concatenate([[T_MIN], t[t >= T_MIN]]), np.concatenate([[n0], n[t >= T_MIN]])


def _sweep(log_t, points, log_end):
    """f(curve, a): the curve up to a front that goes from T_MIN to the end of the longest curve, in log t."""

    def f(curve, a):
        x = log_t[0] + a * (log_end - log_t[0])
        k = int(np.searchsorted(log_t, x, side="right"))
        if a >= 1 or k >= len(log_t):
            curve.set_points_as_corners(points)
            return
        tip = points[k - 1] + (x - log_t[k - 1]) / max(log_t[k] - log_t[k - 1], 1e-12) * (points[k] - points[k - 1])
        if np.allclose(points[0], tip):
            curve.clear_points()
        else:
            curve.set_points_as_corners(np.vstack([points[:k], tip]))

    return f


def exceedance(colors, widths, at=(330, 215), size=(820, 650)):
    """colors, widths: by spectral radius. at: top left corner of the axes, size: their width and height."""
    counts = _counts(colors)
    ax = Axes2D(
        (*at, *size),
        (T_MIN, T_MAX),
        (1, N_MAX),
        xlog=True,
        ylog=True,
        xticks=[10, 100, 1000, 10000],
        xtick_labels=["$10$", "$10^{2}$", "$10^{3}$", "$10^{4}$"],
        yticks=[1, 10, 100, 1000, 10000],
        ytick_labels=["$1$", "$10$", "$10^{2}$", "$10^{3}$", "$10^{4}$"],
        xlabel="$t$",
        em=24,
        grid_y=True,
    )
    cut_off = DashedLine(
        ax.p(CUT_OFF, 1),
        ax.p(CUT_OFF, N_MAX),
        dash_length=U(9),
        dashed_ratio=0.55,
        stroke_color=MUTED,
        stroke_width=1.6,
    ).set_z_index(0.5)

    paths = {rho: _from_t_min(*counts[rho]) for rho in colors}
    log_end = max(np.log10(t[-1]) for t, _ in paths.values())
    curves, sweeps = [], []
    for k, (rho, (t, n)) in enumerate(paths.items()):
        curves.append(ax.curve(t, n, colors[rho], widths[rho]).set_z_index(2 + 0.1 * k))
        curves[-1].clear_points()
        sweeps.append(_sweep(np.log10(t), np.array([ax.p(x, y) for x, y in zip(t, n)]), log_end))

    def crossing(rho, count):
        """(x, y) px where the curve has fallen to `count`."""
        t, n = counts[rho]
        return ax.px(float(t[np.argmax(n <= count)]), count)

    slowest = ax.px(SLOWEST, 1)
    ring = Circle(radius=U(11), stroke_width=3.0).move_to(P(*slowest)).set_z_index(4)
    return SimpleNamespace(
        axes=ax.mob,
        cut_off=cut_off,
        curves=curves,
        sweeps=sweeps,
        crossing=crossing,
        slowest=slowest,
        ring=ring,
        left_side=(at[0], at[1] + size[1] / 2),
    )
