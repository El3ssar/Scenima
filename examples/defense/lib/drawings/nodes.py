"""Nodes and edges of the small illustrative networks (slide px, y down)."""

from scenima.manim_base import WHITE, Circle, Line, P, Polygon, U, VGroup, np


def direction(degrees):
    """Unit vector, counter-clockwise from the right."""
    a = np.deg2rad(degrees)
    return np.array([np.cos(a), -np.sin(a)])


def node(p, color, radius, border):
    c = Circle(radius=U(radius), fill_color=color, fill_opacity=1, stroke_color=WHITE, stroke_width=border)
    return c.move_to(P(*p)).set_z_index(3)


def edge(p, q, color, gap, width, tip, half_tip, overlap):
    """Arrow from p to q that stops `gap` px from both. tip: its length; half_tip: half its width; overlap: how far the
    line enters the tip."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    u = (q - p) / np.linalg.norm(q - p)
    across = np.array([-u[1], u[0]])
    start, end = p + u * gap, q - u * gap
    base = end - u * tip
    line = Line(P(*start), P(*(base + u * overlap)), stroke_color=color, stroke_width=width)
    corners = [end, base + across * half_tip, base - across * half_tip]
    head = Polygon(*[P(*v) for v in corners], fill_color=color, fill_opacity=1, stroke_width=0)
    return VGroup(line, head).set_z_index(1)
