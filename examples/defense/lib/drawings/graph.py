"""Node and edge primitives for the hand-built cycle."""
from scenima.manim_base import Circle, Line, MUTED, P, Polygon, U, VGroup, WHITE, np
from lib.style import GREEN, LIGHT

GREEN_DARK = "#14544C"
GREEN_LIGHT = "#86CFC2"
WASH_GREY = LIGHT                 # discarded washout data
R_N = 14.0                       # node radius (slide px)
Q_TXT = "#6E7787"                # text colour of the quiescent class (QUIESCENT is too light for text)


def node(p, col):
    return Circle(radius=U(R_N), fill_color=col, fill_opacity=1, stroke_color=WHITE,
                  stroke_width=2.2).move_to(P(*p)).set_z_index(3)


def edge(p, q, color=MUTED, width=2.0):
    p, q = np.asarray(p, float), np.asarray(q, float)
    u = (q - p) / np.linalg.norm(q - p)
    a, b = p + u * (R_N + 3), q - u * (R_N + 3)
    tl, tw = 13.0, 10.0
    c = b - u * tl
    n = np.array([-u[1], u[0]])
    line = Line(P(*a), P(*(c + u * 1.0)), stroke_color=color, stroke_width=width)
    tip = Polygon(P(*b), P(*(c + n * tw / 2)), P(*(c - n * tw / 2)), fill_color=color, fill_opacity=1,
                  stroke_width=0)
    return VGroup(line, tip).set_z_index(1)
