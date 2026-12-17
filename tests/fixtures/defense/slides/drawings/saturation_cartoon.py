"""tanh z with two copies x_1 and x_2 that the input pushes along z
(illustrative, no numbers)."""

from types import SimpleNamespace

from sections.part1_transients.figures.common import *
from slides.style import SLATE

LINE_Z = 1.12  # the line of the linear update goes from -LINE_Z to LINE_Z
ARROW_Z, ARROW_HEIGHT = (-3.0, -1.0), 0.62
FLAT = "#A7B0BE"  # colour of the curves where the slope is 0


def _slope_color(z):
    return interpolate_color(ManimColor(FLAT), ManimColor(GREEN), float(1 - np.tanh(z) ** 2) ** 1.5)


def _axis(start, end):
    return Arrow(
        P(*start),
        P(*end),
        buff=0,
        stroke_color=MUTED,
        stroke_width=2.0,
        max_tip_length_to_length_ratio=0.03,
        tip_length=U(14),
    )


def _colored_curve(point, zs, width):
    pieces = [
        Line(point(a), point(b), stroke_width=width, stroke_color=_slope_color((a + b) / 2))
        for a, b in zip(zs[:-1], zs[1:])
    ]
    return VGroup(*pieces).set_z_index(1)


def saturation_cartoon(push, at=(1010, 830), scale=1, copies=(-0.45, 0.7)):
    """push: the value added to z of both copies. at: corner where the two axes meet; copies: z of x_1 and x_2 before the
    push."""
    left, bottom = at
    right = left + 720 * scale
    x0, dx = left + 280 * scale, 78 * scale  # x of z = 0, px per unit of z
    tanh_y, tanh_dy = bottom - 290 * scale, 230 * scale  # y of tanh z = 0, px per unit of tanh z
    top = tanh_y - tanh_dy - 50 * scale  # of the vertical axis
    zs = np.linspace((left + 4 - x0) / dx, (right - 30 - x0) / dx, 161)

    def _x(z):
        return x0 + dx * z

    def _tanh_y(z):
        return tanh_y - tanh_dy * np.tanh(z)

    def _on_tanh(z):
        return P(_x(z), _tanh_y(z))

    def _level(y):
        return DashedLine(P(left, y), P(right - 20, y), dash_length=U(8), stroke_color=LIGHT, stroke_width=1.6)

    def z(copy):
        return copies[copy] + push.get_value()

    def dot(copy, point, radius):
        m = Dot(
            radius=U(radius),
            fill_color=(GREEN_DARK, WHITE)[copy],
            fill_opacity=1,
            stroke_color=GREEN_DARK,
            stroke_width=3.0,
        )
        return m.set_z_index(5).add_updater(lambda m: m.move_to(point(z(copy))))

    def projections():
        g = VGroup()
        for k in (0, 1):
            on_tanh = P(left, _tanh_y(z(k)))
            on_z = P(_x(z(k)), bottom)
            for end, color in ((on_tanh, MUTED), (on_z, LIGHT)):
                g.add(DashedLine(_on_tanh(z(k)), end, dash_length=U(6), stroke_color=color, stroke_width=1.5))
        return g

    def follow(x1, x2):
        """Keep the labels next to the dots."""
        for copy, m in ((0, x1), (1, x2)):
            m.add_updater(lambda m, k=copy: place(m, _x(z(k)) - 26, _tanh_y(z(k)) - 14, "bottom"))

    line_end = (_x(LINE_Z) + 12, tanh_y - tanh_dy * LINE_Z - 6)
    arrow_y = tanh_y - ARROW_HEIGHT * tanh_dy
    cartoon = SimpleNamespace(
        axes=VGroup(
            _axis((left, bottom), (left, top)),
            _axis((left, bottom), (right, bottom)),
        ),
        levels=VGroup(_level(tanh_y - tanh_dy), _level(tanh_y + tanh_dy)),
        tanh=_colored_curve(_on_tanh, zs, 4.4),
        line=DashedLine(  # the linear update, tanh z = z
            P(_x(-LINE_Z), tanh_y + tanh_dy * LINE_Z),
            P(_x(LINE_Z), tanh_y - tanh_dy * LINE_Z),
            dash_length=U(12),
            stroke_color=SLATE,
            stroke_width=3.0,
        ).set_z_index(1),
        dots=VGroup(*[dot(k, _on_tanh, 11) for k in (0, 1)]),
        projections=always_redraw(projections),
        arrow=Arrow(
            P(_x(ARROW_Z[0]), arrow_y),
            P(_x(ARROW_Z[1]), arrow_y),
            buff=0,
            stroke_color=INK,
            stroke_width=3.0,
            tip_length=U(16),
            max_tip_length_to_length_ratio=0.2,
        ),
    )
    return SimpleNamespace(
        **vars(cartoon),
        drawn=list(vars(cartoon).values()),
        follow=follow,
        line_end=line_end,
        arrow_middle=(_x(sum(ARROW_Z) / 2), arrow_y),
        left=left,
        right=right,
        top=top,
        bottom=bottom,
    )
