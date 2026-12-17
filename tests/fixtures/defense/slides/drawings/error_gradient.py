"""The reference error e_t = sigma(a (t - t0)) on a log axis and, under it, the gradients of VPT and EFH with respect
to it."""

from types import SimpleNamespace

from scipy.interpolate import PchipInterpolator

from sections.part3_efh.figures.common import *


def _bump():
    """-dEFH/de_t on the fine grid, where it is visibly not zero (from 1 % of the peak on the left to 0.1 % on the
    right), and its largest step value."""
    gate = expit((TAU - E) / DELTA)
    survival = np.cumprod(gate)
    grad = (1 - gate) / DELTA * np.cumsum(survival[::-1])[::-1]  # thesis eq. efh_grad_em
    fine = PchipInterpolator(XC, grad)(TF)
    peak = int(np.argmax(fine))
    start = int(np.argmax(fine > 0.01 * grad.max()))
    end = peak + int(np.argmax(fine[peak:] < 0.001 * grad.max())) + 1
    return TF[start:end], fine[start:end], grad.max()


def error_gradient(at=(900, 230), width=860, error_height=260, gap=100, gradient_height=250):
    """at: top left corner of the error panel; gap: from its bottom to the gradient panel."""
    left, top, width = float(at[0]), float(at[1]), float(width)
    e_box = (left, top, width, float(error_height))
    g_box = (left, float(top + error_height + gap), width, float(gradient_height))
    t, grad, top = _bump()
    ax_e = Axes2D(
        e_box,
        (0, 100),
        E_REF_LIM,
        ylog=True,
        xticks=(0, 50, 100),
        xtick_labels=["", "", ""],
        yticks=E_REF_TICKS,
        ytick_labels=E_REF_LABELS,
        em=EM_AX,
    )
    ax_g = Axes2D(g_box, (0, 100), (-0.12 * 1.18 * top, 1.18 * top), xticks=(0, 50, 100), yticks=(0,), em=EM_AX)
    crossing = T0 + np.log(TAU / (1 - TAU)) / A_ + 0.5
    peak = int(np.argmax(grad))
    zero_x, zero_y = ax_g.px(100, 0)
    peak_x, peak_y = ax_g.px(t[peak], grad[peak])
    return SimpleNamespace(
        axes=VGroup(ax_e.mob, ax_g.mob),
        tau_line=hline(ax_e, TAU).set_z_index(2),
        error=ax_e.curve(TF, efine(TF), color=ERR, width=3.4).set_z_index(4),
        zero=Line(ax_g.p(0, 0), ax_g.p(100, 0), stroke_color=VPT_C, stroke_width=3.2).set_z_index(4),
        bump=ax_g.curve(t, grad, color=PLUM, width=3.6).set_z_index(5),
        area=Polygon(
            ax_g.p(t[0], 0),
            *[ax_g.p(a, b) for a, b in zip(t, grad)],
            ax_g.p(t[-1], 0),
            stroke_width=0,
            fill_color=PLUM,
            fill_opacity=0.16,
        ).set_z_index(3),
        crossing=DashedLine(
            ax_e.p(crossing, TAU),
            ax_g.p(crossing, 0),
            dash_length=U(8),
            dashed_ratio=0.5,
            stroke_color=MUTED,
            stroke_width=1.8,
        ).set_z_index(2),
        # where the labels go
        error_at=(left - 14, e_box[1] - 10),
        time_at=(left + width + 16, g_box[1] + g_box[3]),
        tau_at=(left + width + 12, ax_e.px(100, TAU)[1]),
        zero_label_at=(zero_x - 4, zero_y - 14),
        bump_label_at=(peak_x + 34, peak_y + 6),
    )
