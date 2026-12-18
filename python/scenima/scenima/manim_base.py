"""Slide coordinates in pixels, 100 px per Manim unit."""
import numpy as np
from manim import *

from . import theme
from .equations import preamble

CX, CY = 960.0, 540.0


def __getattr__(name):
    if name == "CITE":
        return theme.CAPTION
    return getattr(theme, name)


def P(x, y):
    return np.array([(x - CX) / 100.0, (CY - y) / 100.0, 0.0])


def U(v):                       # slide px -> Manim units
    return v / 100.0


def tex(*parts, em=40.0, color=None):
    pre = preamble().split(r"\begin{document}")[0]
    template = TexTemplate(documentclass=r"\documentclass[preview]{standalone}",
                           preamble="\n".join(pre.splitlines()[1:]))
    return MathTex(*parts, tex_template=template, font_size=48 / 49.8 * em).set_color(color or theme.INK)


def avenir_fs(em_px):
    """Manim Text font_size giving an Avenir Next em of `em_px` slide px (cap height 0.708 em)."""
    return 48 * (0.708 * em_px) / 47.2


def txt(s, em=28.0, color=None, weight=NORMAL):
    """Avenir Next text with an em of `em` slide px."""
    return Text(s, font=theme.BODY, weight=weight, font_size=avenir_fs(em), color=color or theme.TEXT, disable_ligatures=True)


def place(m, x, y, anchor="center"):
    """Move mobject so that its anchor ('center', 'left', 'right', 'top', 'tl', ...) is at slide px (x, y)."""
    p = P(x, y)
    if anchor == "center":
        m.move_to(p)
    elif anchor == "left":
        m.shift(p - np.array([m.get_left()[0], m.get_center()[1], 0]))
    elif anchor == "right":
        m.shift(p - np.array([m.get_right()[0], m.get_center()[1], 0]))
    elif anchor == "top":
        m.shift(p - np.array([m.get_center()[0], m.get_top()[1], 0]))
    elif anchor == "bottom":
        m.shift(p - np.array([m.get_center()[0], m.get_bottom()[1], 0]))
    elif anchor == "tl":
        m.shift(p - np.array([m.get_left()[0], m.get_top()[1], 0]))
    elif anchor == "bl":
        m.shift(p - np.array([m.get_left()[0], m.get_bottom()[1], 0]))
    elif anchor == "tr":
        m.shift(p - np.array([m.get_right()[0], m.get_top()[1], 0]))
    elif anchor == "br":
        m.shift(p - np.array([m.get_right()[0], m.get_bottom()[1], 0]))
    else:
        raise ValueError(f"anchor {anchor!r}: use center, left, right, top, bottom, tl, tr, bl or br")
    return m


class Axes2D:
    """Plain axes in slide px, deck style (muted spines, Avenir tick labels).

    box = (x0, y0, w, h) in slide px (y0 = top). xlim / ylim in data units; xlog / ylog for log scales.
    .p(x, y) -> Manim point; .px(x, y) -> slide px; .curve(xs, ys, color, width) -> VMobject polyline;
    .mob is the VGroup of spines, ticks and labels (add it yourself)."""

    def __init__(self, box, xlim, ylim, xlog=False, ylog=False, xticks=(), yticks=(), xtick_labels=None,
                 ytick_labels=None, xlabel=None, ylabel=None, em=22.0, color=None, grid_x=False, grid_y=False):
        color = color or theme.MUTED
        self.x0, self.y0, self.w, self.h = box
        self.xlim, self.ylim, self.xlog, self.ylog = xlim, ylim, xlog, ylog
        g = VGroup()
        bl, br, tl = self.px_raw(0, 0), self.px_raw(1, 0), self.px_raw(0, 1)
        g.add(Line(P(*bl), P(*br), stroke_color=color, stroke_width=2.0))
        g.add(Line(P(*bl), P(*tl), stroke_color=color, stroke_width=2.0))
        for k, v in enumerate(xticks):
            x, y = self.px(v, None)
            g.add(Line(P(x, bl[1]), P(x, bl[1] + 7), stroke_color=color, stroke_width=1.6))
            if grid_x:
                g.add(Line(P(x, bl[1]), P(x, tl[1]), stroke_color="#E3E6EB", stroke_width=1.2).set_z_index(-1))
            lab = (xtick_labels[k] if xtick_labels else self._fmt(v))
            if lab:
                m = self._lab(lab, em, color)
                g.add(place(m, x, bl[1] + 14, "top"))
        for k, v in enumerate(yticks):
            x, y = self.px(None, v)
            g.add(Line(P(bl[0] - 7, y), P(bl[0], y), stroke_color=color, stroke_width=1.6))
            if grid_y:
                g.add(Line(P(bl[0], y), P(br[0], y), stroke_color="#E3E6EB", stroke_width=1.2).set_z_index(-1))
            lab = (ytick_labels[k] if ytick_labels else self._fmt(v))
            if lab:
                m = self._lab(lab, em, color)
                g.add(place(m, bl[0] - 14, y, "right"))
        if xlabel:
            m = self._lab(xlabel, em * 1.1, theme.TEXT)
            g.add(place(m, (bl[0] + br[0]) / 2, bl[1] + 14 + em * 1.6, "top"))
        if ylabel:
            m = self._lab(ylabel, em * 1.1, theme.TEXT)
            g.add(place(m, bl[0] - 14, tl[1] - 10, "bottom"))
        self.mob = g

    @staticmethod
    def _lab(s, em, color):
        if s.startswith("$") and s.endswith("$"):
            return tex(s[1:-1], em=em, color=color)
        return txt(s, em, color)

    @staticmethod
    def _fmt(v):
        if v != 0 and (abs(v) >= 1e4 or abs(v) < 1e-2):
            e = int(np.round(np.log10(abs(v))))
            return f"$10^{{{e}}}$"
        return f"{v:g}"

    def _f(self, v, lim, log):
        a, b = lim
        if log:
            return (np.log10(v) - np.log10(a)) / (np.log10(b) - np.log10(a))
        return (v - a) / (b - a)

    def px_raw(self, fx, fy):
        return (self.x0 + fx * self.w, self.y0 + (1 - fy) * self.h)

    def px(self, x, y):
        fx = self._f(x, self.xlim, self.xlog) if x is not None else 0.0
        fy = self._f(y, self.ylim, self.ylog) if y is not None else 0.0
        return self.px_raw(fx, fy)

    def p(self, x, y):
        return P(*self.px(x, y))

    def curve(self, xs, ys, color=GREEN, width=3.0, smooth_pts=False):
        pts = [self.p(x, y) for x, y in zip(xs, ys)]
        m = VMobject()
        (m.set_points_smoothly if smooth_pts else m.set_points_as_corners)(pts)
        return m.set_stroke(color, width).set_fill(opacity=0)
