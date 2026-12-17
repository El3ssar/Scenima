"""Mean VPT over the (c, d) plane (thesis Fig. 2.12): the triangle of cells, and the same cells against c + d."""

import csv
import json
from types import SimpleNamespace

from matplotlib import colormaps
from matplotlib.colors import to_hex

from sections.part1_transients.figures.common import *

VMIN, VMAX = 3.2425, 6.3745  # limits of the colour bar in the thesis figure
N = 20  # cells per side
HALF = 0.5 / (N - 1)  # half a cell in units of c and d
CELL = 32.0
SIDE = CELL * N
TOP, BOTTOM = 215.0, 215.0 + SIDE
TICKS = [0, 0.25, 0.5, 0.75, 1]
PX_PER_UNIT = SIDE / (1 + 2 * HALF)


def _data():
    rows = csv.DictReader(open(DATA / "cd_heatmap.csv"))
    cells = [
        SimpleNamespace(i=int(r["i"]), j=int(r["j"]), c=float(r["c"]), d=float(r["d"]), vpt=float(r["vpt"]))
        for r in rows
    ]
    return cells, json.loads((DATA / "cd_thesis_numbers.json").read_text())


def _by_diagonal(cells):
    return sorted(cells, key=lambda q: (q.i + q.j, q.i))


def _color(vpt):
    return to_hex(colormaps["viridis"](float(np.clip((vpt - VMIN) / (VMAX - VMIN), 0, 1)))[:3])


def _tick(a, b):
    return Line(P(*a), P(*b), stroke_color=MUTED, stroke_width=1.6)


def _number(s, x, y, anchor):
    return place(txt(s, 22, MUTED), x, y, anchor)


def cd_map(left):
    """cells by diagonals, ticks, color_bar, best_box (best cell), lead (its line), diagonal (c + d = 1); label_at:
    places of the labels c, d, vpt, diagonal, best; px(c, d): place on the slide; px_per_unit; best_vpt, best_c,
    best_d: values."""
    cells, numbers = _data()

    def px(c, d):
        return left + (c + HALF) * PX_PER_UNIT, TOP + (1 + HALF - d) * PX_PER_UNIT

    squares = VGroup(
        *[
            Square(side_length=U(CELL), fill_color=col, fill_opacity=1, stroke_color=col, stroke_width=0.6).move_to(
                P(*px(q.c, q.d))
            )
            for q in _by_diagonal(cells)
            for col in [_color(q.vpt)]
        ]
    ).set_z_index(1)

    ticks = VGroup()
    for v in TICKS:
        x, y = px(v, v)
        ticks.add(_tick((x, BOTTOM), (x, BOTTOM + 7)), _number(f"{v:g}", x, BOTTOM + 14, "top"))
        ticks.add(_tick((left - 7, y), (left, y)), _number(f"{v:g}", left - 14, y, "right"))

    near, far = 0.6 * HALF, 1 + 1.4 * HALF  # along the outer corners of the cells
    diagonal = DashedLine(
        P(*px(near, far)), P(*px(far, near)), dash_length=U(14), dashed_ratio=0.55, stroke_color=INK, stroke_width=3.0
    ).set_z_index(2)

    xb, strips = left + SIDE + 36, 128
    height = SIDE / strips
    color_bar = VGroup(
        *[
            Rectangle(
                width=U(26),
                height=U(height + 0.4),
                fill_color=_color(VMIN + (k + 0.5) / strips * (VMAX - VMIN)),
                fill_opacity=1,
                stroke_width=0,
            ).move_to(P(xb + 13, BOTTOM - (k + 0.5) * height))
            for k in range(strips)
        ]
    )
    for v in (3.5, 4.0, 4.5, 5.0, 5.5, 6.0):
        y = BOTTOM - (v - VMIN) / (VMAX - VMIN) * SIDE
        color_bar.add(_tick((xb + 26, y), (xb + 32, y)), _number(f"{v:.1f}", xb + 38, y, "left"))

    best = max(cells, key=lambda q: q.vpt)
    x, y = px(best.c, best.d)
    best_box = Square(side_length=U(CELL + 4), stroke_color=INK, stroke_width=4.0, fill_opacity=0)
    best_box.move_to(P(x, y)).set_z_index(3)
    corner = (CELL + 4) / 2 + 2
    lead = Line(P(x + corner, y - corner), P(left + 432, TOP + 132), stroke_color=INK, stroke_width=2.0)

    return SimpleNamespace(
        cells=squares,
        ticks=ticks,
        color_bar=color_bar,
        diagonal=diagonal,
        best_box=best_box,
        lead=lead,
        label_at=SimpleNamespace(
            c=(left + 320, BOTTOM + 49.2),
            d=(left - 66, TOP + 320),
            vpt=(left + 784, TOP + 320),
            diagonal=(left + 430.96, TOP + 354.96),
            best=(left + 440, TOP + 70),
        ),
        px=px,
        px_per_unit=PX_PER_UNIT,
        best_vpt=numbers["best_vpt"],
        best_c=numbers["best_c"],
        best_d=numbers["best_d"],
    )


def cd_profile():
    """The same cells against c + d: axes, dots (same order as the cells of the map), band (min to max), mean (its
    curve), mean_dots; px(x, y): place on the slide; vpt_corner, vpt_diagonal: values at the two ends."""
    cells, numbers = _data()
    profile = numbers["profile"]
    ax = Axes2D((1170, TOP, 600, SIDE), (-0.04, 1.04), (3.0, 6.7), xticks=TICKS, yticks=[3, 4, 5, 6], grid_y=True)

    rng = np.random.default_rng(0)
    x = {(q.i, q.j): (q.i + q.j) / (N - 1) + (rng.uniform(-0.012, 0.012) if q.i + q.j else 0) for q in cells}
    dots = VGroup(
        *[
            Circle(radius=U(6), fill_color=_color(q.vpt), fill_opacity=1, stroke_color=WHITE, stroke_width=1.2).move_to(
                ax.p(x[q.i, q.j], q.vpt)
            )
            for q in _by_diagonal(cells)
        ]
    ).set_z_index(3)

    xs = [q["c_plus_d"] for q in profile]
    means = [q["mean"] for q in profile]
    top = [ax.p(v, q["max"]) for v, q in zip(xs, profile)]
    bottom = [ax.p(v, q["min"]) for v, q in zip(xs, profile)]
    band = Polygon(*top, *bottom[::-1], fill_color=GREEN_LIGHT, fill_opacity=0.35, stroke_width=0).set_z_index(1)
    mean_dots = VGroup(
        *[
            Circle(radius=U(7), fill_color=INK, fill_opacity=1, stroke_color=WHITE, stroke_width=1.8).move_to(
                ax.p(v, m)
            )
            for v, m in zip(xs, means)
        ]
    ).set_z_index(5)

    return SimpleNamespace(
        axes=ax.mob,
        dots=dots,
        band=band,
        mean=ax.curve(xs, means, color=INK, width=3.4).set_z_index(4),
        mean_dots=mean_dots,
        px=ax.px,
        vpt_corner=numbers["vpt_corner_c0_d0"],
        vpt_diagonal=numbers["mean_vpt_diagonal_cd_eq_1"],
    )
