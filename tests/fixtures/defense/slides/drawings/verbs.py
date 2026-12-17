"""Verbs used on several slides, besides those of deck/stage.py. Times as there: s.play(grow_from_left(bar, time=0.5)).

lag: how late each item starts after the one before, as a fraction of the duration of one; time is the total."""

from deck.manim.base import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    AnimationGroup,
    Create,
    FadeIn,
    FadeOut,
    GrowArrow,
    GrowFromCenter,
    GrowFromEdge,
    GrowFromPoint,
    LaggedStart,
    U,
    VGroup,
    Write,
    linear,
    smooth,
)
from deck.stage import custom


# ── one after another ────────────────────────────────────────────────────────
def _in_turn(animations, lag, rate, when):
    return custom(lambda t: [LaggedStart(*animations(), lag_ratio=lag, run_time=t, rate_func=rate)], **when)


def show_one_by_one(items, lag, scale=1, rate=linear, **when):
    """scale: size the items fade in from."""
    return _in_turn(lambda: [FadeIn(m, scale=scale) for m in items], lag, rate, when)


def grow_one_by_one(items, lag, rate=linear, **when):
    """The items grow from their centres."""
    return _in_turn(lambda: [GrowFromCenter(m) for m in items], lag, rate, when)


def draw_one_by_one(lines, lag, rate=smooth, overall=linear, **when):
    """The lines of a group are traced. rate: of each line, overall: of all of them together."""
    return custom(
        lambda t: [AnimationGroup(Create(lines, lag_ratio=lag, rate_func=rate), run_time=t, rate_func=overall)], **when
    )


def recolor_one_by_one(items, colors, lag, **when):
    return _in_turn(lambda: [m.animate.set_color(color) for m, color in zip(items, colors)], lag, linear, when)


def grow_row_by_row(rows, labels, **when):
    """The cells of every row grow from the left, with the label of the row."""

    def animations():
        return [
            AnimationGroup(LaggedStart(*[GrowFromEdge(c, LEFT) for c in cells], lag_ratio=0.2), FadeIn(label))
            for cells, label in zip(rows, labels)
        ]

    return _in_turn(animations, 0.15, smooth, when)


# ── together ─────────────────────────────────────────────────────────────────
def grow_from_centre(*items, **when):
    return custom(lambda t: [GrowFromCenter(m, run_time=t) for m in items], **when)


def grow_from_left(*items, **when):
    return custom(lambda t: [GrowFromEdge(m, LEFT, run_time=t) for m in items], **when)


def grow_from_bottom(*items, **when):
    return custom(lambda t: [GrowFromEdge(m, DOWN, run_time=t) for m in items], **when)


def grow_arrow(arrow, **when):
    """The arrow grows from its start."""
    return custom(lambda t: [GrowArrow(arrow, run_time=t)], **when)


def grow_arrow_shape(arrow, **when):
    """An arrow made of one polygon grows from its start (middle of its first and last corner)."""

    def animations(t):
        start = (arrow.get_vertices()[0] + arrow.get_vertices()[-1]) / 2
        return [GrowFromPoint(arrow, start, run_time=t)]

    return custom(animations, **when)


def shrink_away(*items, scale, **when):
    """The items fade out while they shrink to `scale` of their size."""
    return custom(lambda t: [FadeOut(m, scale=scale, run_time=t) for m in items], **when)


def fade_up(*items, **when):
    """The items fade out while they move up a little."""
    return custom(lambda t: [FadeOut(VGroup(*items), shift=UP * U(6), run_time=t)], **when)


def write_together(*items, **when):
    """Formulas are written at the same speed, starting together (a short one is ready before)."""
    return custom(lambda t: [AnimationGroup(*[Write(m) for m in items], run_time=t, rate_func=smooth)], **when)


def recolor(*items, color, **when):
    """Lines and fill change colour."""
    return custom(lambda t: [m.animate(run_time=t).set_color(color) for m in items], **when)


def recolor_lines(*items, color, width, **when):
    """Only the lines change, colour and width."""
    return custom(lambda t: [m.animate(run_time=t).set_stroke(color, width=width) for m in items], **when)


def enlarge(item, factor, *after_it, **when):
    """The item grows to `factor` of its size from its left end; the items after it move right to make room."""
    room = (factor - 1) * item.width * RIGHT
    return custom(
        lambda t: [
            item.animate(run_time=t).scale(factor, about_edge=LEFT),
            *[m.animate(run_time=t).shift(room) for m in after_it],
        ],
        **when,
    )
