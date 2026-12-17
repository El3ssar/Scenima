"""Label of an axis: words and a symbol; and the line that says where the data come from."""

from deck.manim.base import BOLD, CITE, INK, ITALIC, PI, RIGHT, UP, P, Text, U, VGroup, place, tex, txt
from deck.theme import TEXT


def axis_label(words, symbol, size=24.2, symbol_size=27.5, gap=10, upright=False):
    m = VGroup(txt(words, size, TEXT), tex(symbol, em=symbol_size, color=TEXT)).arrange(RIGHT, buff=U(gap))
    return m.rotate(PI / 2) if upright else m


def source_line(words):
    """Small grey line at the bottom left; α in Times italic (the α of Avenir Next looks like an a)."""
    m = Text(
        words, font="Avenir Next", font_size=0.72 * 26, color=CITE, t2f={"α": "Times New Roman"}, t2s={"α": ITALIC}
    )
    return place(m.move_to(P(0, 972)), 120, 972, "left").set_z_index(6)


def chaos_paper():
    """Own paper (part 1) at the bottom left, the author's name in bold."""
    author = Text("D. Estevez-Moya", font="Avenir Next", weight=BOLD, font_size=0.72 * 26, color=INK)
    rest = Text(
        "et al.,  Transient times and cycle-rich topology in reservoir computing,  Chaos 36, 043104 (2026)",
        font="Avenir Next", font_size=0.72 * 26, color=CITE,
    )
    place(author, 120, 972, "left")
    rest.next_to(author, RIGHT, buff=U(9)).align_to(author, UP)
    return VGroup(author, rest).set_z_index(6)
