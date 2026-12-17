"""The four error profiles of the thesis (T = 100 steps): each error over its soft survival s_t, with its VPT and EFH.
Signals, EFH and VPT as in Document/fig/efh_validation_plots.py."""

from types import SimpleNamespace

from deck.stage import redrawn, value
from sections.part3_efh.figures.common import *

STEPS = np.arange(T)
ERRORS = [
    np.clip(0.005 * np.exp(0.08 * STEPS), 0, 1.0),
    np.clip(STEPS / 80.0, 0, 1.0),
    1.0 / (1.0 + np.exp(-0.2 * (STEPS - 50))),
    0.5 * (1.0 + np.tanh(2.0 * (STEPS - 40) / 5.0)),
]


def _traced(ax, e, splits):
    """The error curve in pieces: (curve, start, duration), as fractions of the whole trace."""
    ends = [0, *splits, T - 1]
    return [
        (series(ax, STEPS[a : b + 1], e[a : b + 1], ERR, 3.2).set_z_index(3), a / (T - 1), (b - a) / (T - 1))
        for a, b in zip(ends, ends[1:])
    ]


def _panel(e, corner, w, h, t, splits):
    """t: the survival is filled up to this value; splits: steps at which the error curve is cut in pieces."""
    x, y = corner
    survival = np.exp(np.cumsum(np.log(expit((TAU - e) / DELTA))))
    efh, vpt = float(survival.sum()), int(np.flatnonzero(e > TAU)[0])
    ax = Axes2D(
        (x, y, w, h),
        (0, 100),
        (0, 1.0),
        xticks=(0, 50, 100),
        yticks=(0, TAU, 1),
        ytick_labels=["0", r"$\tau$", "1"],
        em=EM_AX,
    )

    def area():
        u = max(t.get_value(), 1e-3)
        ts = np.append(STEPS[STEPS < u], u)
        top = [ax.p(a, b) for a, b in zip(ts, np.interp(ts, STEPS, survival))]
        return Polygon(
            ax.p(0, 0), *top, ax.p(u, 0), stroke_width=0, fill_color=PLUM_PALE, fill_opacity=0.8
        ).set_z_index(0)

    return SimpleNamespace(
        axes=VGroup(
            ax.mob, hline(ax, TAU).set_z_index(2), place(tex("t", em=26, color=TEXT), x + w + 14, y + h, "left")
        ),
        px=ax.px,
        error=_traced(ax, e, splits),
        area=redrawn(area),
        efh=efh,
        vpt=vpt,
        drop=DashedLine(
            ax.p(vpt, TAU), ax.p(vpt, 0), dash_length=U(7), dashed_ratio=0.5, stroke_color=VPT_C, stroke_width=2.6
        ).set_z_index(6),
        ring=Circle(radius=U(10), stroke_color=VPT_C, stroke_width=3.4).move_to(ax.p(vpt, TAU)).set_z_index(8),
        dot=Dot(ax.p(efh, 0), radius=U(8), color=PLUM).set_z_index(9),
        text_x=x + w + 50,
        top=y,
        bottom=y + h,
    )


def error_profiles(at=(200, 290), width=500, height=250, column_step=820, row_step=370):
    """at: top left corner of the first panel; width, height: of each panel; column_step, row_step: from one panel to
    the next."""
    corners = [(float(at[0] + i * column_step), float(at[1] + j * row_step)) for j in (0, 1) for i in (0, 1)]
    width, height = float(width), float(height)
    t = value(0)
    panels = [
        _panel(e, corner, width, height, t, splits)
        for e, corner, splits in zip(ERRORS, corners, [(), (), (60,), ()])
    ]
    assert [round(p.efh, 1) for p in panels] == [44.6, 14.6, 43.1, 38.8]  # thesis values
    assert [p.vpt for p in panels] == [47, 17, 44, 39]
    pieces = [piece for p in panels for piece in p.error]
    return SimpleNamespace(panels=panels, error_pieces=pieces, t=t, t_end=STEPS[-1])
