"""Error signal that travels back through the unrolled network: red arrows and bars of the given strengths (schematic)."""

from types import SimpleNamespace

from deck import theme
from deck.manim.base import *
from slides.drawings.rnn import LOSS_S, R_STATE, arc_arrow, on_circle

RED = theme.ERROR


def _arc(at, i, strength):
    """Arrow from the loss to the last state (i = 0), then from each state to the one before."""
    width = float(np.clip(5.0 * strength**0.9, 0.6, 16))
    opacity = float(np.clip(0.12 + 0.88 * strength, 0.0, 1.0)) if strength < 1 else 1.0
    if i == 0:
        start, end, angle = (at.loss[0] - 8, at.loss[1] + LOSS_S / 2 + 6), on_circle(at.step_x[4], R_STATE + 6, 18, at.state_y), -1.1
    else:
        k = 5 - i
        start, end = on_circle(at.step_x[k], R_STATE + 6, -125, at.state_y), on_circle(at.step_x[k - 1], R_STATE + 6, -55, at.state_y)
        angle = 0.62 if k == 3 else 1.15  # flatter over the dots
    arc = arc_arrow(start, end, angle, color=RED, width=width, tip=13 + 1.6 * width, opacity=opacity)
    return arc.set_z_index(2.5)


def _bar(at, i, strength, base_y, width, height):
    h = max(height * strength, 1.0)
    m = Rectangle(width=U(width), height=U(h), fill_color=RED, fill_opacity=0.9, stroke_width=0)
    return m.move_to(P(at.step_x[4 - i], base_y - h / 2)).set_z_index(2)


def rnn_gradient(net, strengths, base_y=935, width=44, height=34):
    """strengths: relative to the one at the last state, from the last state to the first; net: rnn(...).
    base_y: foot of the bars, width: of a bar, height: of the bar of strength 1 (px)."""
    return SimpleNamespace(
        arcs=[_arc(net.at, i, g) for i, g in enumerate(strengths)],
        bars=[_bar(net.at, i, g, base_y, width, height) for i, g in enumerate(strengths)],
    )
