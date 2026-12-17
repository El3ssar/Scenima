"""Measured transient time of each input scaling."""

from types import SimpleNamespace

from slides.drawings.synchronisation_graph import SCALINGS, TEXT_COLORS, results
from sections.part1_transients.figures.common import *


def place_heads(table, scaling, measured):
    """Puts the column heads on the columns of the table; measured is a symbol and a word, on one baseline."""
    measured[1].next_to(measured[0], RIGHT, buff=U(8)).align_to(measured[0], DOWN)
    for m, x in zip((scaling, VGroup(*measured)), table.columns):
        place(m, x, table.heads_y, "center")


def synchronisation_table(columns=(1250, 1500), heads_y=712, row_height=42, font_size=26):
    """columns: x of the middle of each; heads_y: y of the middle of the heads; font_size: of the numbers."""
    data = results()
    line_y = heads_y + 26
    rows = VGroup()
    for j, scaling in enumerate(SCALINGS):
        k = f"{scaling:g}"
        cells = (k, f"{data['T_measured'][k]}")
        for words, x in zip(cells, columns):
            cell = tex(words, em=font_size, color=TEXT_COLORS[scaling])
            rows.add(place(cell, x, line_y + row_height * (j + 0.66), "center"))
    rule = Line(P(columns[0] - 60, line_y), P(columns[-1] + 90, line_y), stroke_color=LIGHT, stroke_width=1.6)
    return SimpleNamespace(rule=rule, rows=rows, columns=columns, heads_y=heads_y)
