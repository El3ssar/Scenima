"""EFH against the spectral radius, the input scaling and the leak rate, all trials of the thesis HPO campaign (slide
1720 x 780 px): top 10 % outlined, their median dashed. draw(rows=k) shows the first k rows, always at the same place.
"""
from __future__ import annotations

from matplotlib.ticker import FixedLocator, NullLocator

from sections.part4_hpo.figures.mpl_common import *  # noqa: F401,F403

ROWS = [  # column, label, log scale, limits, ticks, tick labels
    ("spectral_radius", r"spectral radius  $\rho$", True, (0.5, 1.5), [0.5, 0.75, 1, 1.5],
     ["0.5", "0.75", "1", "1.5"]),
    ("input_scaling", r"input scaling  $\sigma_{\mathrm{in}}$", True, (0.1, 10), [0.1, 1, 10], ["0.1", "1", "10"]),
    ("leak_rate", r"leak rate  $\alpha$", False, (0.1, 1.0), [0.1, 0.4, 0.7, 1.0], ["0.1", "0.4", "0.7", "1"]),
]


def draw(rows=3):
    fig, axs = new_fig(1720, 780, 3, 4, sharey=True)
    fig.get_layout_engine().set(h_pad=0.06, w_pad=0.08)
    for r, (p, lab, logx, lim, ticks, tick_labels) in enumerate(ROWS):
        for ax, s in zip(axs[r], SYS):
            df, col = trials(s), SYS_C[s]
            x, efh = df[p].values, df.efh_lambda.values
            tm = top_mask(efh)
            ax.scatter(x[~tm], efh[~tm], s=20, color=col, alpha=0.35, lw=0, zorder=2)
            ax.scatter(x[tm], efh[tm], s=30, color=col, edgecolor=INK, lw=0.9, zorder=3)
            if logx:
                ax.set_xscale("log")
                pad = (np.log10(lim[1]) - np.log10(lim[0])) * 0.03
                ax.set_xlim(10 ** (np.log10(lim[0]) - pad), 10 ** (np.log10(lim[1]) + pad))
            else:
                ax.set_xlim(lim[0] - 0.03, lim[1] + 0.03)
            ax.set_ylim(0, 7.6)
            ax.set_yticks([0, 3, 6])
            ax.xaxis.set_major_locator(FixedLocator(ticks))
            ax.xaxis.set_minor_locator(NullLocator())
            ax.set_xticklabels(tick_labels)
            ax.set_xlabel(lab, fontsize=17, labelpad=2)
            if r == 0:
                head(ax, s, pad=6)
            ax.axvline(tmed(s, p), color=INK, lw=1.3, ls=(0, (3, 3)), zorder=1)
        axs[r, 0].set_ylabel("EFH (λt)", fontsize=17)
    key(axs[0, 0], SYS_C[SYS[0]], ["top", "median"], loc="upper right")
    fig.canvas.draw()                       # fix the layout, so that hiding rows moves nothing
    fig.set_layout_engine("none")
    for r in range(rows, 3):
        for ax in axs[r]:
            ax.set_visible(False)
    return fig
