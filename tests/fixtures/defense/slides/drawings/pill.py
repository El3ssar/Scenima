"""Tinted rounded box behind a piece of a formula."""

from deck.manim.base import SurroundingRectangle, U


def pill(m, color):
    return SurroundingRectangle(
        m,
        buff=U(7),
        corner_radius=U(8),
        stroke_color=color,
        stroke_width=1.6,
        stroke_opacity=0.85,
        fill_color=color,
        fill_opacity=0.18,
    ).set_z_index(-1)
