"""Text sizes and helper of the drawings of Parts 3 and 4."""
from __future__ import annotations

from deck.manim.base import *  # noqa: F401,F403

EM_AX = 24.0               # tick labels
EM_LAB = 26.0              # small graph labels (dots, readouts)


def right_px(m):
    """Right edge of a mobject in slide px."""
    return m.get_right()[0] * 100 + 960
