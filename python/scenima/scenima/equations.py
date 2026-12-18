"""Math typography from the defense deck."""
from . import theme


def _definecolors():
    tokens = dict(ink="INK", txt="TEXT", mut="MUTED", intro="BLUE", tra="GREEN",
                  sag="ORANGE", efh="PLUM", hpo="RED", core="FIG_CORE",
                  den="FIG_DENDRITE", qui="FIG_QUIESCENT", fc="FORECAST")
    return "".join(rf"\definecolor{{{name}}}{{HTML}}{{{getattr(theme, token)[1:]}}}" + "\n"
                   for name, token in tokens.items() if token in theme.__all__)


def preamble():
    return r"""\documentclass[border=1.5pt]{standalone}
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
