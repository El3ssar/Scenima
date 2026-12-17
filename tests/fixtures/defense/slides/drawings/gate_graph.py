"""The small graph of the gate slide: indicator step and sigmoid against the error (illustrative)."""

from types import SimpleNamespace

from sections.part3_efh.figures.common import *


def gate_graph(at=(1090, 425), width=520, height=290):
    """at: top left corner of the axes."""
    box = (float(at[0]), float(at[1]), float(width), float(height))
    ax = Axes2D(box, (0, 2), (-0.14, 1.14), xticks=(1.0,), xtick_labels=[""], yticks=(0, 1), em=EM_AX + 2)
    e_x, e_y = ax.px(2, -0.14)
    tau_line = DashedLine(
        ax.p(1.0, -0.14), ax.p(1.0, 1.14), dash_length=U(9), dashed_ratio=0.55, stroke_color=TAU_C, stroke_width=2.0
    ).set_z_index(1)
    ex = np.linspace(0, 2, 241)
    ex = np.sort(np.concatenate([ex, [1.0]]))  # tau twice: the step's riser
    hard = (ex < 1.0).astype(float)
    hard[int(np.searchsorted(ex, 1.0))] = 1.0
    step = ax.curve(ex, hard, color=VPT_C, width=4.0).set_z_index(3)
    sigmoid = ax.curve(ex, 1 / (1 + np.exp(-(1.0 - ex) / 0.1)), color=PLUM, width=4.4).set_z_index(4)
    step.align_data(sigmoid.copy())
    ghost = (
        VGroup(ax.curve([0, 1.0], [1, 1], color=VPT_C, width=3.0), ax.curve([1.0, 2], [0, 0], color=VPT_C, width=3.0))
        .set_stroke(opacity=0.3)
        .set_z_index(2)
    )
    return SimpleNamespace(
        axes=VGroup(ax.mob, tau_line),
        step=step,
        sigmoid=sigmoid,
        ghost=ghost,
        # where the labels go
        e_at=(e_x + 16, e_y),
        tau_at=(ax.px(1.0, 0)[0], box[1] + box[3] + 12),
        label_at=(box[0] - 6, box[1] - 30),
    )
