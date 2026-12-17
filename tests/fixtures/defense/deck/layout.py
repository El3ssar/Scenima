"""Slide layout: the Deck (list of slides, progress rings, timing) and the building blocks of a slide.

deck/blocks.py turns every slide block into a Slide with them. Slide coordinates are px on 1920 x 1080.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from PIL import Image as PILImage, ImageDraw, ImageFont

from deck.keynote import Image, Slide, Text
from deck.paths import BUILD, SHARED
from deck.theme import BG, CAPTION, GRID, INK, SEC, TAG, TEXT

WPM = 145  # speaking rate assumed for the timing headers


def bar(topic: str) -> Path:
    return SHARED / f"bar_{topic}.png"


def footer(topic: str) -> Path:
    return SHARED / f"footer_{topic}.png"


RING_AT, RING_W = (1778, 1030), 40          # centred on (1798, 1050): the height of the footer text


def ring(topic: str, k: int, n: int, number: int | None = None) -> Path:
    """Progress ring of a section: k of n steps done, with the number of the slide inside. Drawn once and kept."""
    style = f"{SEC[topic]}{GRID}{CAPTION}{BG}{RING_W}".replace("#", "")
    out = BUILD / "rings" / f"ring_{topic}_{k}_{n}_{number or 0}_{style}.png"
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        f, z = 8, RING_W * 8
        im = PILImage.new("RGBA", (2 * z, 2 * z), (0, 0, 0, 0))
        d, c, r, w = ImageDraw.Draw(im), z, 15 * 2 * f, 4 * 2 * f
        d.ellipse((c - r - w / 2, c - r - w / 2, c + r + w / 2, c + r + w / 2), fill=GRID)
        d.ellipse((c - r + w / 2, c - r + w / 2, c + r - w / 2, c + r - w / 2), fill=BG if number else (0, 0, 0, 0))   # opaque: the ring of the press before stays underneath
        if k:
            for i in range(720 * k // n + 1):           # round ends: the line is stamped, dot by dot
                t = math.radians(-90 + i / 2)
                x, y = c + r * math.cos(t), c + r * math.sin(t)
                d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=SEC[topic])
        if number:
            font = ImageFont.truetype("/System/Library/Fonts/Avenir Next.ttc", 11 * 2 * f, index=2)
            d.text((c, c), str(number), fill=CAPTION, font=font, anchor="mm")
        im.resize((z, z), PILImage.LANCZOS).save(out)
    return out


# ── speaker notes ────────────────────────────────────────────────────────────
def spoken(*paras: str) -> str:
    """Speaker notes: the ⏱ header (filled in by Deck.finish) + paragraphs."""
    return "⏱ 0:00 (cumulative 0:00)\n\n" + "\n\n".join(p.strip() for p in paras if p)


def tail(text: str, bridge: str | None = None, not_spoken: str | None = None) -> str:
    """Note text with the bridge to the next slide and the NOT SPOKEN material (numbers, prepared answers)."""
    parts = [text.strip()]
    if bridge:
        parts.append("→ BRIDGE: " + bridge)
    if not_spoken:
        parts.append("▸ NOT SPOKEN — " + not_spoken)
    return "\n\n".join(parts)


def spoken_words(s: Slide) -> int:
    """Words the presenter says on a slide: all [cN] paragraphs and the bridge, without the NOT SPOKEN parts."""
    txt = "\n\n".join([s.notes] + [st.notes or "" for st in s.steps])
    txt = re.sub(r"▸ NOT SPOKEN[^\n]*(\n(?!\[c)[^\n]*)*", "", txt)
    txt = re.sub(r"OPTIONAL —[^\n]*", "", txt)
    txt = re.sub(r"⏱[^\n]*", "", txt)
    txt = re.sub(r"\[c\d\]|→ BRIDGE:", "", txt)
    return len(txt.split())


# ── the deck ─────────────────────────────────────────────────────────────────
class Deck:
    def __init__(self):
        self.slides: list[Slide] = []

    def add(self, slide: Slide) -> Slide:
        self.slides.append(slide)
        return slide

    def content(self, topic: str, title: str, notes: str, settings: str | None = None) -> Slide:
        """Standard slide: section tag, title, optional settings line, footer with the progress ring."""
        s = Slide(notes=notes, label=title[:60])
        s.add(Image(footer(topic), 0, 1016, w=1920))
        self.add_ring(s, topic)
        s.add(Image(bar(topic), 100, 52, w=44))
        s.add(Text(TAG[topic], 156, 31, 1200, size=20, color=SEC[topic], font="demi"))
        s.add(Text(title, 94, 62, 1740, size=44, color=INK, font="demi"))
        if settings:
            s.add(Text(settings, 96, 128, 1730, size=22, color=CAPTION))
        return self.add(s)

    def add_ring(self, s: Slide, topic: str) -> None:
        s.topic, s.rings = topic, [s.add(Image(ring(topic, 0, 1), *RING_AT, w=RING_W, additive=False))]

    def divider(self, topic: str, number: str, title: str, question: str, notes: str) -> Slide:
        """Opening slide of a part."""
        s = Slide(notes=notes, label=f"divider {title}", transition="dissolve", duration=0.8)
        s.add(Image(footer(topic), 0, 1016, w=1920))
        self.add_ring(s, topic)
        if not number:                                  # a title alone
            s.add(Image(bar(topic), 104, 400, w=120))
            s.add(Text(title, 96, 440, 1600, size=110, color=INK, font="demi"))
            return self.add(s)
        s.add(Text(number, 92, 250, 600, size=190, color=SEC[topic], font="bold"))
        s.add(Image(bar(topic), 104, 540, w=120))
        s.add(Text(title, 96, 580, 1600, size=64, color=INK, font="demi"))
        s.add(Text(question, 100, 700, 1450, size=32, color=TEXT, em_color=SEC[topic]))
        return self.add(s)

    def finish(self) -> None:
        """Set the ⏱ headers and the progress rings (once all slides are in)."""
        self._retime()
        self._set_rings()

    def _set_rings(self) -> None:
        """Ring k / n on the k-th press of a section; skipped slides and automatic advances do not count."""
        with_ring = [s for s in self.slides if s.rings]
        number = {id(s): i for i, s in enumerate(self.slides, 1)}     # number of every slide in the deck
        for topic in {s.topic: 0 for s in with_ring}:
            shown = [s for s in with_ring if s.topic == topic]
            presses = lambda s: [0] + [int(not before.auto_next) for before in [s, *s.steps][:-1]]
            n = sum(1 + sum(presses(s)) for s in shown if not s.skipped)
            k = 0
            for s in shown:
                for j, p in enumerate(presses(s)):
                    k += 0 if s.skipped else (1 if j == 0 else p)
                    if j == 0:
                        s.rings[0].path = ring(topic, k, max(n, 1), number[id(s)])
                        continue
                    # the ring of the click before stays underneath, otherwise the ring blinks in a Magic Move
                    s.rings.append(Image(ring(topic, k, max(n, 1), number[id(s)]), *RING_AT, w=RING_W, additive=False))
                    s.steps[j - 1].add.append(s.rings[-1])
                    if j > 1:
                        s.steps[j - 1].remove.append(s.rings[-3])

    def numbers(self) -> list[tuple[int, int]]:
        """(first, last) Keynote slide number of every slide (each step is a Keynote slide of its own)."""
        out, k = [], 1
        for s in self.slides:
            out.append((k, k + len(s.steps)))
            k += 1 + len(s.steps)
        return out

    def _retime(self) -> None:
        """Each slide's ⏱ header from its spoken word count at WPM (rounded to 5 s) and the running total; skipped
        (optional) slides keep their time but do not count."""
        total = 0
        for s in self.slides:
            if not re.search(r"⏱\s*~?\d+:\d\d", s.notes):
                continue
            sec = max(10, int(round(spoken_words(s) / WPM * 60 / 5) * 5))
            if not s.skipped:
                total += sec
            stamp = f"⏱ {sec // 60}:{sec % 60:02d} (cumulative {total // 60}:{total % 60:02d})"
            s.notes = re.sub(r"⏱\s*~?[0-9:]+\s*\(cumulative [0-9:]+\)", stamp, s.notes, count=1)


# ── pieces of a slide ────────────────────────────────────────────────────────
def lines_needed(text: str, w: float, size: float) -> int:
    plain = text.replace("**", "").replace("``", "")
    per_line = max(8, int(w / (size * 0.46)))
    return sum(max(1, math.ceil(len(par) / per_line)) for par in plain.split("\n"))


def bullets(items, x, y, w, size=26, color=TEXT, dot=None, em=INK, gap=0.45) -> list[Text]:
    out, cy = [], y
    for it in items:
        out += [Text("•", x, cy, size * 1.2, size=size, color=dot or INK, font="demi"),
                Text(it, x + size * 1.05, cy, w - size * 1.05, size=size, color=color, em_color=em)]
        cy += lines_needed(it, w - size * 1.05, size) * size * 1.42 + gap * size + 6
    return out


def card(x, y, w, head, body, topic, head_size=27, body_size=22) -> list:
    """Accent bar, heading in the section colour, body text."""
    return [Image(bar(topic), x, y, w=56),
            Text(head, x, y + 14, w, size=head_size, color=SEC[topic], font="demi"),
            Text(body, x, y + 14 + head_size * 1.6, w, size=body_size, color=TEXT, em_color=INK)]


CLIP_BOX = (100, 175, 1720)     # x, y, width of a Manim clip (canvas 1720 x 820 slide px)
