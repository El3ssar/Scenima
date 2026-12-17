"""The trials of the search in the (c, d) panels of cd_panels.py, coloured by EFH (thesis campaign data)."""

from types import SimpleNamespace

from manim import rate_functions

from deck.stage import each_frame
from sections.part4_hpo.campaign import top
from sections.part4_hpo.figures.common import *

BAND = 0.9  # the band c + d >= BAND
BAND_COLOR = "#F9E7E9"
BAR_STEPS = 100


def _mix(a, b, f):
    return interpolate_color(ManimColor(a), ManimColor(b), f)


def _efh_color(color, u):
    """From pale (0) to the colour of the system to dark (1)."""
    stops = [_mix(color, WHITE, 0.86), _mix(color, WHITE, 0.35), ManimColor(color), _mix(color, "#000000", 0.5)]
    k = min(int(u * 3), 2)
    return _mix(stops[k], stops[k + 1], u * 3 - k)


def _bar(panel, color, y, width, height):
    """Colour bar, its middle at height y."""
    left, step = panel.middle - width / 2, width / BAR_STEPS
    return VGroup(
        *[
            Rectangle(
                width=U(step + 0.6),
                height=U(height),
                stroke_width=0,
                fill_color=_efh_color(color, (j + 0.5) / BAR_STEPS),
                fill_opacity=1,
            ).move_to(P(left + (j + 0.5) * step, y))
            for j in range(BAR_STEPS)
        ]
    )


def cd_trials(panels, bar_y, bar_width=300.0, bar_height=14.0, dot_radius=4.2, ring_radius=8.0):
    """bands, dots, rings (best 10 % of every system), bars (colour bars at height bar_y) with their height and
    ends (x)."""
    bands, rings, bars = VGroup(), VGroup(), VGroup()
    dots = VGroup()
    for panel, system in zip(panels, SYS):
        corners = [(0, BAND), (BAND, 0), (1, 0), (0, 1)]
        bands.add(
            Polygon(*[P(*panel.px(*q)) for q in corners], fill_color=BAND_COLOR, fill_opacity=1, stroke_width=0)
        )
        bars.add(_bar(panel, SYS_C[system], bar_y, bar_width, bar_height))
        best_tenth = set(top(system).trial)
        for t in trials(system).sort_values("efh_lambda").itertuples():  # the best ones on top
            at = P(*panel.px(t.c, t.d))
            color = _efh_color(SYS_C[system], min(t.efh_lambda / best(system)[0], 1))
            dots.add(Dot(at, radius=U(dot_radius), color=color, stroke_width=0, fill_opacity=1))
            dots[-1].c_plus_d = t.c_plus_d
            if t.trial in best_tenth:
                rings.add(Circle(radius=U(ring_radius), stroke_color=INK, stroke_width=1.9).move_to(at))
                rings[-1].c_plus_d = t.c_plus_d
    return SimpleNamespace(
        bands=bands.set_z_index(-0.5),
        dots=dots.set_z_index(4),
        rings=rings.set_z_index(6),
        bars=bars,
        bar_y=bar_y,
        bar_left=[p.middle - bar_width / 2 for p in panels],
        bar_right=[p.middle + bar_width / 2 for p in panels],
    )


def legend_ring(radius=8.0):
    return Circle(radius=U(radius), stroke_color=INK, stroke_width=1.9)


def legend_band(width=40, height=18):
    return Rectangle(width=U(width), height=U(height), fill_color=BAND_COLOR, fill_opacity=1, stroke_width=0)


def sweep(marks, front=0.12, rate=rate_functions.ease_in_out_sine, **when):
    """Verb: a front parallel to the diagonal goes from c + d = 0 to c + d = 1 and uncovers the marks (dots or rings),
    which grow from their centres. front: its width, in units of c + d."""
    full = [m.copy() for m in marks]
    cd = np.array([m.c_plus_d for m in marks])

    def at(group, progress):
        x = np.clip((progress * (1 + front) - cd) / front, 0, 1)
        for m, whole, a in zip(group.submobjects, full, x * (2 - x)):
            m.set_points(whole.get_center() + (whole.points - whole.get_center()) * max(float(a), 1e-3))
            m.set_opacity(float(a > 0)) if whole.get_fill_opacity() else m.set_stroke(opacity=float(a > 0))

    return each_frame(marks, at, rate=rate, **when)
