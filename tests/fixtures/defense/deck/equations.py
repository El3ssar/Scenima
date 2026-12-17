"""LaTeX equations of the slides (newtxsf sans math) as vector PDFs.

The blocks use equation(name, latex) of deck/statics.py. `Equations.eq(name, x, y, scale)` is an Image sized so that 1 LaTeX pt == `scale` slide px, which keeps the math type
size consistent across slides (scale 3.2 ≈ 32 pt body text). `render()` typesets only
equations whose LaTeX source changed are typeset again (assets/eq/sources.json holds the hash of the source of
each PDF).
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

from deck import theme
from deck.keynote import Image
from deck.paths import BUILD, Section

COLOURS = [     # xcolor name -> theme colour, one list per preamble line
    dict(ink=theme.INK, txt=theme.TEXT, mut=theme.MUTED),
    dict(intro=theme.SEC["intro"], tra=theme.SEC["transient"], sag=theme.SEC["sagitta"]),
    dict(efh=theme.SEC["efh"], hpo=theme.SEC["hpo"], core=theme.FIG_CORE),
    dict(den=theme.FIG_DENDRITE, qui=theme.FIG_QUIESCENT, fc=theme.FORECAST),
]


def _definecolors() -> str:
    return "".join("".join(rf"\definecolor{{{name}}}{{HTML}}{{{c[1:]}}}" for name, c in line.items()) + "\n"
                   for line in COLOURS)


PREAMBLE = r"""\documentclass[border=1.5pt]{standalone}
\usepackage{amsmath,amssymb,bm}
\usepackage[T1]{fontenc}
\usepackage{tgadventor}
\renewcommand{\familydefault}{\sfdefault}
\usepackage[scaled=1]{newtxsf}
\DeclareSymbolFont{operators}{T1}{qag}{m}{n}
\SetMathAlphabet{\mathrm}{normal}{T1}{qag}{m}{n}
\DeclareMathAlphabet{\mathbf}{T1}{qag}{b}{n}
\DeclareMathAlphabet{\mathsf}{T1}{qag}{m}{n}
\usepackage{xcolor}
""" + _definecolors() + r"""\newcommand{\vx}{\mathbf{x}}\newcommand{\vu}{\mathbf{u}}\newcommand{\vy}{\mathbf{y}}\newcommand{\vz}{\mathbf{z}}
\newcommand{\W}{\mathbf{W}}\newcommand{\ap}{a_{\perp}}
\begin{document}\color{ink}"""


def pdf_size_pt(pdf: Path) -> tuple[float, float]:
    out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    m = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", out)
    return float(m.group(1)), float(m.group(2))


class Equations:
    def __init__(self, section: Section, eqs: dict[str, str]):
        self.section, self.eqs, self.dir = section, eqs, section.eq

    def pdf(self, name: str) -> Path:
        return self.dir / f"{name}.pdf"

    def render(self) -> None:
        stamp = self.dir / "sources.json"
        done = json.loads(stamp.read_text()) if stamp.exists() else {}
        work = BUILD / "eq" / self.section.folder
        for name, body in self.eqs.items():
            tex = PREAMBLE + body + r"\end{document}"
            key = hashlib.sha1(tex.encode()).hexdigest()
            if self.pdf(name).exists() and done.get(name) == key:
                continue
            work.mkdir(parents=True, exist_ok=True)
            self.dir.mkdir(parents=True, exist_ok=True)
            (work / f"{name}.tex").write_text(tex)
            r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"{name}.tex"],
                               cwd=work, capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(f"LaTeX failed for {name}:\n{r.stdout[-1500:]}")
            (work / f"{name}.pdf").replace(self.pdf(name))
            done[name] = key
            stamp.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n")
            print(f"typeset {self.section.id}/{name}")

    def size(self, name: str, scale: float = 3.4) -> tuple[float, float]:
        """(width, height) of the equation in slide px."""
        w, h = pdf_size_pt(self.pdf(name))
        return w * scale, h * scale

    def eq(self, name: str, x: float, y: float, scale: float = 3.4) -> Image:
        """Equation with its top-left corner at (x, y)."""
        return Image(self.pdf(name), x, y, w=self.size(name, scale)[0])

    def left(self, name: str, x: float, cy: float, scale: float = 3.4) -> Image:
        """Equation with its left edge at x and its vertical centre at cy."""
        return self.eq(name, x, cy - self.size(name, scale)[1] / 2, scale)

    def centred(self, name: str, top: float, scale: float = 3.4) -> Image:
        """Equation centred horizontally on the slide, top edge at `top`."""
        return self.eq(name, (1920 - self.size(name, scale)[0]) / 2, top, scale)
