"""Presenter_Guide.md: static texts of guide/, timing table, HPO tables and the speaker notes of every slide."""
from __future__ import annotations

import re
from pathlib import Path

from deck.keynote import Movie, Slide, Text
from deck.layout import Deck
from deck.paths import GUIDE


def slide_title(s: Slide) -> str:
    texts = [e for e in s.elements if isinstance(e, Text)]
    if "divider" in s.label:
        return "Section: " + next(t.text for t in texts if t.size == 64)
    if s.label == "title":
        return "Title"
    if s.label == "thanks":
        return "Thank you"
    return next((t.text for t in texts if t.size >= 40), s.label)


def movies(s: Slide) -> list[str]:
    return [Path(e.path).name for e in s.elements + [x for st in s.steps for x in st.add] if isinstance(e, Movie)]


def clicks(s: Slide) -> int:
    """A build is a click unless the physical slide before it advances by itself."""
    return sum(1 for a in ([s.auto_next] + [st.auto_next for st in s.steps[:-1]] if s.steps else []) if not a)


def write_guide(deck: Deck, hpo_tables: list[str], out: Path) -> None:
    refs = [str(a) if a == b else f"{a}–{b}" for a, b in deck.numbers()]
    L = ["# Presenter guide — PhD defense\n",
         "*On the Principled Design of Echo State Networks for Chaotic Forecasting* — Daniel Estevez-Moya\n",
         (GUIDE / "intro.md").read_text()]

    L.append("\n## Timing at a glance\n")
    L.append("Keynote numbers are physical slides (builds span several). In presentation mode, type a number and press "
             "Enter to jump there. Times assume about 145 words per minute.\n")
    L.append("| Keynote # | Slide | Clicks | Time | Cumulative |\n|---|---|---|---|---|")
    for k, (s, ref) in enumerate(zip(deck.slides, refs), 1):
        m = re.search(r"⏱\s*([0-9:]+)\s*\(cumulative ([0-9:]+)\)", s.notes)
        L.append(f"| {ref} | S{k:02d} · {slide_title(s)} | {clicks(s)} | {m.group(1) if m else ''} | "
                 f"{m.group(2) if m else ''} |")

    L.append("\n## The HPO campaign in numbers (thesis data, 504 trials per system)\n")
    L += hpo_tables
    L.append("\n## Slide-by-slide script\n")
    L.append("Exactly what is in the Keynote presenter notes. Each `[cN]` paragraph belongs to the N-th click of the "
             "slide and is shown on that build's own physical slide.\n")
    for k, (s, ref) in enumerate(zip(deck.slides, refs), 1):
        L.append(f"### S{k:02d} · {slide_title(s)}  (Keynote {ref})\n")
        mv = movies(s)
        if mv:
            L.append("*Movies:* " + ", ".join(mv) + "\n")
        L.append(s.notes.strip() + "\n")
        for st in s.steps:
            if st.notes:
                L.append(st.notes.strip() + "\n")

    L.append("\n" + (GUIDE / "qa.md").read_text())
    L.append("\n" + (GUIDE / "tech.md").read_text())
    out.write_text("\n".join(L))
