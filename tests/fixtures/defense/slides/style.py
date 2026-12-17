"""Colours used by the slides, by name."""

from deck.manim.base import CORE, DRIVEN, MUTED, QUIESCENT  # noqa: F401
from deck.theme import CAPTION, INK, LIGHT, SEC, TEXT  # noqa: F401
from sections.part1_transients.figures.common import GREEN_DARK  # noqa: F401
from sections.part1_transients.figures.graph import Q_TXT as QUIESCENT_TEXT  # noqa: F401  (QUIESCENT is too light)
from sections.part3_efh.figures.common import PLUM, PLUM_DARK, PLUM_LIGHT, PLUM_PALE, VPT_C as SLATE  # noqa: F401
from sections.part4_hpo.figures.common import HPO_DARK as RED_DARK, SYS_C as SYSTEM_COLORS  # noqa: F401

# one per section: motivation, part 1, part 2 (also forecasts), part 4 (also errors); part 3 is PLUM
BLUE, GREEN, ORANGE, RED = SEC["intro"], SEC["transient"], SEC["sagitta"], SEC["hpo"]
RED_LIGHT, RED_PALE = "#D9798A", "#EC9AA5"
GOLD = "#B8860B"
