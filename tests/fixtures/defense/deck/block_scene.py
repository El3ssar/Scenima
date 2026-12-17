"""Entry point for Manim: BLOCK=module:slide."""
import importlib
import os

from deck.stage import SLIDES, Stage

_m, _f = os.environ["BLOCK"].split(":")


importlib.import_module(_m)


class Block(Stage):
    block = staticmethod(next(g for g in SLIDES if g.__name__ == _f))
