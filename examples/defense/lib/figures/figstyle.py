"""Matplotlib house style of the deck. A figure made with new_fig(W, H) is placed on the slide at W x H px (1 inch ==
100 slide px), so font sizes are tuned to read at ~22-26 px on the slide; never use bbox_inches='tight'.

    from lib.figures.figstyle import *          # theme colours, plt, matplotlib, new_fig
    def draw():                          # shown on a slide with plot("figures/example.py")
        fig, ax = new_fig(1100, 650)
        ...
        return fig
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager as fm  # noqa: E402

from lib.style import *  # noqa: E402,F401,F403
from lib.style import BG, CYCLE, FONT, GRID, TEXT  # noqa: E402

_AVENIR = Path("/System/Library/Fonts/Avenir Next.ttc")
if _AVENIR.exists():
    fm.fontManager.addfont(str(_AVENIR))

plt.rcParams.update({
    "font.family": FONT,
    "font.size": 17,
    "axes.titlesize": 19,
    "axes.titleweight": "demibold",
    "axes.labelsize": 18,
    "xtick.labelsize": 15,
    "ytick.labelsize": 15,
    "legend.fontsize": 15,
    "legend.frameon": False,
    "mathtext.fontset": "stixsans",
    "text.color": TEXT,
    "axes.labelcolor": TEXT,
    "axes.edgecolor": "#9AA3B2",
    "axes.linewidth": 1.2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 1.0,
    "axes.axisbelow": True,
    "axes.prop_cycle": matplotlib.cycler(color=CYCLE),
    "xtick.color": "#5C6B7A",
    "ytick.color": "#5C6B7A",
    "xtick.major.size": 5,
    "ytick.major.size": 5,
    "lines.linewidth": 2.6,
    "lines.solid_capstyle": "round",
    "figure.facecolor": BG,
    "axes.facecolor": BG,
    "savefig.facecolor": BG,
    "figure.dpi": 100,
})


def new_fig(w_px: int, h_px: int, nrows: int = 1, ncols: int = 1, **kw):
    """Figure whose on-slide size is w_px x h_px (1 inch == 100 slide px)."""
    kw.setdefault("constrained_layout", True)
    return plt.subplots(nrows, ncols, figsize=(w_px / 100, h_px / 100), **kw)
