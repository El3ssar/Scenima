"""Canvas, palette, text helpers and axes of the Manim clips.

Canvas: 1720 x 820 slide px placed at (100, 175) on the 1920 x 1080 slide; 1 Manim unit = 100 slide px.
All coordinates in the drawings are SLIDE px (x right, y down), converted by P().

Rules from the author: no slogans or captions; plain descriptive labels only; no numbers in purely illustrative
drawings; real data (with real numbers) where a result is shown.

Use in a drawing:  from deck.manim.base import *   (also exports manim, numpy as np, json, os, Path)
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
from manim import *  # noqa: F401,F403

from deck import theme
from deck.equations import PREAMBLE
from deck.paths import section  # noqa: F401

# ── canvas ───────────────────────────────────────────────────────────────────
config.frame_width = 17.2
config.frame_height = 8.2
config.background_color = theme.BG
CX, CY = 960.0, 585.0          # slide px of the canvas centre


def P(x, y):
    return np.array([(x - CX) / 100.0, (CY - y) / 100.0, 0.0])


def U(v):                       # slide px -> Manim units
    return v / 100.0


# ── palette ──────────────────────────────────────────────────────────────────
INK, TEXT, MUTED, LIGHT, CITE = theme.INK, theme.TEXT, theme.MUTED, theme.LIGHT, theme.CAPTION
INTRO, ORANGE = theme.SEC["intro"], theme.FORECAST
PALE = "#D5E0EE"
# node roles: on a directed cycle (green), downstream of a cycle (blue), no cycle upstream (grey)
CORE, DRIVEN, QUIESCENT = theme.CLIP_CORE, theme.CLIP_DRIVEN, theme.CLIP_QUIESCENT

# ── text ─────────────────────────────────────────────────────────────────────
# LaTeX with the preamble of the slide equations
_pre = PREAMBLE.split(r"\begin{document}")[0]
_pre = "\n".join(l for l in _pre.splitlines() if not l.startswith(r"\documentclass"))
TT = TexTemplate(documentclass=r"\documentclass[preview]{standalone}", preamble=_pre)
FS_PER_EM_PX = 48.0 / 49.8      # MathTex font_size giving a 10-pt em of 1 slide px (calibrated)


def tex(*parts, em=40.0, color=INK):
    m = MathTex(*parts, tex_template=TT, font_size=FS_PER_EM_PX * em)
    m.set_color(color)
    return m


def label(s, x, y, em=40.0, color=INK):
    return tex(s, em=em, color=color).move_to(P(x, y))


def avenir_fs(em_px):
    """Manim Text font_size giving an Avenir Next em of `em_px` slide px (cap height 0.708 em)."""
    return 48 * (0.708 * em_px) / 47.2


def txt(s, em=28.0, color=TEXT, weight=NORMAL):
    """Avenir Next text with an em of `em` slide px."""
    return Text(s, font="Avenir Next", weight=weight, font_size=avenir_fs(em), color=color, disable_ligatures=True)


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
        raise SystemExit(f"anchor {anchor!r}: use center, left, right, top, bottom, tl, tr, bl or br")
    return m


def cite(s):
    """Small grey citation at the bottom left of the canvas (same place as the Motivation clips)."""
    t = Text(s, font="Avenir Next", font_size=0.72 * 26, color=CITE)
    t.move_to(P(0, 972))
    t.shift(RIGHT * (P(120, 0)[0] - t.get_left()[0]))
    return t.set_z_index(6)


# ── axes in slide px ─────────────────────────────────────────────────────────
class Axes2D:
    """Plain axes in slide px, deck style (muted spines, Avenir tick labels).

    box = (x0, y0, w, h) in slide px (y0 = top). xlim / ylim in data units; xlog / ylog for log scales.
    .p(x, y) -> Manim point; .px(x, y) -> slide px; .curve(xs, ys, color, width) -> VMobject polyline;
    .mob is the VGroup of spines, ticks and labels (add it yourself)."""

    def __init__(self, box, xlim, ylim, xlog=False, ylog=False, xticks=(), yticks=(), xtick_labels=None,
                 ytick_labels=None, xlabel=None, ylabel=None, em=22.0, color=MUTED, grid_x=False, grid_y=False):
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
            m = self._lab(xlabel, em * 1.1, TEXT)
            g.add(place(m, (bl[0] + br[0]) / 2, bl[1] + 14 + em * 1.6, "top"))
        if ylabel:
            m = self._lab(ylabel, em * 1.1, TEXT)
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


def save_json(path: Path, d, **kw):
    """Write a data cache of a figure (path inside the section's data/ folder)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d, indent=1, **kw))
