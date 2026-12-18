"""Places a formula that is one line, by its pieces."""

from scenima.manim_base import P, np


def place_line(f, x, y):
    """Left end of f at x, middle of its first piece at height y."""
    f.shift(P(x, y) - np.array([f.get_left()[0], f.submobjects[0].get_center()[1], 0]))


def centre_line(f, x, y):
    """Middle of f at x, its piece `eq` at height y."""
    f.shift(P(x, y) - np.array([f.get_center()[0], f.eq.get_center()[1], 0]))
