"""Lines that cross out an item or a stretch of a formula: strike(color) makes one, the other functions put it."""

from deck.manim.base import DL, DOWN, LEFT, RIGHT, UP, UR, Line, U


def strike(color, layer=3):
    return Line(stroke_color=color, stroke_width=3.0).set_z_index(layer)


def strike_across(strike, item):
    """From the bottom left to the top right corner of the item."""
    inside = U(4)
    start = item.get_corner(DL) + inside * UP + inside * LEFT
    end = item.get_corner(UR) + inside * DOWN + inside * RIGHT
    strike.set_points_by_ends(start, end)


def strike_through(strike, first, last):
    """From the piece first to the piece last, at the height of last."""
    y = last.get_center()[1]
    strike.set_points_by_ends([first.get_left()[0] - U(4), y, 0], [last.get_right()[0] + U(4), y, 0])
