"""Deck palettes from the flat theme tokens."""
from scenima.theme import *

FONT = BODY
SEC = dict(intro=BLUE, transient=GREEN, sagitta=ORANGE, efh=PLUM, hpo=RED, outro=BLUE)
SYSTEM = {"Lorenz": LORENZ, "Rössler": ROSSLER, "Chen": CHEN, "Hénon": HENON}
CYCLE = [LORENZ, ORANGE, CHEN, RED, PLUM, GREEN, GOLD, SLATE]
