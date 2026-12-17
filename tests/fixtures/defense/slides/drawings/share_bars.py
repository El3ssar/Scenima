"""Horizontal bars of a share of 100 %: coloured part on a grey track, one row per entry."""

from types import SimpleNamespace

from deck.manim.base import Rectangle, U, VGroup, place

TRACK = "#D5DAE1"


def share_bars(shares, colors, at, row=80, w=250, h=30):
    """shares: in %. at: (left, middle of the first row)."""
    x, y0 = at

    def bar(width, y, color, layer):
        m = Rectangle(width=U(width), height=U(h), fill_color=color, fill_opacity=1, stroke_width=0)
        return place(m, x, y, "left").set_z_index(layer)

    ys = [y0 + row * k for k in range(len(shares))]
    return SimpleNamespace(
        tracks=VGroup(*[bar(w, y, TRACK, 0) for y in ys]),
        fills=[bar(w * share / 100, y, color, 1) for share, color, y in zip(shares, colors, ys)],
        left=x,
        right=x + w,
        ys=ys,
    )
