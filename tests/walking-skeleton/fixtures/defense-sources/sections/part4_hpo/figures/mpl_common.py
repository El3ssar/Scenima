"""Shared by the matplotlib figures of the HPO campaign (thesis data, sections/part4_hpo/campaign.py).

Use:  from sections.part4_hpo.figures.mpl_common import *
"""
from __future__ import annotations

from matplotlib.colors import to_rgb
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from deck.figstyle import *  # noqa: F401,F403
from sections.part4_hpo.campaign import NM, SYS, best, pct, share_top, tmed, trials  # noqa: F401

ACC = SEC["hpo"]
BAND = 0.9                  # the band c + d >= 0.9
TOPF = 0.10                 # "top 10 %" of the trials
EFH_LABEL = r"EFH  ($\lambda t$)"
SYS_C = {s: SYSTEM[NM[s]] for s in SYS}

plt.rcParams.update({"axes.labelsize": 17, "xtick.color": "#4A5263", "ytick.color": "#4A5263"})


def light(color, f=0.55):
    """Blend a colour towards white by fraction f."""
    r, g, b = to_rgb(color)
    return (r + (1 - r) * f, g + (1 - g) * f, b + (1 - b) * f)


def dark(color, f=0.25):
    r, g, b = to_rgb(color)
    return (r * (1 - f), g * (1 - f), b * (1 - f))


BAND_C = light(ACC, 0.86)


def top_mask(efh, frac=TOPF):
    """Boolean mask of the top `frac` trials by EFH (k = round(frac * n), at least 1)."""
    efh = np.asarray(efh)
    k = max(1, int(round(frac * len(efh))))
    m = np.zeros(len(efh), bool)
    m[np.argsort(-efh, kind="stable")[:k]] = True
    return m


def key(ax, col, items, loc="upper right", **kw):
    """Marker legend (Avenir Next has no geometric glyphs, so they are drawn)."""
    handles = {
        "top": Line2D([], [], ls="", marker="o", ms=7, mfc=col, mec=INK, mew=0.9, label="top 10 %"),
        "median": Line2D([], [], color=INK, lw=1.3, ls=(0, (3, 3)), label="top-10 % median"),
        "best": Line2D([], [], ls="", marker="*", ms=14, mfc=col, mec=INK, mew=1.0, label="best"),
        "ring": Line2D([], [], ls="", marker="o", ms=11, mfc="none", mec=INK, mew=1.9,
                       label="current top 10 % of trials"),
        "band": Patch(facecolor=BAND_C, edgecolor="none", label="band  c + d ≥ 0.9"),
    }
    kw = {"fontsize": 15, "borderaxespad": 0.3} | kw
    return ax.legend(handles=[handles[i] for i in items], loc=loc, handlelength=1.6, handletextpad=0.5,
                     labelcolor=TEXT, **kw)


def head(ax, s, pad=8):
    ax.set_title(NM[s], color=SYS_C[s], loc="left", fontsize=21, fontweight="demibold", pad=pad)
