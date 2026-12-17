"""The right panel of the echo state network slide: heading, image (sections/motivation/data/panels), symbols, small
print and references under each other."""

import re

from deck.manim.base import *
from deck import plots
from deck.paths import section

ON_BASELINE = set("abcdefhiklmnorstuvwxzABCDEFGHIJKLMNOPRSTUVWXYZ0123456789")
CAP = 0.708  # cap height / em


def _text(s, em, color, weight=NORMAL):
    return Text(s, font="Avenir Next", weight=weight, font_size=avenir_fs(em), color=color, disable_ligatures=True)


def _wrap(s, em, width):
    lines = []
    for word in s.split():
        longer = f"{lines[-1]} {word}" if lines else word
        if lines and _text(longer, em, CITE).width * 100 <= width:
            lines[-1] = longer
        else:
            lines.append(word)
    return lines


def _baseline(t, s):
    bottoms = [g.get_bottom()[1] for c, g in zip(s, t.submobjects) if c in ON_BASELINE]
    return float(np.median(bottoms)) if bottoms else t.get_bottom()[1]


def _tex(*strings, em, colors):
    """Pieces of one LaTeX line; the first, an H outside of the line, marks its baseline and left edge."""
    h, *pieces = Tex(
        r"\llap{H}", *strings, tex_template=TT, tex_environment=None, font_size=FS_PER_EM_PX * em
    ).submobjects
    for m, c in zip(pieces, colors):
        m.set_color(c)
    return h, pieces


def _heading(s, x0, y, width, em=28.0, lead=38.0):
    """Words and $formulas$ on a common baseline, in two balanced lines if too wide."""
    words = []
    for piece in re.split(r"(\$[^$]*\$)", s):
        if piece.startswith("$"):
            h, m = Tex("H", piece, tex_template=TT, font_size=FS_PER_EM_PX * em)
            words.append(m.shift(DOWN * h.get_bottom()[1]).set_color(INTRO))
        else:
            for w in piece.split():
                t = _text(w, em, INTRO, SEMIBOLD)
                words.append(t.shift(DOWN * _baseline(t, w)))
    space = U(0.30 * em)

    def width_of(ws):
        return sum(w.width for w in ws) + space * (len(ws) - 1)

    lines = [words]
    if width_of(words) * 100 > width:
        k = min(range(1, len(words)), key=lambda k: max(width_of(words[:k]), width_of(words[k:])))
        lines = [words[:k], words[k:]]
    g = VGroup()
    for k, line in enumerate(lines):
        x = P(x0, 0)[0]
        for w in line:
            w.shift(np.array([x - w.get_left()[0], P(0, y + CAP * em + k * lead)[1], 0]))
            x = w.get_right()[0] + space
            g.add(w)
    return g, y + (len(lines) - 1) * lead + em


def _picture(name, x0, y, width):
    """A plot of sections/motivation/figures/esn_panels.py."""
    m = ImageMobject(str(plots.make(section("motivation").dir / "figures" / "esn_panels.py", name)))
    m.set_resampling_algorithm(RESAMPLING_ALGORITHMS["nearest" if config.pixel_width >= 3440 else "bicubic"])
    m.width = U(width)
    return place(m, x0, y, "tl")


def _symbols(rows, x0, y):
    """Rows of (symbol, name, colour of the symbol)."""
    g, symbols = VGroup(), VGroup()
    for k, (symbol, name, color) in enumerate(rows):
        box = r"\makebox[3.0em][l]{" + symbol + "}"
        h, (a, b) = _tex(box, name, em=28, colors=(color, TEXT))
        VGroup(a, b).shift(np.array([P(x0, 0)[0] - h.get_right()[0], P(0, y + k * 62)[1] - h.get_bottom()[1], 0]))
        g.add(a, b)
        symbols.add(a)
    return g.shift(RIGHT * (P(x0, 0)[0] - symbols.get_left()[0]))


def _small_print(lines, x0, y):
    g = VGroup()
    for k, s in enumerate(lines):
        h, (m,) = _tex(s, em=21, colors=(CITE,))
        g.add(m.shift(np.array([P(x0, 0)[0] - m.get_left()[0], P(0, y + 36 * k)[1] - h.get_bottom()[1], 0])))
    return g


def _reference(s, x0, y, width, em=21.0, lead=28.0):
    g = VGroup()
    for k, words in enumerate(_wrap(s, em, width)):
        t = _text(words, em, CITE)
        y_k = P(0, y + CAP * em + k * lead)[1]
        g.add(t.shift(np.array([P(x0, 0)[0] - t.get_left()[0], y_k - _baseline(t, words), 0])))
    return g


def esn_panel(heading=None, plot=None, symbols=(), small_print=(), reference=None, at=(1250, 200), width=560):
    """at: top left corner, width: of the picture and of the lines of text (slide px)."""
    g, (x0, y) = Group(), at
    if heading:
        m, y = _heading(heading, x0, y, width)
        g.add(m)
        y += 22
    if plot:
        m = _picture(plot, x0, round(y), width)
        g.add(m)
        y = round(y) + m.height * 100 + 22
    if symbols:
        y += 26
        g.add(_symbols(symbols, x0, y))
        y += (len(symbols) - 1) * 62
    if small_print:
        g.add(_small_print(small_print, x0, y + 74))
    if reference:
        g.add(_reference(reference, x0, y, width))
    return g
