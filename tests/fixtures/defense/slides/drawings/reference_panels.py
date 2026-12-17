"""Error, gate, survival and accumulated horizon of the thesis reference error, on one time axis.

Everything in `live` follows the values: run(panels.gate, 1) traces the gate, run(panels.tau_sweep, 1) takes tau along
its path.
"""

from scipy.interpolate import PchipInterpolator

from deck.easing import smoothstep as edge_up
from deck.stage import value
from slides.drawings.efh_running import *

SOFT, HARD = 4.4, 2.8  # line widths
STEPS = np.arange(T)
DIP = (62.0, 86.0, 6.0)  # start, end, length of its edges
DIP_DECADES = 1.1


def _panel(x, y, w, h, ylim, yticks=(0, 1), xtick_labels=("", "", ""), **kw):
    return Axes2D(
        (x, y, w, h), (0, 100), ylim, xticks=(0, 50, 100), xtick_labels=xtick_labels, yticks=yticks, em=EM_AX, **kw
    )


def _dip_factor(x, dip):
    a, b, edge = DIP
    return 10.0 ** (-dip * DIP_DECADES * edge_up((x - a) / edge) * edge_up((b - x) / edge))


def _until(ts, ys, t):
    """The line (ts, ys) up to time t; repeated times are vertical pieces."""
    k = np.searchsorted(ts, t, side="right")
    if k == len(ts) or ts[k - 1] == t:
        return ts[:k], ys[:k]
    f = (t - ts[k - 1]) / (ts[k] - ts[k - 1])
    return np.append(ts[:k], t), np.append(ys[:k], ys[k - 1] + f * (ys[k] - ys[k - 1]))


def _steps(ok):
    """1 on the steps that are ok, 0 on the others; step t is the interval (t - 1, t]."""
    jumps = np.flatnonzero(np.diff(ok.astype(int))) + 1
    ts = np.concatenate([[0.0], np.repeat(jumps, 2), [T]])
    return ts, np.repeat(ok[np.concatenate([[0], jumps])].astype(float), 2)


def _smooth_survival(s):
    log_s = np.concatenate([[0.0], np.log(np.clip(s, 1e-300, None))])
    return np.exp(PchipInterpolator(np.concatenate([[0.0], XC]), log_s)(np.minimum(TF, XC[-1])))


def _on_path(path, u):
    """The point u (0 to 1) of a path travelled at constant speed on a log scale."""
    logs = np.log(np.asarray(path, float))
    length = np.concatenate([[0], np.cumsum(np.abs(np.diff(logs)))])
    return float(np.exp(np.interp(u * length[-1], length, logs)))


class ReferencePanels:
    def __init__(
        self,
        tau_path,
        delta_path,
        left=330,
        width=790,
        error=(195, 210),
        gate=(455, 110),
        survival=(615, 110),
        horizon=(775, 150),
        sliders_at=(1520, 471),
        sliders_step=54,
    ):
        """error, gate, survival, horizon: (top, height) of each panel; sliders_at: left end of the tau slider, the delta
        one is sliders_step px under it."""
        self.tau_path, self.delta_path = tau_path, delta_path
        self.left, self.right, self._width = float(left), float(left + width), float(width)
        self.slider_y = float(sliders_at[1]), float(sliders_at[1] + sliders_step)
        self._slider_shift = RIGHT * U(sliders_at[0] - READOUT_X)
        panel = lambda place, *a, **kw: _panel(self.left, float(place[0]), self._width, float(place[1]), *a, **kw)
        # where the axis labels go: middle of each panel, bottom of the last one
        middle = lambda place: place[0] + place[1] / 2
        self.error_y, self.gate_y, self.survival_y = middle(error), middle(gate), middle(survival)
        self.horizon_y, self.bottom = middle(horizon), horizon[0] + horizon[1]

        # what the block runs, all from 0 to 1
        self.hard_gate, self.gate, self.survival, self.horizon = value(0), value(0), value(0), value(0)  # traced
        self.band, self.gate_label, self.survival_label = value(0), value(0), value(0)  # shown
        self.readouts, self.sliders, self.tau_lit, self.delta_lit = value(0), value(0), value(0), value(0)
        self.tau_sweep, self.delta_sweep, self.dip = value(0), value(0), value(0)

        self._error = panel(error, E_REF_LIM, E_REF_TICKS, ylog=True, ytick_labels=E_REF_LABELS)
        self._gate = panel(gate, (0, 1.12))
        self._survival = panel(survival, (0, 1.12))
        self._horizon = panel(horizon, (0, 100), (0, 100), xtick_labels=None)
        self.error_axes, self.gate_axes = self._error.mob, self._gate.mob
        self.survival_axes, self.horizon_axes = self._survival.mob, self._horizon.mob

        self._tau_text = tex(r"\tau", r"+\delta\,\xi", em=30, color=PLUM)
        self._gate_text = tex(r"\mathbb{1}\{e_t<\tau\}", em=EM, color=VPT_C)
        self._survival_text = tex(r"\mathbb{1}\{t\le\mathrm{VPT}\}", em=EM, color=VPT_C)
        self._efh = Readout(r"\mathrm{EFH}", "88.8", PLUM)
        place(self._efh.form, self.right - 14, 0, "right")
        self._vpt = Readout(r"\mathrm{VPT}", "88", VPT_C).eq_at(self._efh.eq_x)
        self._tau, self._delta = parameter_readouts()

        self.error = self._error_curve(efine(TF)).set_z_index(5)
        self.error.add_updater(self._bend_error)
        self.tau_line = hline(self._error, TAU).set_z_index(2)
        self.tau_label = self._tau_label(TAU, 0)
        self.live = live(self._draw)

    def _error_curve(self, e):
        return series(self._error, TF, e, ERR, width=SOFT)

    def _bend_error(self, m):
        dip = self.dip.get_value()
        if dip > 0:
            m.set_points(self._error_curve(efine(TF) * _dip_factor(TF, dip)).points)

    def _tau_label(self, tau, band):
        m = place(self._tau_text.copy(), self.right + 12, self._error.px(0, tau)[1], "left")
        m[0].set_color(mix(TEXT, PLUM, band))
        m[1].set_opacity(band).shift(LEFT * U(8) * (1 - band))
        return m.set_z_index(6)

    def _draw(self):
        tau = _on_path(self.tau_path, self.tau_sweep.get_value())
        delta = _on_path(self.delta_path, self.delta_sweep.get_value())
        dip = self.dip.get_value()
        e = E * _dip_factor(XC, dip)
        s, vpt = survival_and_vpt(tau, delta, e)
        smooth_gate = expit((tau - efine(TF) * _dip_factor(TF, dip)) / delta)
        return [
            *self._tolerance(tau, delta, self.band.get_value()),
            *self._gate_panel(e < tau, smooth_gate, vpt),
            *self._survival_panel(_smooth_survival(s), vpt),
            *self._horizon_panel(s, vpt),
            *self._parameters(tau, delta, self.sliders.get_value()),
        ]

    def _tolerance(self, tau, delta, band):
        """The dashed tau line becomes the band of the uncertain tolerance, tau +- 3 delta."""
        ax, out = self._error, []
        across = lambda y, color, width, z: Line(
            P(self.left, y), P(self.right, y), stroke_color=color, stroke_width=width, stroke_opacity=band
        ).set_z_index(z)
        if band < 1:
            out.append(hline(ax, tau).set_stroke(opacity=1 - band).set_z_index(2))
        if band > 0:
            y0 = ax.px(0, max(tau - 3 * delta, E_REF_LIM[0]))[1]
            y1 = ax.px(0, min(tau + 3 * delta, E_REF_LIM[1]))[1]
            slab = Rectangle(
                width=U(self._width), height=U(abs(y0 - y1)), stroke_width=0, fill_color=PLUM_PALE, fill_opacity=0.9 * band
            )
            out.append(slab.move_to(P(self.left + self._width / 2, (y0 + y1) / 2)).set_z_index(1))
            out += [across(y, PLUM_LIGHT, 1.3, 1.5) for y in (y0, y1)]
            out.append(across(ax.px(0, tau)[1], PLUM, 2.2, 2))
        return [*out, self._tau_label(tau, band)]

    def _soft(self, ax, ys, progress):
        return ax.curve(*_until(TF, ys, T * progress), color=PLUM, width=SOFT).set_z_index(3)

    def _hard(self, ax, ts, ys, progress):
        points = [ax.px(x, y) for x, y in zip(*_until(ts, ys, T * progress))]
        return dashed(points, VPT_C, HARD).set_z_index(2.5)

    def _hard_label(self, label, ax, vpt, opacity):
        m = place(label.copy(), ax.px(vpt, 0)[0] + 12, ax.y0 + 16, "left")
        return m.set_opacity(opacity).set_z_index(6)

    def _gate_panel(self, ok, smooth_gate, vpt):
        ax, hard, label, soft = self._gate, *self._now(self.hard_gate, self.gate_label, self.gate)
        out = []
        if hard > 0:
            out.append(self._hard(ax, *_steps(ok), hard))
        if label > 0:
            out.append(self._hard_label(self._gate_text, ax, vpt, label))
        if soft > 0:
            out.append(self._soft(ax, smooth_gate, soft))
        return out

    def _survival_panel(self, smooth_survival, vpt):
        ax, label, survival, horizon = self._survival, *self._now(self.survival_label, self.survival, self.horizon)
        out = []
        if label > 0:
            out.append(self._hard_label(self._survival_text, ax, vpt, label))
        if survival > 0:
            out.append(self._hard(ax, *_steps(STEPS < vpt), survival))
            out.append(self._soft(ax, smooth_survival, survival))
        if horizon > 0:
            ts, ys = _until(TF, smooth_survival, T * horizon)
            points = [ax.p(0, 0), *[ax.p(x, y) for x, y in zip(ts, ys)], ax.p(ts[-1], 0), ax.p(0, 0)]
            out.append(VMobject().set_points_as_corners(points).set_fill(PLUM_PALE, 0.75).set_stroke(width=0))
        return out

    def _horizon_panel(self, s, vpt):
        ax, horizon, readouts = self._horizon, *self._now(self.horizon, self.readouts)
        out = []
        if horizon > 0:
            ramp = np.interp(TF, np.arange(T + 1), np.concatenate([[0.0], np.cumsum(s)]))
            out.append(self._soft(ax, ramp, horizon))
            out.append(self._hard(ax, np.array([0.0, vpt, T]), np.array([0.0, vpt, vpt]), horizon))
        if readouts > 0:
            y_efh = min(ax.px(0, s.sum())[1] + 21, ax.y0 + ax.h - 22)
            out.append(self._efh(f"{s.sum():.1f}", y_efh, readouts))
            out.append(self._vpt(f"{vpt:d}", ax.px(0, vpt)[1] - 21, readouts))
        return out

    def _parameters(self, tau, delta, opacity):
        if opacity == 0:
            return []
        tau_lit, delta_lit = self._now(self.tau_lit, self.delta_lit)
        return [
            m.shift(self._slider_shift)
            for m in (
                *slider(self._tau, f"{tau:.2f}", tau, TAU_RANGE, self.slider_y[0], opacity, tau_lit),
                *slider(self._delta, f"{delta:.3f}", delta, DELTA_RANGE, self.slider_y[1], opacity, delta_lit),
            )
        ]

    def _now(self, *values):
        return [v.get_value() for v in values]
