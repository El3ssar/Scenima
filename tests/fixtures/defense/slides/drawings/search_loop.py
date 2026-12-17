"""The loop of the hyperparameter search: the small drawings of the three parts, the optimiser and the arrows."""

from types import SimpleNamespace

from deck.manim.base import Circle, P, U
from sections.part4_hpo.figures.common import HPO, HPO_PALE
from slides.drawings.curved_arrow import curved_arrow, straight_arrow
from slides.drawings.miniatures import GATE_W, dendrocycle, gate, sagitta


def _moved(m, old, new, scale):
    return m.copy().scale(scale, about_point=P(*old)).shift(P(*new) - P(*old))


def _left(m):
    return m.get_left()[0] * 100 + 960


def _right(m):
    return m.get_right()[0] * 100 + 960


def search_loop(
    sagitta_at=(420, 570),
    reservoir_at=(960, 560),
    gate_at=(1500, 566),
    loop_sagitta_at=(400, 414),
    loop_reservoir_at=(930, 392),
    loop_gate_at=(1490, 396),
    loop_scale=0.85,
    arrows_y=392,
    score_from=(1490, 604.5663),
    optimiser_at=(1212, 672),
    optimiser_radius=54,
):
    """columns: sagitta, reservoir, gate; loop: the same three drawings inside the loop; optimiser; arrows between
    them. driven_at: place of the label "driven", next to a chain of the big drawing; x_data and x_forecast: middles of the upper arrows; theta_at: place of theta.
    *_at: centres of the drawings, big and inside the loop (there loop_scale times as big); arrows_y: height of the
    upper arrows; score_from: where the arrow to the optimiser starts."""
    centres = dict(sagitta=sagitta_at, reservoir=reservoir_at, gate=gate_at)
    stations = dict(sagitta=loop_sagitta_at, reservoir=loop_reservoir_at, gate=loop_gate_at)
    network = dendrocycle(*centres["reservoir"])
    columns = dict(sagitta=sagitta(*centres["sagitta"]), reservoir=network.drawing, gate=gate(*centres["gate"]))
    loop = {k: _moved(m, centres[k], stations[k], loop_scale) for k, m in columns.items()}

    x, y = optimiser_at
    gate_left = stations["gate"][0] - GATE_W * loop_scale / 2
    end = network.ends[5] * loop_scale + stations["reservoir"]  # the lower left driven chain receives theta
    arrows = SimpleNamespace(
        data=straight_arrow(_right(loop["sagitta"]) + 26, _left(loop["reservoir"]) - 22, arrows_y),
        forecast=straight_arrow(_right(loop["reservoir"]) + 22, gate_left - 24, arrows_y),
        score=curved_arrow(score_from, (score_from[0], y), (x + optimiser_radius + 14, y)),
        theta=curved_arrow((x - optimiser_radius - 14, y), (end[0], y), (end[0], end[1] + 16.65), color=HPO, width=3.0),
    )
    optimiser = Circle(radius=U(optimiser_radius), stroke_color=HPO, stroke_width=3.0, fill_color=HPO_PALE, fill_opacity=1)
    return SimpleNamespace(
        columns=SimpleNamespace(**columns),
        loop=SimpleNamespace(**loop),
        arrows=arrows,
        optimiser=optimiser.move_to(P(x, y)).set_z_index(2),
        driven_at=tuple(network.ends[3] + centres["reservoir"] + (22, 4)),
        x_data=(_right(loop["sagitta"]) + _left(loop["reservoir"])) / 2 + 2,
        x_forecast=(_right(loop["reservoir"]) + gate_left) / 2,
        theta_at=((end[0] + x - optimiser_radius) / 2 + 30, y + 36),
    )
