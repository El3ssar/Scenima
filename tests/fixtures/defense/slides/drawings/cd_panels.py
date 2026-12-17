"""Four empty (c, d) panels."""

from types import SimpleNamespace

from deck.manim.base import INK, MUTED, PI, Line, P, Polygon, VGroup, np, place, smooth, txt
from deck.stage import each_frame

LOW, HIGH = -0.02, 1.02
INFEASIBLE = "#F1F2F5"  # c + d > 1


def _panel(left, top, side, on_diagonal, under_diagonal, font_size):
    bottom = top + side
    px_per_unit = side / (HIGH - LOW)

    def px(c, d):
        return left + (c - LOW) * px_per_unit, bottom - (d - LOW) * px_per_unit

    def p(c, d):
        return P(*px(c, d))

    def muted(a, b, width):
        return Line(P(*a), P(*b), stroke_color=MUTED, stroke_width=width)

    axes = VGroup(muted((left, bottom), (left + side, bottom), 2.0), muted((left, bottom), (left, top), 2.0))
    for v in (0, 0.5, 1):
        x, y = px(v, v)
        axes.add(muted((x, bottom), (x, bottom + 7), 1.6), place(txt(f"{v:g}", 24, MUTED), x, bottom + 14, "top"))
        axes.add(muted((left - 7, y), (left, y), 1.6), place(txt(f"{v:g}", 24, MUTED), left - 14, y, "right"))

    region = Polygon(
        p(0, HIGH), p(HIGH, HIGH), p(HIGH, LOW), p(1, 0), p(0, 1), fill_color=INFEASIBLE, fill_opacity=1, stroke_width=0
    ).set_z_index(-1)
    diagonal = Line(p(0, 1), p(1, 0), stroke_color=INK, stroke_width=3.4).set_z_index(3)

    words = VGroup()
    for s, x, y in ((on_diagonal, 232.0, 124.5), (under_diagonal, 210.5, 149.5)):
        x, y = left + x * side / 360, top + y * side / 360  # measured on a panel of 360 px
        words.add(place(txt(s, font_size, INK), x, y).rotate(-PI / 4, about_point=P(x, y)))
    words.set_z_index(3)

    return SimpleNamespace(
        drawing=VGroup(region, axes, diagonal, words),
        left=left,
        middle=left + side / 2,
        top=top,
        bottom=bottom,
        px=px,
        px_per_unit=px_per_unit,
    )


def cd_panels(
    on_diagonal, under_diagonal, lefts=(192.0, 612.0, 1032.0, 1452.0), top=292.0, side=360.0, font_size=22.6
):
    """One per system: drawing, left and middle (x), top and bottom (y), px(c, d), px_per_unit. The two texts go along
    the diagonal."""
    return [_panel(left, top, side, on_diagonal, under_diagonal, font_size) for left in lefts]


def land(moving, plane, panel, travel=0.6, fade_after=0.3, fade=0.35, diagonal_fade=0.5, **when):
    """Verb: the cells and the diagonal of the heat map (`moving`) shrink into the panel, and fade while they
    land. travel: part of the time in which they reach the panel; the cells fade from fade_after during fade, the
    diagonal from the beginning during diagonal_fade (parts of the time too)."""
    start = moving.copy()
    origin, end = P(*plane.px(0, 0)), P(*panel.px(0, 0))
    scale = panel.px_per_unit / plane.px_per_unit

    def at(m, progress):
        t = smooth(min(progress / travel, 1.0))
        faded = float(np.clip((progress - fade_after) / fade, 0, 1))
        m.become(start.copy().scale(1 + (scale - 1) * t, about_point=origin).shift((end - origin) * t))
        cells, diagonal = m
        for c in cells:
            c.set_fill(opacity=1 - faded).set_stroke(opacity=1 - faded)
        diagonal.set_stroke(opacity=1 - smooth(min(progress / diagonal_fade, 1.0)))

    return each_frame(moving, at, **when)
