"""Shared slide decorations: the section-progress footers and the accent bars (talk.py figures shared)."""
from __future__ import annotations

from matplotlib.patches import FancyBboxPatch
from PIL import Image, ImageDraw

from deck.figstyle import *  # noqa: F401,F403
from deck.figures import Out
from deck.theme import FOOTER


def footer(current: str, path: Path) -> None:
    """1920x56 footer strip: hairline, author/title on the left, section progress on the right."""
    W, H = 1920, 56
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")
    ax.plot([100, 1820], [6, 6], color=GRID, lw=1.6, solid_capstyle="butt")
    ax.text(100, 34, "Daniel Estevez-Moya  ·  Principled design of ESNs for chaotic forecasting",
            fontsize=11.5, color=MUTED, va="center", ha="left", family=FONT)
    # progress labels, right-aligned so that the slide number fits at x≈1790
    x = 1740
    for key, name in reversed(list(FOOTER.items())):
        active = key == current
        t = ax.text(x, 34, name, fontsize=11.5, va="center", ha="right", family=FONT,
                    color=SEC[key] if active else "#B9C0CC", fontweight="demibold" if active else "normal")
        fig.canvas.draw()
        bb = t.get_window_extent().transformed(ax.transData.inverted())
        if active:
            ax.add_patch(FancyBboxPatch((bb.x0, 12), bb.x1 - bb.x0, 3.2, boxstyle="round,pad=0,rounding_size=1.5",
                                        color=SEC[key], lw=0))
        x = bb.x0 - 26
    fig.savefig(path, dpi=200, transparent=True)
    plt.close(fig)


def accent_bar(topic: str, path: Path) -> None:
    """56 x 6 px rounded bar in the section colour, 8x oversampled."""
    w, h = 56 * 8, 6 * 8
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    hx = SEC[topic].lstrip("#")
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2,
                                         fill=tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4)) + (255,))
    im.save(path)


def main(out: Out) -> None:
    for topic in FOOTER:
        footer(topic, out.shared(f"footer_{topic}.png"))
        accent_bar(topic, out.shared(f"bar_{topic}.png"))
