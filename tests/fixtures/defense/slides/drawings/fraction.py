"""A fraction made of two formulas and its bar, so that each can appear on its own."""

from deck.manim.base import DOWN, ORIGIN, RIGHT, UP, Line, U


def fraction_bar(num, den, color):
    """As wide as the wider of the two."""
    return Line(ORIGIN, RIGHT * (max(num.width, den.width) + U(10)), stroke_color=color, stroke_width=2.2)


def around_bar(num, den, bar):
    """Puts num over the bar and den under it."""
    num.next_to(bar, UP, buff=U(7))
    den.next_to(bar, DOWN, buff=U(7))
