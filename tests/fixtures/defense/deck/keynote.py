"""Programmatic Keynote deck builder (Python -> AppleScript -> Keynote Creator Studio).

A Slide is a list of elements plus optional *steps*. Every step is materialised as a duplicate of the
previous slide (so Keynote's Magic Move can match the objects) with elements added, faded, moved or
removed; the transition into a step is Magic Move unless the step says otherwise. This is how the
deck gets click-by-click builds, since Keynote's AppleScript dictionary has no per-object build animations.

Coordinates are slide pixels on a 1920x1080 canvas, origin top-left.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from deck.paths import BUILD, ROOT
from deck.theme import ERROR, KEYNOTE_FONT as FONT, TEXT

APP = "Keynote Creator Studio"


def rgb(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "{%d, %d, %d}" % (r * 257, g * 257, b * 257)


def q(s: str) -> str:
    """AppleScript string literal (newlines become `return`)."""
    parts = s.replace("\\", "\\\\").replace('"', '\\"').split("\n")
    return " & return & ".join(f'"{p}"' for p in parts) if len(parts) > 1 else f'"{parts[0]}"'


# ── elements ─────────────────────────────────────────────────────────────────
@dataclass(eq=False)
class Text:
    text: str
    x: float
    y: float
    w: float
    size: float = 28
    color: str = TEXT
    font: str = "regular"
    # **span** -> `em_font` + `em_color`; ``span`` -> mono
    em_color: str | None = None
    em_font: str = "demi"
    opacity: int = 100
    kind: str = "text item"

    def plain_and_spans(self):
        spans, out, i = [], [], 0
        for m in re.finditer(r"\*\*(.+?)\*\*|``(.+?)``", self.text):
            out.append(self.text[i:m.start()])
            start = sum(len(p) for p in out)
            body = m.group(1) if m.group(1) is not None else m.group(2)
            out.append(body)
            spans.append((start + 1, start + len(body), "em" if m.group(1) is not None else "mono"))
            i = m.end()
        out.append(self.text[i:])
        return "".join(out), spans


@dataclass(eq=False)
class Image:
    path: str | Path
    x: float
    y: float
    w: float | None = None
    h: float | None = None
    opacity: int = 100
    kind: str = "image"
    additive: bool = True       # False: left out of make_builds_additive


@dataclass(eq=False)
class Movie:
    path: str | Path
    x: float
    y: float
    w: float | None = None
    h: float | None = None
    loop: bool = False
    opacity: int = 100
    kind: str = "movie"
    source: str | Path | None = None     # the script that draws it, for so many seconds
    seconds: float | None = None
    autoplay: bool = False      # starts when the page appears, not at a press


@dataclass
class Step:
    add: list = field(default_factory=list)
    fade: dict = field(default_factory=dict)      # element -> opacity
    move: dict = field(default_factory=dict)      # element -> (x, y)
    resize: dict = field(default_factory=dict)    # element -> width
    remove: list = field(default_factory=list)
    notes: str | None = None
    duration: float = 0.6
    instant: bool = False   # no transition into this step (set for swaps that cannot be made additive)
    transition: str | None = None  # explicit Keynote transition into this step (e.g. "dissolve"); overrides magic move/instant
    smooth: bool = False    # chained movies (end frame == next start frame): keep Magic Move, never force instant
    auto_next: float | None = None  # advance automatically to the next physical slide this many seconds after it shows


@dataclass
class Slide:
    elements: list = field(default_factory=list)
    notes: str = ""
    transition: str = "dissolve"
    duration: float = 0.6
    steps: list = field(default_factory=list)
    skipped: bool = False
    label: str = ""
    rings: list = field(default_factory=list)       # progress rings, one per physical slide
    topic: str = ""
    auto_next: float | None = None  # as Step.auto_next, for the slide's first physical slide

    def add(self, *els):
        self.elements.extend(els)
        return els[0] if len(els) == 1 else els

    def step(self, **kw):
        st = Step(**kw)
        self.steps.append(st)
        return st


# ── additive builds ───────────────────────────────────────────────────────────
# A build that swaps a figure for its next version (same position and width) would make Magic Move cross-fade
# the whole image, so everything the two versions share dims and comes back. Instead the earlier image stays and
# a transparent overlay holding only the changed pixels is added on top; Magic Move then fades in just the new
# content. If the next version removes or lightens existing content, the swap is kept.
DELTA_DIR = BUILD / "delta"


def _delta_png(prev: str | Path, nxt: str | Path):
    """Path of the overlay that turns prev into nxt, 'same' if identical, None if nxt is not additive."""
    import numpy as np
    from PIL import Image as PImage
    pa, pb = _resolve(prev), _resolve(nxt)
    if not (pa.exists() and pb.exists()):
        return None
    key = hashlib.sha1(f"{pa}:{pa.stat().st_mtime_ns}|{pb}:{pb.stat().st_mtime_ns}".encode()).hexdigest()[:16]
    out = DELTA_DIR / f"{pb.stem}__over__{pa.stem}__{key}.png"
    if out.exists():
        return str(out)
    a = np.asarray(PImage.open(pa).convert("RGBA")).astype(np.int16)
    b = np.asarray(PImage.open(pb).convert("RGBA")).astype(np.int16)
    if a.shape != b.shape:
        return None
    changed = np.abs(a - b).max(axis=2) > 3
    if not changed.any():
        return "same"
    ink = a[..., 3] > 25
    bad = changed & ink & (b[..., 3] < 230)
    if bad.sum() > 0:
        return None
    # opaque figures: dark content turning light means something was erased, not added
    la = a[..., :3].mean(axis=2) * (a[..., 3] / 255) + 255 * (1 - a[..., 3] / 255)
    lb = b[..., :3].mean(axis=2) * (b[..., 3] / 255) + 255 * (1 - b[..., 3] / 255)
    dark = la < 200
    if (changed & dark & (lb > 240)).sum() > 0:
        return None
    d = np.zeros_like(b)
    d[changed] = b[changed]
    DELTA_DIR.mkdir(parents=True, exist_ok=True)
    PImage.fromarray(d.astype(np.uint8), "RGBA").save(out)
    return str(out)


def make_builds_additive(slide: "Slide", log=None) -> None:
    """Rewrite image swaps in the slide's steps into base-plus-overlay builds (see DELTA_DIR)."""
    groups: dict[int, list] = {}
    for st in slide.steps:
        new_remove, new_add = [], list(st.add)
        for r in st.remove:
            members = groups.get(id(r), [r])
            partner = None
            if r.kind == "image" and r.additive and str(r.path).lower().endswith(".png"):
                for a in new_add:
                    if (a.kind == "image" and a.additive and str(a.path).lower().endswith(".png") and (a.x, a.y, a.w) == (r.x, r.y, r.w)
                            and a is not r):
                        partner = a
                        break
            if partner is None:
                new_remove += members
                continue
            dp = _delta_png(r.path, partner.path)
            if dp is None:  # content is replaced, not added: swap instantly so nothing shared fades
                new_remove += members
                st.instant = st.instant or not st.smooth
                continue
            i = new_add.index(partner)
            if dp == "same":
                new_add.pop(i)
                groups[id(partner)] = members
            else:
                over = Image(dp, partner.x, partner.y, w=partner.w)
                new_add[i] = over
                groups[id(partner)] = members + [over]
            if log:
                log(f"  additive build: {Path(r.path).name} → {Path(partner.path).name}")
        st.remove, st.add = new_remove, new_add
        # replacing one picture or movie by another in the same area: switch instantly, never cross-fade
        def box(e):
            w = e.w or 0
            return e.x, e.y, e.x + w, e.y + 0.4 * w
        if st.smooth:
            continue
        gone = [e for e in st.remove if e.kind in ("image", "movie") and e.w and e.w > 300]
        new = [e for e in st.add if e.kind in ("image", "movie") and e.w and e.w > 300]
        for g in gone:
            for n in new:
                a, b = box(g), box(n)
                if min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1]):
                    st.instant = True


# ── AppleScript generation ───────────────────────────────────────────────────
class _State:
    """Tracks per-class indices of elements on the slide currently being edited."""

    def __init__(self):
        self.order = {"text item": [], "image": [], "movie": []}

    def ref(self, el):
        lst = self.order[el.kind]
        return f"{el.kind} {lst.index(el) + 1} of s"

    def added(self, el):
        self.order[el.kind].append(el)

    def removed(self, el):
        self.order[el.kind].remove(el)


def _resolve(path: str | Path) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def _missing_placeholder(el) -> Text:
    return Text(f"[missing: {Path(el.path).name}]", el.x, el.y, el.w or 600, size=22, color=ERROR,
                font="medium")


GREEK = {"α": ("LucidaGrande", "LucidaGrande-Bold"), "τ": ("TimesNewRomanPSMT", "TimesNewRomanPS-BoldMT")}


def _emit_add(el, st: _State, lines: list[str]):
    if el.kind in ("image", "movie"):
        p = _resolve(el.path)
        if not p.exists():
            ph = _missing_placeholder(el)
            el.__dict__["_placeholder"] = ph
            _emit_add(ph, st, lines)
            return
        props = [f'file:POSIX file {q(str(p))}', f"position:{{{int(el.x)}, {int(el.y)}}}"]
        if el.w:
            props.append(f"width:{int(el.w)}")
        if el.h and not el.w:
            props.append(f"height:{int(el.h)}")
        lines.append(f"set e to make new image with properties {{{', '.join(props)}}}")
        if el.w and el.h:
            lines.append(f"set height of e to {int(el.h)}")
        # Keynote sometimes nudges a new image/movie by a few px (seen: a movie at x 96 instead of 100): pin it
        lines.append(f"set position of e to {{{int(el.x)}, {int(el.y)}}}")
        if el.kind == "movie":
            lines.append(f"set repetition method of e to {'loop' if el.loop else 'none'}")
            lines.append("set movie volume of e to 0")
        if el.opacity != 100:
            lines.append(f"set opacity of e to {el.opacity}")
        st.added(el)
        return
    plain, spans = el.plain_and_spans()
    lines.append(
        f"set e to make new text item with properties {{object text:{q(plain)}, "
        f"position:{{{int(el.x)}, {int(el.y)}}}, width:{int(el.w)}}}")
    lines.append(f"set font of object text of e to {q(FONT.get(el.font, el.font))}")
    lines.append(f"set size of object text of e to {el.size}")
    lines.append(f"set color of object text of e to {rgb(el.color)}")
    for a, b, kind in spans:
        if kind == "em":
            lines.append(f"set font of characters {a} thru {b} of object text of e to {q(FONT.get(el.em_font, el.em_font))}")
            if el.em_color:
                lines.append(f"set color of characters {a} thru {b} of object text of e to {rgb(el.em_color)}")
        else:
            lines.append(f"set font of characters {a} thru {b} of object text of e to {q(FONT['mono'])}")
    # Avenir Next has no Greek; the fallback draws α as a single-storey "ɑ" that reads as "a", and τ as a small "T".
    # These two get another font (bold variant inside bold text or **em** spans).
    bold_base = el.font in ("demi", "bold")
    for k, ch in enumerate(plain, 1):
        if ch in GREEK:
            in_em = any(a <= k <= b and kind == "em" for a, b, kind in spans)
            bold = bold_base or (in_em and el.em_font in ("demi", "bold"))
            lines.append(f"set font of character {k} of object text of e to {q(GREEK[ch][bold])}")
    # keep the requested position (Keynote can re-anchor after the text grows)
    lines.append(f"set position of e to {{{int(el.x)}, {int(el.y)}}}")
    if el.opacity != 100:
        lines.append(f"set opacity of e to {el.opacity}")
    st.added(el)


def _target(el):
    return el.__dict__.get("_placeholder", el)


# The document the builder writes to, addressed by id: "front document" follows whatever window is in front, and
# another Keynote document coming to the front mid-build would receive slides.
_DOC = {"ref": "front document"}


def slide_script(slide: Slide, first: bool, at: int | None = None) -> str:
    """Make the slide and its steps at the end of the document, or (`at`) so that the first becomes slide `at`."""
    L = [f'tell application "{APP}"', f"set d to {_DOC['ref']}"]
    if at:
        L += [f"if {at} > (count of slides of d) then",
              'set s to make new slide at end of slides of d with properties {base layout:slide layout "Blank" of d}',
              "else",
              f'set s to make new slide at before slide {at} of d with properties {{base layout:slide layout "Blank" of d}}',
              "end if", f"set s to slide {at} of d"]
    elif first:
        L += ["set s to slide 1 of d", 'set base layout of s to slide layout "Blank" of d']
    else:
        L += ['set s to make new slide at end of slides of d with properties {base layout:slide layout "Blank" of d}']
    L += ["tell s"]
    st = _State()
    body = []
    for el in slide.elements:
        _emit_add(el, st, body)
    L += body + ["end tell"]
    L.append(f"set presenter notes of s to {q(slide.notes)}")
    first_tr = (slide.steps[0].transition or ("no transition effect" if slide.steps[0].instant else "magic move")) if slide.steps else slide.transition
    first_dur = slide.steps[0].duration if slide.steps else slide.duration
    auto0 = "true" if slide.auto_next else "false"
    L.append(f"set transition properties of s to {{transition effect:{first_tr}, transition duration:{first_dur}, "
             f"automatic transition:{auto0}, transition delay:{slide.auto_next or 0}}}")
    for k, stp in enumerate(slide.steps):
        if at:
            L += [f"duplicate slide {at + k} of d to after slide {at + k} of d", f"set s to slide {at + k + 1} of d"]
        else:       # not by slide number: skipped slides have none
            L += ["duplicate s", "set s to slide (count of slides of d) of d"]
        L.append("tell s")
        for el in stp.remove:
            t = _target(el)
            L.append(f"delete {st.ref(t)}")
            st.removed(t)
        for el, op in stp.fade.items():
            L.append(f"set opacity of {st.ref(_target(el))} to {int(op)}")
        for el, (x, y) in stp.move.items():
            L.append(f"set position of {st.ref(_target(el))} to {{{int(x)}, {int(y)}}}")
        for el, w in stp.resize.items():
            L.append(f"set width of {st.ref(_target(el))} to {int(w)}")
        for el in stp.add:
            _emit_add(el, st, L)
        L.append("end tell")
        L.append(f"set presenter notes of s to {q(stp.notes if stp.notes is not None else slide.notes)}")
        nxt = slide.steps[k + 1] if k + 1 < len(slide.steps) else None
        tr, dur = ((nxt.transition or ("no transition effect" if nxt.instant else "magic move")), nxt.duration) if nxt else (slide.transition, slide.duration)
        autok = "true" if stp.auto_next else "false"
        L.append(f"set transition properties of s to {{transition effect:{tr}, transition duration:{dur}, "
                 f"automatic transition:{autok}, transition delay:{stp.auto_next or 0}}}")
    if slide.skipped and at:
        L += [f"set skipped of slide {at + k} of d to true" for k in range(len(slide.steps) + 1)]
    elif slide.skipped:
        L += [f"set skipped of slide ((count of slides of d) - {k}) of d to true" for k in range(len(slide.steps) + 1)]
    L.append("end tell")
    return "\n".join(L)


def run_applescript(src: str, timeout: int = 600) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".applescript", delete=False, encoding="utf-8") as f:
        f.write(src)
        path = f.name
    r = subprocess.run(["osascript", path], capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"AppleScript failed: {r.stderr}\n--- script: {path}")
    return r.stdout.strip()


def build(slides: list[Slide], out_key: Path):
    """Build a new Keynote document with `slides`, save it to `out_key` and leave it open. Only the scripted
    document is ever closed."""
    doc_id = run_applescript(f'''tell application "{APP}"
    activate
    set d to make new document with properties {{document theme:theme "Basic White", width:1920, height:1080}}
    return id of d
end tell''')
    _DOC["ref"] = f'document id "{doc_id}"'
    for i, sl in enumerate(slides):
        print(f"slide {i + 1}/{len(slides)} {sl.label}")
        make_builds_additive(sl, print)
        run_applescript(slide_script(sl, first=(i == 0)))
    out_key = Path(out_key).expanduser().resolve()
    out_key.parent.mkdir(parents=True, exist_ok=True)
    # Keynote auto-saves new documents into iCloud Drive and `save in` writes a copy, so remember the
    # auto-save location, write our file, close the scripted document and trash its auto-saved twin.
    autosave = run_applescript(f'''with timeout of 1800 seconds
tell application "{APP}"
    set d to {_DOC['ref']}
    set p to ""
    try
        set p to POSIX path of (file of d as alias)
    end try
    save d in POSIX file {q(str(out_key))}
    close d saving no
    return p
end tell
end timeout''', timeout=1900)
    if autosave and "com~apple~Keynote" in autosave and Path(autosave).resolve() != out_key:
        trash = Path.home() / ".Trash"
        target = trash / Path(autosave).name
        if target.exists():
            target = trash / f"{Path(autosave).stem} {abs(hash(autosave)) % 10**6}.key"
        Path(autosave).rename(target)
        print(f"moved Keynote auto-save copy to Trash: {Path(autosave).name}")
    doc_id = run_applescript(f'''with timeout of 1800 seconds
tell application "{APP}"
    set d to open POSIX file {q(str(out_key))}
    return id of d
end tell
end timeout''', timeout=1900)
    _DOC["ref"] = f'document id "{doc_id}"'


def export_pdf(path: Path, with_notes: bool = False):
    style = "SlideWithNotes" if with_notes else "IndividualSlides"
    run_applescript(f'''tell application "{APP}"
    export {_DOC['ref']} to POSIX file {q(str(path))} as PDF with properties {{PDF image quality:Best, export style:{style}, skipped slides:true}}
end tell''', timeout=1200)
