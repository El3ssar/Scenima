"""fANOVA importance of every hyperparameter, one panel of bars per system (thesis campaign data)."""

from types import SimpleNamespace

from deck.manim.base import MEDIUM, WHITE, ManimColor, VGroup, interpolate_color, place, txt
from deck.stage import box, line
from sections.part4_hpo.campaign import NM, SYS, imp_rank, importances
from sections.part4_hpo.figures.common import INK, LIGHT, MUTED, SYS_C, TEXT


def _text(s, at, size=26, color=TEXT, weight="NORMAL", anchor="left"):
    return place(txt(s, size, color, weight), *at, anchor)


def importance_bars(axis_label):
    """frame, bars (per system) and values; hyperparameters: their names, top to bottom; row_y: heights of the rows (slide
    px)."""
    ROWS = [
        "spectral_radius",
        "input_scaling",
        "leak_rate",
        "ridge_beta",
        "c",
        "d",
        "core_weight",
        "dendritic_weight",
    ]
    table = {(r.system, r.param): float(r.importance) for r in importances().itertuples()}

    def y(i):
        return 350 + 74 * i

    def panel(j):
        return 242 + 392 * j

    bottom = 350 + 7.5 * 74

    frame, bars, values = VGroup(), [], VGroup()
    for j, sy in enumerate(SYS):
        x, colour = panel(j), SYS_C[sy]
        top3 = [p for p, _ in imp_rank(sy, 3)]
        frame.add(_text(NM[sy], (x, 268), 30, colour, MEDIUM), line((x, 350 - 0.62 * 74), (x, bottom)))
        bars.append([])
        for i, k in enumerate(ROWS):
            if k == "d":  # conditional parameter: no importance
                frame.add(_text("n/a", (x + 12, y(i)), 25, LIGHT))
                continue
            v = table[NM[sy], k]
            w = max(430 * v, 1.5)
            pale = interpolate_color(ManimColor(colour), ManimColor(WHITE), 0.75)
            bars[j].append(box((x + 1, y(i)), w, 42, colour if k in top3 else pale, layer=1))
            values.add(_text(f"{v:.3f}", (x + w + 12, y(i)), 25, INK if k in top3 else MUTED).set_z_index(2))

    middle = (panel(0) + panel(3) + 352) / 2
    frame.add(_text(axis_label, (middle, bottom + 52), color=MUTED, anchor="center"))

    return SimpleNamespace(
        frame=frame,
        bars=bars,
        values=values,
        hyperparameters=ROWS,
        row_y=[y(i) for i in range(len(ROWS))],
    )
