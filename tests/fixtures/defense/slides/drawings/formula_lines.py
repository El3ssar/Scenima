"""Placing formulas by their equal signs (their piece `eq`)."""

from deck.stage import P, VGroup, look


def centred(*lines, x, y, step=0):
    """The equal signs under each other, the first at height y, the next `step` px lower; the middle of all at x."""
    for k, f in enumerate(lines):
        look(f, at=(x, y + k * step))
        f.shift((lines[0].eq.get_left() - f.eq.get_left()) * [1, 0, 0])
    VGroup(*lines).set_x(P(x, 0)[0])


def equals_at(*lines, x, y, step=0):
    """The middles of the equal signs at x, the first at height y, the next `step` px lower."""
    for k, f in enumerate(lines):
        look(f, at=(x, y + k * step))
        f.shift((P(x, 0) - f.eq.get_center()) * [1, 0, 0])
