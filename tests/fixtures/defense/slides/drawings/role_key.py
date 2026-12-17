"""Key of the node roles in one line: a dot, the name and the definition of each role."""

from deck.manim.base import UP, Circle, P, U, VGroup, place


def key_entry(name, definition, color):
    dot = Circle(radius=U(11), fill_color=color, fill_opacity=1, stroke_width=0)
    return VGroup(dot, name, definition)


def place_key(*entries, at, gap=37):
    """Next to each other, from the left; at: middle of the left end; gap: px between roles."""
    x, y = at
    baseline = P(0, y + 9)[1]

    def put(words, left):
        place(words, left, y, "left")
        words.shift(UP * (baseline - words[-1].get_bottom()[1]))
        return left + words.width * 100

    for dot, name, definition in entries:
        place(dot, x + 11, y)
        x = put(definition, put(name, x + 33) + 12) + gap
