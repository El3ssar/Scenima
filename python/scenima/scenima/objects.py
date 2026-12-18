"""Manim objects with named formula pieces and repeatable sizing."""
from . import manim_base as B
from manim import NORMAL

FORMULAS = []


class parts:
    """A formula piece whose glyphs have names, in drawing order: parts(r"e_k", "e k") -> f.err.e, f.err.k"""

    def __init__(self, tex, glyphs):
        self.tex, self.glyphs = tex, glyphs.split()


def _name(owner, name, m):
    if hasattr(type(owner), name) or name in owner.__dict__:
        raise ValueError(f"a piece cannot be called {name!r} (the name is taken): choose another one")
    object.__setattr__(owner, name, m)


def formula(*one, **pieces):
    """formula(lhs="x", eq="=", rhs="1"): math from named pieces, then f.lhs, f.eq, f.rhs.  formula(r"x=1") when no piece is needed."""
    pieces = pieces or {"whole": one[0]}
    strings = [v.tex if isinstance(v, parts) else v for v in pieces.values()]
    make = lambda size: B.tex(*strings, em=size)
    m = make(33)
    m.names, m.make = list(pieces), lambda **k: make(k.get("size", 33))
    m.made = {}
    for (n, v), sub in zip(pieces.items(), m.submobjects, strict=True):
        _name(m, n, sub)
        if isinstance(v, parts):
            if len(v.glyphs) != len(sub.submobjects):
                raise ValueError(f"{v.tex} has {len(sub.submobjects)} glyphs, but {len(v.glyphs)} names were given")
            for g, x in zip(v.glyphs, sub.submobjects):
                _name(sub, g, x)
    FORMULAS.append(m)
    return m


def text(s):
    """Text drawn on the slide."""
    make = lambda size=26, weight=NORMAL: B.txt(s, size, B.TEXT, weight)
    m = make()
    m.make, m.made = make, {}
    return m
