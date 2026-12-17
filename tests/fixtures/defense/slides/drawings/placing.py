"""Positions that look() and the placing functions of deck/stage.py do not have."""

from deck.manim.base import CX, DOWN, LEFT, P
from deck.stage import look


def start_under(m, piece, y):
    """The left edges of m and of the piece are aligned; the equal sign of m (or its middle) is at height y."""
    look(m, at=(piece.get_left()[0] * 100 + CX, y))


def stand_on(m, y):
    """The first letter of a text stands at height y."""
    m.shift([0, P(0, y)[1] - m[0].get_bottom()[1], 0])


def same_bottom_left(m, ref):
    """The bottom left corners of m and ref are in the same place."""
    m.align_to(ref, DOWN + LEFT)
