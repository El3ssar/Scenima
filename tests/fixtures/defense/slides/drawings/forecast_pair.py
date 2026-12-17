"""Two forecasts of the same Lorenz stretch (data/q1_pair.npz): x(t) of the first one over the truth, and the errors of
both on a log axis, with the first crossing of tau of each."""

from types import SimpleNamespace

from sections.part3_efh.figures.common import *

PAIR = DATA / "q1_pair.npz"
T_LIM, T_TICKS = (0.0, 12.14), (0, 4, 8, 12)


def _make_pair(start=37800, steps=670, beta0=1e-6, seed1=12, f1=9.5, seed2=3, f2=10.5):
    """Closed-loop forecasts of two reservoirs (seed, ridge f beta0) from the same test start."""
    from deck.lorenz_esn import train_esn

    ridge1, forecast1 = train_esn(seed=seed1, N=500, dt=DT)
    ridge2, forecast2 = train_esn(seed=seed2, N=500, dt=DT)
    e1, y1, y = forecast1(ridge1(beta0 * f1), start, steps, full=True)
    e2, y2, _ = forecast2(ridge2(beta0 * f2), start, steps, full=True)
    np.savez_compressed(
        PAIR,
        lt=np.arange(steps) * LSTEP,
        L=LSTEP,
        start=start,
        seed1=seed1,
        seed2=seed2,
        f1=f1,
        f2=f2,
        e1=e1,
        e2=e2,
        xhat1=y1[:, 0],
        xhat2=y2[:, 0],
        xtrue=y[:, 0],
    )


def _crossing(t, e):
    """Time at which e first rises above tau, interpolated in log e between the two samples."""
    k = int(np.argmax(e > TAU))
    a, b = np.log(e[k - 1]), np.log(e[k])
    return float(t[k - 1] + (np.log(TAU) - a) / (b - a) * (t[k] - t[k - 1]))


def _key(items, x_right, y):
    g, x = VGroup(), 0.0
    for name, color in items:
        t = place(txt(name, 22, TEXT), x + 40, y, "left")
        g.add(Line(P(x, y), P(x + 30, y), stroke_color=color, stroke_width=3.5), t)
        x = right_px(t) + 28
    return g.shift(RIGHT * (P(x_right, 0)[0] - g.get_right()[0]))


def _bracket(x0, x1, y, color):
    """From x0 to x1 at height y, with a tick of 16 px at each end."""
    ends = [((x0, y), (x1, y)), ((x0, y - 8), (x0, y + 8)), ((x1, y - 8), (x1, y + 8))]
    return VGroup(*[Line(P(*a), P(*b), stroke_color=color, stroke_width=3.0) for a, b in ends])


def forecast_pair(
    color1, color2, curve_color2, rows, at=(960, 238), width=820, x_height=160, gap=64, error_height=320, label_time=8.6
):
    """color1, color2: error of each forecast (curve_color2: its curve); rows: heights of the two VPT brackets.
    at: top left corner of the x panel, gap: from its bottom to the error panel (px); label_time: time (on the axis) at
    which the error curves are labelled."""
    left, top, width = float(at[0]), float(at[1]), float(width)
    x_box = (left, top, width, float(x_height))
    e_box = (left, float(top + x_height + gap), width, float(error_height))
    if not PAIR.exists():
        _make_pair()
    d = np.load(PAIR)
    t = d["lt"]

    ax_x = Axes2D(
        x_box,
        T_LIM,
        (-2.7, 2.7),
        xticks=T_TICKS,
        xtick_labels=[""] * 4,
        yticks=(-2, 0, 2),
        ytick_labels=["\u22122", "0", "2"],
        em=EM_AX,
    )
    ax_e = Axes2D(
        e_box,
        T_LIM,
        (1e-6, 4.0),
        ylog=True,
        xticks=T_TICKS,
        yticks=(1e-6, 1e-3, 1.0),
        ytick_labels=("$10^{-6}$", "$10^{-3}$", "$1$"),
        em=EM_AX,
    )
    bottom = e_box[1] + e_box[3]

    def forecast(e, color, curve_color, layer, above, row):
        crossing = _crossing(t, e)
        x, y = ax_e.px(crossing, TAU)
        near = e[np.abs(t - label_time) < 0.35]
        label_x, label_y = ax_e.px(label_time, near.max() if above else near.min())
        return SimpleNamespace(
            error=series(ax_e, t, e, curve_color, 3.2).set_z_index(layer),
            label_at=(label_x, label_y + (-20 if above else 20)),
            rmse=float(np.sqrt(np.mean(e**2))),
            vpt=int(np.argmax(e > TAU)) * LSTEP,
            dot=Dot(P(x, y), radius=U(7.5), color=color).set_z_index(8),
            drop=DashedLine(
                P(x, y), P(x, bottom), dash_length=U(8), dashed_ratio=0.5, stroke_color=color, stroke_width=2.0
            ).set_z_index(4),
            bracket=_bracket(left, x, row, color),
        )

    return SimpleNamespace(
        axes=VGroup(ax_x.mob, ax_e.mob),
        key=_key([("truth", TRUTH), ("forecast 1", FC)], left + width, x_box[1] - 30),
        time_at=(left + width / 2, bottom + 14 + EM_AX * 1.55),
        error_at=(left - 14, e_box[1] - 12),
        x_at=(left - 14, x_box[1] - 12),
        truth=series(ax_x, t, d["xtrue"], TRUTH, 6.4).set_z_index(3),
        forecast=series(ax_x, t, d["xhat1"], FC, 2.2).set_z_index(5),
        first=forecast(d["e1"], color1, color1, 5, False, rows[0]),
        second=forecast(d["e2"], color2, curve_color2, 4, True, rows[1]),
        tau_line=hline(ax_e, TAU).set_z_index(2),
        tau_y=ax_e.px(0, TAU)[1],
        left=left,
        right=left + width,
    )
