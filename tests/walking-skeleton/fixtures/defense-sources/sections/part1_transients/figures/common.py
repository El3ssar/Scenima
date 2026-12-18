"""Shared by the Part 1 drawings: the section green as leitmotif and the data folder.

Use:  from sections.part1_transients.figures.common import *
"""
from __future__ import annotations

from deck.manim.base import *  # noqa: F401,F403

DATA = section("part1").data

# ── palette ─────────────────────────────────────────────────────────────────────
GREEN = theme.SEC["transient"]    # section colour
GREEN_DARK = "#14544C"
GREEN_LIGHT = "#86CFC2"
WASH_GREY = LIGHT                 # discarded washout data
