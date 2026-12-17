"""The gate of the reference error against the error itself, with EFH, VPT and the delta slider following delta."""

from deck.stage import value
from slides.drawings.efh_running import *

X_AXIS = np.unique(np.concatenate([np.linspace(0, 2, 801), 1 + np.linspace(-0.06, 0.06, 601)]))  # e / tau


class GateLimit:
    def __init__(self, delta_end, at=(330, 250), width=750, height=610, slider_at=(1250, 592)):
        """at: top left corner of the axes; slider_at: left end of the delta slider."""
        self.delta_end = delta_end
        self.shown, self.lit, self.sharpen = value(0), value(0), value(0)  # what the block runs, all from 0 to 1

        x0, y0, w, _ = box = (float(at[0]), float(at[1]), float(width), float(height))
        ax = Axes2D(box, (0, 2.0), (-0.06, 1.12), xticks=(1.0,), xtick_labels=[r"$\tau$"], yticks=(0, 1), em=32)
        x_tau, y_one = ax.px(1, 1)
        step = dashed([ax.px(0, 1), ax.px(1, 1), ax.px(1, 0), ax.px(2, 0)], VPT_C, 3.2, period=16).set_z_index(2)
        step_label = place(tex(r"\mathbb{1}\{e<\tau\}", em=30, color=VPT_C), x_tau + 16, y_one - 2, "left")
        self.axes = VGroup(ax.mob, step, step_label.set_z_index(6))
        self.g_at, self.e_at = (x0 - 16, y0 - 14), (x0 + w + 18, ax.px(0, -0.06)[1])  # where the axis labels go

        self._ax = ax
        self._efh = Readout(r"\mathrm{EFH}", "88.8", PLUM, em=30).eq_at(x0 + w - 150)
        self._vpt = Readout(r"\mathrm{VPT}", "88", VPT_C, em=30).eq_at(x0 + w - 150)
        _, self._delta = parameter_readouts("0.0000")
        self._to_slider = P(*slider_at) - np.array([self._delta.form.get_left()[0], 0, 0])
        self.live = live(self._draw)

    def _draw(self):
        ax, shown = self._ax, self.shown.get_value()
        delta = DELTA * (self.delta_end / DELTA) ** self.sharpen.get_value()
        s, vpt = survival_and_vpt(TAU, delta)
        y = ax.px(0, 0.72)[1]
        gate = ax.curve(X_AXIS, expit((TAU - X_AXIS * TAU) / delta), color=PLUM, width=5.0)
        delta_slider = slider(self._delta, f"{delta:.4f}", delta, DELTA_RANGE, CY, shown, self.lit.get_value())
        return [
            gate.set_stroke(opacity=shown).set_z_index(3),
            self._efh(f"{s.sum():.1f}", y, shown),
            self._vpt(f"{vpt:d}", y + 62, shown),
            *VGroup(*delta_slider).shift(self._to_slider),
        ]
