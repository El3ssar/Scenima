"""Slide coordinates use the defense deck's 100 pixels per Manim unit."""

from manim import ORIGIN, UL, MathTex, Mobject, Rectangle, Text

WIDTH, HEIGHT = 1920, 1080
PPU = 100


def text(s):
    return Text(s)


def formula(tex):
    return MathTex(tex)


def box(width, height, color):
    return Rectangle(
        width=width / PPU, height=height / PPU,
        stroke_width=0, fill_color=color, fill_opacity=1,
    )


def look(*items, at, size=None, color=None, anchor="top_left"):
    if anchor not in ("top_left", "center"):
        raise ValueError(f"Unknown anchor {anchor!r}")
    x, y = at
    point = ((x - WIDTH / 2) / PPU, (HEIGHT / 2 - y) / PPU, 0)
    for item in items:
        if size is not None:
            if not isinstance(item, (Text, MathTex)):
                raise ValueError("size applies to text and formulas")
            item.font_size = size
        if color is not None:
            item.set_color(color)
        item.move_to(point, aligned_edge=UL if anchor == "top_left" else ORIGIN)


# Each verb defers its final effect until play. Dict insertion order is paint order.
def show(x):
    return lambda visible: visible.setdefault(x, None)


def hide(x):
    return lambda visible: visible.pop(x, None)


def move(x, dx=0, dy=0):
    return lambda visible: x.shift((dx / PPU, -dy / PPU, 0))


class _EndOfStep(Exception):
    pass


class Slide:
    def objects(self):
        pass

    def layout(self):
        pass

    def script(self):
        pass

    def start(self):
        if self._step != -1:
            raise ValueError("Slide already started")
        self._step = 0

    def click(self, name):
        if self._step < 0:
            raise ValueError(f"Missing start() before click {name!r}")
        if self._step == self._target:
            raise _EndOfStep
        self._step += 1

    def play(self, *verbs):
        if self._step < 0:
            raise ValueError("Missing start() before play()")
        for verb in verbs:
            verb(self._visible)

    def state_at(self, step):
        if type(step) is not int or step < 0:
            raise ValueError("Expected a non-negative integer step")
        self.objects()
        objects = {k: v for k, v in vars(self).items() if isinstance(v, Mobject)}
        self.layout()
        self._target = step
        self._step = -1
        self._visible = {}
        try:
            self.script()
        except _EndOfStep:
            pass
        if self._step != step:
            raise ValueError(f"Slide has no step {step}")
        return objects, self._visible
