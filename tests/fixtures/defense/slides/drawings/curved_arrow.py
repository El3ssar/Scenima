"""Arrow along a quadratic Bezier curve, and the verb that draws it."""

from deck.manim.base import MUTED, P, Polygon, VGroup, VMobject, np
from deck.stage import draw, show

TIP = 13.0


def curved_arrow(start, bend, end, color=MUTED, width=2.6):
    """From start to end, pulled towards bend; parts: line and tip."""
    start, bend, end = (np.asarray(v, float) for v in (start, bend, end))
    points = [(1 - t) ** 2 * start + 2 * (1 - t) * t * bend + t * t * end for t in np.linspace(0, 1, 60)]
    u = end - points[-3]
    u /= np.linalg.norm(u)
    across = np.array([-u[1], u[0]])
    body = [p for p in points if np.linalg.norm(p - end) > TIP - 1]
    body.append(end - u * (TIP - 1))
    line = VMobject().set_points_smoothly([P(*p) for p in body]).set_stroke(color, width).set_fill(opacity=0)
    base = end - u * TIP
    corners = [end, base + across * 0.55 * TIP, base - across * 0.55 * TIP]
    tip = Polygon(*[P(*p) for p in corners], fill_color=color, fill_opacity=1, stroke_width=0)
    arrow = VGroup(line, tip).set_z_index(1)
    arrow.line, arrow.tip = line, tip
    return arrow


def straight_arrow(x0, x1, y, color=MUTED, width=2.6):
    return curved_arrow((x0, y), ((x0 + x1) / 2, y), (x1, y), color, width)


def draw_arrow(arrow, time, after=0):
    """Verbs (seconds): the line is traced and the tip appears in the last fifth."""
    return [draw(arrow.line, after=after, time=time), show(arrow.tip, after=after + 0.8 * time, time=0.2 * time)]
