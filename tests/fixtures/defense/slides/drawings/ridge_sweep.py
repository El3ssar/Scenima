"""VPT and EFH of one network against its readout ridge beta (data/q5_sweep.npz), traced up to the value `u` =
log10(beta/beta0), with a cursor and a slider that follow it."""

from types import SimpleNamespace

from deck.stage import redrawn, value
from sections.part3_efh.figures.common import *

SWEEP = DATA / "q5_sweep.npz"
Y_LIM = (9.6, 13.8)
NAME_U = -3.45  # log10(beta/beta0) at which the curves are named


def _make_sweep(start=29050, steps=1100, beta0=1e-6):
    """One closed-loop forecast per value of the ridge, on a fine grid of log10(beta/beta0)."""
    from deck.lorenz_esn import train_esn

    ridge, forecast = train_esn(seed=0, N=500, dt=DT)
    u = np.linspace(-3.6, -0.7, 1451)
    vpt, efh = np.zeros(len(u), int), np.zeros(len(u))
    for i, x in enumerate(u):
        e = forecast(ridge(beta0 * 10**x), start, steps)
        crossed = np.flatnonzero(e > TAU)
        assert len(crossed), f"no crossing of tau within {steps} steps at u = {x}"
        vpt[i] = crossed[0]
        efh[i] = np.cumprod(expit((TAU - e) / DELTA)).sum()
    np.savez(
        SWEEP,
        u=u,
        f=10**u,
        VPT_steps=vpt,
        VPT=vpt * LSTEP,
        EFH_steps=efh,
        EFH=efh * LSTEP,
        tau=TAU,
        delta=DELTA,
        beta0=beta0,
        start=start,
        H=steps,
        dt=DT,
        lam=LAM,
    )


def ridge_sweep(track, at=(900, 250), width=860, height=520):
    """track: the line the slider runs on; at: top left corner of the axes."""
    if not SWEEP.exists():
        _make_sweep()
    d = np.load(SWEEP)
    grid, beta, vpt, efh = d["u"], d["f"], d["VPT"].astype(float), d["EFH"]
    u = value(float(grid[0]))

    x, y, w, h = box = (float(at[0]), float(at[1]), float(width), float(height))
    ax = Axes2D(
        box,
        (10 ** grid[0], 10 ** grid[-1]),
        Y_LIM,
        xlog=True,
        xticks=(0.001, 0.01, 0.1),
        xtick_labels=["0.001", "0.01", "0.1"],
        yticks=(10, 11, 12, 13),
        em=EM_AX,
    )

    def reached():
        """Grid points up to the cursor."""
        return max(int(np.searchsorted(grid, u.get_value() + 1e-12, side="right")), 1)

    def vpt_curve():
        """Staircase: flat from each grid point to the next, then a vertical jump; the last step runs to the cursor."""
        n = reached()
        xs, ys = [beta[0]], [vpt[0]]
        for i in range(1, n):
            if vpt[i] != vpt[i - 1]:
                xs += [beta[i], beta[i]]
                ys += [vpt[i - 1], vpt[i]]
        xs.append(max(10 ** u.get_value(), beta[0] * 1.0001))
        ys.append(vpt[n - 1])
        return ax.curve(xs, ys, color=VPT_C, width=2.8).set_z_index(4)

    def efh_curve():
        n = reached()
        xs, ys = (beta[:n], efh[:n]) if n > 1 else ([beta[0], beta[0] * 1.0001], [efh[0], efh[0]])
        return ax.curve(xs, ys, color=PLUM, width=4.6).set_z_index(6)

    def cursor():
        b = 10 ** u.get_value()
        efh_here = float(np.interp(u.get_value(), grid, efh))
        return VGroup(
            Line(ax.p(b, Y_LIM[0]), ax.p(b, Y_LIM[1]), stroke_color=LIGHT, stroke_width=2.0).set_z_index(1),
            Dot(ax.p(b, efh_here), radius=U(6.5), color=PLUM).set_z_index(8),
            Dot(ax.p(b, float(vpt[reached() - 1])), radius=U(6.5), color=VPT_C).set_z_index(7),
        )

    def handle():
        at = track.point_from_proportion((u.get_value() - grid[0]) / (grid[-1] - grid[0]))
        return Dot(at, radius=U(9), color=PLUM).set_z_index(6)

    vpt_x, vpt_y = ax.px(10**NAME_U, float(np.interp(NAME_U, grid, vpt)))
    efh_x, efh_y = ax.px(10**NAME_U, float(np.interp(NAME_U, grid, efh)))

    return SimpleNamespace(
        axes=ax.mob,
        u=u,
        u_end=float(grid[-1]),
        vpt=redrawn(vpt_curve),
        efh=redrawn(efh_curve),
        cursor=redrawn(cursor),
        handle=redrawn(handle),
        # where the labels go
        beta_at=(x + w / 2, y + h + 14 + EM_AX * 1.55),
        time_at=(x - 14, y - 10),
        vpt_at=(vpt_x, vpt_y - 12),
        efh_at=(efh_x - 4, efh_y + 44),
    )
