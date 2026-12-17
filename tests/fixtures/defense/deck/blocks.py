"""From blocks (deck/stage.py) to Keynote: only what changed is updated; and code <-> slide navigation.

Next to Deck.key, Deck.json remembers what every block put in Keynote. On a build each block is compared with it: the
same -> its slides are left alone; else its slides are made again in a hidden document (the workshop) and then swapped in
with one command, so that the page that is being looked at does not change meanwhile. The rest of the document is not
touched. Progress rings and running times of other slides wait for `talk.py finish`.
"""
from __future__ import annotations

import ast
import difflib
import hashlib
import importlib
import inspect
import json
import pickle
import re
import shutil
from pathlib import Path

from deck import autoplay, inputs, keynote, movies, plots, stage
from deck.clips import STORE as CLIPS, videos
from deck.keynote import Movie, Slide
from deck.layout import CLIP_BOX, Deck, spoken, tail
from deck.paths import BUILD, section
from deck.say import progress, say


# ── blocks -> slides ─────────────────────────────────────────────────────────
def to_slide(deck: Deck, f, draft: bool) -> list[str]:
    """Add the slide of a block to the deck; returns the names of its clicks. A block that did not change since it was
    last read is not read again."""
    memo = CLIPS / "slides" / f"{f.__module__}.{f.__name__}.{'draft' if draft else 'full'}.pickle"
    source = inputs.everything(f)
    if memo.exists():
        was, sl, clicks = pickle.loads(memo.read_bytes())
        movies_ = [e for x in (sl.elements, *[st.add for st in sl.steps]) for e in x if e.kind == "movie"]
        better = draft and any((CLIPS / "full" / Path(e.path).name).exists() for e in movies_
                               if Path(e.path).parent == CLIPS / "draft")
        if was == source and not better and all(Path(e.path).exists() and (not e.source or movies.path_of(
                movies.script(e.source, section(f.slide.section)), e.seconds, draft) == Path(e.path)) for e in movies_):
            deck.add(sl)
            return clicks
    clicks = _read_slide(deck, f, draft)
    memo.parent.mkdir(parents=True, exist_ok=True)
    memo.write_bytes(pickle.dumps((source, deck.slides[-1], clicks)))
    return clicks


def _read_slide(deck: Deck, f, draft: bool) -> list[str]:
    script = f()
    clips = videos(f, script, draft)
    sec, info = section(f.slide.section), f.slide
    first = script._clicks[0]
    words = [spoken(tail(c.text or "", c.bridge, c.extra)) if c is first else
             None if c.text is None and script._repeat and not (c.bridge or c.extra) else
             tail(c.text or "", c.bridge, c.extra) for c in script._clicks]
    if info.divider:
        sl = deck.divider(sec.topic, info.divider[0], info.title, info.divider[1], words[0])
    elif info.bare:
        sl = deck.add(Slide(notes=words[0], label=f.__name__))
    else:
        sl = deck.content(sec.topic, info.title, words[0], settings=info.settings)
    sl.transition, sl.duration, sl.skipped, sl.auto_next = info.transition, info.duration, info.skip, first.next
    for c in script._clicks:
        if c.natural and abs(c.natural - c.lasts) > 0.006:
            say(f"  {f.__name__}, click {c.name}: its times add up to {c.natural:.2f} s, played in {c.lasts:g} s (seconds=)")
    film, labels = None, []
    for k, c in enumerate(script._clicks):
        movie = None
        if c.film:
            path, at, w = c.film
            movie = Movie(movies.make(movies.script(path, sec), c.lasts, draft), *at, w=w, loop=c.loop, autoplay=c.autoplay)
            movie.source, movie.seconds = path, c.lasts
        elif k in clips:
            x, y, w = CLIP_BOX
            movie = Movie(clips[k], x, y, w=w, loop=c.loop, autoplay=c.autoplay)
        if k == 0:
            sl.add(*([movie] if movie else []), *c.added)
        else:
            # static items over a video go back on top of the new one
            stay = [e for e in labels if not any(e is r for r in c.removed)]
            gone = [film] if film and (movie or c.no_video) else []
            sl.step(remove=c.removed + gone + (stay if movie else []),
                    add=([movie] + stay if movie else []) + c.added,
                    instant=bool(movie) and not c.transition, transition=c.transition, duration=c.duration,
                    notes=words[k], auto_next=c.next)
        labels = [e for e in labels if not any(e is r for r in c.removed)] + c.added
        film = movie or (None if c.no_video else film)
    return [c.name for c in script._clicks]


def preview(modules: list[str], target: str) -> list[Path]:
    """Low-resolution clips of a slide ("slide", or "slide:click" for one of them). Keynote is not touched."""
    name, _, click = target.partition(":")
    f = next((g for g in read(modules) if g.__name__ == name), None)
    if f is None:
        raise SystemExit(f"no slide called {name!r} (talk.py list)")
    script = f()
    clips = videos(f, script, draft=True)
    out = [p for k, p in clips.items() if click in ("", script._clicks[k].name)]
    if not out:                             # no video: its plots
        out = [Path(e.path) for c in script._clicks if click in ("", c.name) for e in c.added
               if e.kind == "image" and Path(e.path).parent == plots.STORE]
    if not out:
        raise SystemExit(f"nothing to play in {target!r}; clicks: {', '.join(script._clicks[k].name for k in clips)}")
    return out


def lengths(modules: list[str]) -> dict:
    """(slide, click) -> how long its video lasts, as text."""
    out = {}
    for f in read(modules):
        for c in f()._clicks:
            s = c.length() + c.settle if c.animated else c.lasts if c.film else None
            if s:
                out[f.__name__, c.name] = f"{s:.1f} s"
    return out


def read(modules: list[str]) -> list:
    stage.SLIDES.clear()
    for m in modules:
        importlib.import_module(m)
    return list(stage.SLIDES)


def _stamp(path) -> str:
    p = keynote._resolve(path)
    return f"{p.stat().st_mtime_ns}.{p.stat().st_size}" if p.exists() else "missing"


def _ring_places(sl) -> list[list]:
    """For every slide of a block: [number of the image, file] of its rings."""
    images = [e for e in sl.elements if e.kind == "image"]
    out = [list(images)]
    for st in sl.steps:
        images = [e for e in images if not any(e is r for r in st.remove)] + [e for e in st.add if e.kind == "image"]
        out.append(list(images))
    return [[[i + 1, str(e.path)] for i, e in enumerate(one) if any(e is r for r in sl.rings)] for one in out]


def _entry(f, sl, clicks) -> dict:
    """What a block puts in Keynote. body: everything but the notes and the ring, which are easy to change in place."""
    keynote.make_builds_additive(sl, None)
    notes = [sl.notes] + [st.notes if st.notes is not None else sl.notes for st in sl.steps]
    script = keynote.slide_script(sl, first=False).split("\n")
    script = [x for x in script if not x.startswith(("set presenter notes", "set d to "))
              and not any(str(r.path) in x for r in sl.rings)]
    files = {str(e.path) for e in [*sl.elements, *[e for st in sl.steps for e in st.add]]
             if e.kind != "text item" and not any(e is r for r in sl.rings)}
    script += [f"autoplay {n}" for n in sorted(_self_starting([sl]))] + ([f"waits {w}"] if (w := _waiting([sl])) else [])
    body = "\n".join(script) + "".join(f"{p} {_stamp(p)}" for p in sorted(files))
    return {"block": f.__name__, "title": f.slide.title, "file": inspect.getsourcefile(f), "clicks": clicks,
            "body": hashlib.sha1(body.encode()).hexdigest(), "notes": notes, "rings": _ring_places(sl)}


# ── Keynote ──────────────────────────────────────────────────────────────────
def _state(key: Path) -> dict:
    p = key.with_suffix(".json")
    return json.loads(p.read_text()) if p.exists() else {}


def _save(key: Path, **state) -> None:
    tmp = key.with_suffix(".json.new")
    tmp.write_text(json.dumps(state, indent=1, ensure_ascii=False))
    tmp.replace(key.with_suffix(".json"))


def _look(ref: str) -> list[str]:
    """Digest of the notes and texts (with size, font, colour) of every slide as they are in Keynote now (fast)."""
    out = keynote.run_applescript(f'''set AppleScript's text item delimiters to character id 30
tell application "{keynote.APP}"
set d to {ref}
set a to presenter notes of every slide of d
set b to object text of every text item of every slide of d
set c to size of object text of every text item of every slide of d
set e to font of object text of every text item of every slide of d
set f to color of object text of every text item of every slide of d
end tell
set out to ""
repeat with i from 1 to count of a
  set out to out & (item i of a) & character id 30 & ((item i of b) as text) & ((item i of c) as text) & ((item i of e) as text)
  repeat with x in item i of f
    set out to out & (x as text)
  end repeat
  set out to out & character id 29
end repeat
return out''')
    return [hashlib.sha1(x.encode()).hexdigest()[:16] for x in out.split(chr(29)) if x]


def _places(ref: str, numbers: list[int]) -> dict[int, str]:
    """Digest of the place and size of everything on these slides (slower; Keynote selects a slide to read it)."""
    if not numbers:
        return {}
    rows = "\n".join(f"""set s to slide {n} of d
set out to out & ((position of every iWork item of s) as text) & ((width of every iWork item of s) as text) & (skipped of s) & character id 29""" for n in numbers)
    out = keynote.run_applescript(f'''set AppleScript's text item delimiters to ","
tell application "{keynote.APP}"
set d to {ref}
set here to current slide of d
set out to ""
{rows}
set current slide of d to here
return out
end tell''')
    return dict(zip(numbers, [hashlib.sha1(x.encode()).hexdigest()[:16] for x in out.split(chr(29)) if x], strict=True))


def _save_doc(ref: str) -> None:
    """Saved often: if Keynote starts an autosave of its own in the middle of our changes, it can hang."""
    keynote.run_applescript(f'''with timeout of 600 seconds
tell application "{keynote.APP}" to save {ref}
end timeout''')


# ── the workshop: a hidden document where slides are made ────────────────────
WORKSHOP = BUILD / "workshop.key"


def _open_hidden(path: Path) -> str:
    return keynote.run_applescript(f'''with timeout of 300 seconds
tell application "{keynote.APP}"
set d to open POSIX file "{path}"
try
set visible of (first window whose name is "{path.name}" or name is "{path.stem}") to false
end try
return id of d
end tell
end timeout''')


def _workshop(key: Path) -> str:
    """The workshop, open and hidden, with one page in it that is never used. It starts as a copy of the deck, so that
    slides move between them without new layouts."""
    i = _doc(WORKSHOP, "return id of d") if WORKSHOP.exists() else ""
    if not i:
        fresh = not WORKSHOP.exists()
        if fresh:
            shutil.copy(key, WORKSHOP)
        i = _open_hidden(WORKSHOP)
    ref = f'document id "{i}"'
    keynote.run_applescript(f'''with timeout of 600 seconds
tell application "{keynote.APP}"
set d to {ref}
if (count of slides of d) > 1 then
repeat with k from (count of slides of d) to 2 by -1
delete slide k of d
end repeat
save d
end if
end tell
end timeout''')
    return ref


def _make_in_workshop(key: Path, slides: list) -> str:
    """Make these slides in the workshop, from its page 2 on."""
    ref = _workshop(key)
    keynote._DOC["ref"] = ref
    for k, sl in enumerate(slides, 1):
        print(f"Keynote: making slide {k}/{len(slides)} out of sight: {sl.label} ({1 + len(sl.steps)} pages)", flush=True)
        keynote.run_applescript(keynote.slide_script(sl, first=False))
    if pages := _self_starting(slides, 2):
        keynote.run_applescript(f'''with timeout of 600 seconds
tell application "{keynote.APP}" to close ({ref}) saving yes
end timeout''')
        autoplay.write(WORKSHOP, pages, _waiting(slides, 2))
        ref = f'document id "{_open_hidden(WORKSHOP)}"'
    return ref


def _waiting(slides: list, n: int = 1) -> dict[int, set]:
    """Page -> (x, y) of the videos that wait for a press on pages whose other videos start by themselves."""
    out = {}
    for sl in slides:
        on = [e for e in sl.elements if e.kind == "movie"]
        for st in [None, *sl.steps]:
            if st:
                on = [e for e in on if not any(e is x for x in st.remove)] + [e for e in st.add if e.kind == "movie"]
            if any(e.autoplay for e in on) and (w := {(round(e.x), round(e.y)) for e in on if not e.autoplay}):
                out[n] = w
            n += 1
    return out


def _self_starting(slides: list, n: int = 1) -> set[int]:
    """Pages with a video that starts by itself; the first page of these slides is number n."""
    pages = set()
    for sl in slides:
        on = [e for e in sl.elements if e.kind == "movie"]
        for st in [None, *sl.steps]:
            if st:
                on = [e for e in on if not any(e is x for x in st.remove)] + [e for e in st.add if e.kind == "movie"]
            pages |= {n} if any(e.autoplay for e in on) else set()
            n += 1
    return pages


def _open(key: Path) -> str:
    """The document of `key`, opened if needed."""
    i = _doc(key, "return id of d")
    if not i:
        i = keynote.run_applescript(f'''tell application "{keynote.APP}"
set d to open POSIX file "{key}"
return id of d
end tell''')
    return f'document id "{i}"'


def _rebuild(key: Path, deck: Deck, entries: list[dict]) -> None:
    here = current(key)
    _close(key)
    try:
        keynote.build(deck.slides, key)
    except RuntimeError:            # leave no half-built document behind, and the previous deck as it was
        keynote.run_applescript(f'tell application "{keynote.APP}" to close ({keynote._DOC["ref"]}) saving no')
        if key.exists():
            keynote.run_applescript(f'tell application "{keynote.APP}" to open POSIX file "{key}"')
        raise
    if starting := _self_starting(deck.slides):
        _close(key)
        autoplay.write(key, starting, _waiting(deck.slides))
        keynote._DOC["ref"] = _open(key)
    ref = keynote._DOC["ref"]
    seen = _look(ref)
    _save(key, blocks=entries, seen=seen, places=list(_places(ref, list(range(1, len(seen) + 1))).values()))
    if here and here in (same := [(p["slide"], p["click"]) for p in pages(key)]):
        goto(key, same.index(here) + 1)
    print(f"whole file written: {len(entries)} blocks")


def _edited(key: Path, old: list[dict], seen: list[str], now: list[str]) -> set[str]:
    """Blocks whose slides were edited by hand in Keynote since the last build."""
    if len(now) != len(seen) or (now != seen and sorted(now) == sorted(seen)):
        raise SystemExit(f"slides were added, deleted or moved by hand in {key.name}. Undo that in Keynote, or write the "
                         "whole file again with --all --overwrite (hand edits are lost)")
    out, i = set(), 0
    for e in old:
        n = len(e["clicks"])
        if now[i:i + n] != seen[i:i + n]:
            out.add(e["block"])
        i += n
    return out


def assemble(modules: list[str], draft=False):
    """(blocks, Deck, click names of every block); draws the clips that are missing."""
    fs, deck = read(modules), Deck()
    if not fs:
        raise SystemExit("no slides were read")
    clicks = []
    for k, f in enumerate(fs, 1):
        progress(f"reading slide {k}/{len(fs)}: {f.__name__}")
        clicks.append(to_slide(deck, f, draft))
    progress()
    deck.finish()
    return fs, deck, clicks


def build(modules: list[str], key: Path, draft=False, everything=False, overwrite=False,
          finish=False) -> list[str]:
    """Bring the Keynote file up to date; returns the blocks that were changed in it."""
    fs, deck, clicks = assemble(modules, draft)
    new = [_entry(f, sl, c) for f, sl, c in zip(fs, deck.slides, clicks)]
    if keynote.run_applescript(f'tell application "{keynote.APP}" to get playing') == "true":
        raise SystemExit("a presentation is playing: stop it first")
    state = _state(key)
    old = state.get("blocks")
    if key.exists() and not old and not (everything and overwrite):
        raise SystemExit(f"{key.name} exists but {key.with_suffix('.json').name}, which says what is in it, does not. To "
                         "write the whole file again (edits made in Keynote are lost): --all --overwrite")
    if not key.exists() or not old:
        _rebuild(key, deck, new)
        return [e["block"] for e in new]
    ref = _open(key)
    now = _look(ref)
    if state.get("half_done") and not everything:
        raise SystemExit("the last update was interrupted: write the whole file again with --all --overwrite")
    hand = set() if everything and overwrite else _edited(key, old, state["seen"], now)
    if everything:
        if hand:
            raise SystemExit(f"edited by hand in Keynote: {', '.join(sorted(hand))}. Add --overwrite to lose those edits")
        _rebuild(key, deck, new)
        return [e["block"] for e in new]
    if hand:
        print(f"edited by hand in Keynote: {', '.join(sorted(hand))}{' (made again from the code)' if overwrite else ''}")

    # which blocks stay, which are made again
    was = {e["block"]: e for e in old}
    a = [(e["block"], e["body"] if not (overwrite and e["block"] in hand) else "") for e in old]
    b = [(e["block"], e["body"]) for e in new]
    keep = {j: i for m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()
            for i, j in zip(range(m.a, m.a + m.size), range(m.b, m.b + m.size))}
    made = [j for j in range(len(new)) if j not in keep]
    lost = [i for i in range(len(old)) if i not in keep.values()]
    texts = [(j, k) for j, i in keep.items() for k in range(len(new[j]["notes"]))
             if new[j]["notes"][k] != old[i]["notes"][k]]
    # the running time of a slide whose notes were edited by hand is not worth stopping for
    words = lambda x: re.sub(r"⏱[^\n]*", "", x)
    texts = [(j, k) for j, k in texts if finish and new[j]["block"] not in hand
             or words(new[j]["notes"][k]) != words(old[keep[j]]["notes"][k])]
    if not finish:              # a slide whose notes changed is made again, out of sight, like any other
        for j in sorted({j for j, _ in texts}):
            if new[j]["block"] not in hand or overwrite:
                lost.append(keep.pop(j))
                made.append(j)
        made, lost = sorted(made), sorted(lost)
        texts = [(j, k) for j, k in texts if j in keep]
    rings = [(j, k) for j, i in keep.items() for k in range(len(new[j]["rings"]))
             if new[j]["rings"][k] != old[i]["rings"][k]]
    first = lambda es, j: 1 + sum(len(e["clicks"]) for e in es[:j])
    if not overwrite:           # moved or resized by hand: only matters on the slides that would be replaced
        mine = {n: old[i]["block"] for i in lost for n in range(first(old, i), first(old, i + 1))}
        hand |= {mine[n] for n, p in _places(ref, list(mine)).items() if p != state["places"][n - 1]}
    touched = {old[i]["block"] for i in lost} | {new[j]["block"] for j, _ in texts}
    if clash := set() if overwrite else hand & touched:
        raise SystemExit(f"{', '.join(sorted(clash))}: edited by hand in Keynote and changed in the code. Nothing was "
                         "done; put the edit in the code and add --overwrite to take the code's version")
    late = 0
    if not finish:
        late = len(rings)
        for j, i in keep.items():       # remembered as they are in Keynote
            new[j]["rings"] = old[i]["rings"]
            new[j]["notes"] = [o if words(o) == words(n) else n for n, o in zip(new[j]["notes"], old[i]["notes"])]
        rings = []
    if not (made or lost or texts or rings):
        print("nothing to update" + (f" (progress rings of {late} slides: talk.py finish)" if late else ""))
        return []

    work = _make_in_workshop(key, [deck.slides[j] for j in made]) if made else None
    page, n = {}, 2             # where the slides are in the workshop
    for j in made:
        page[j], n = n, n + len(new[j]["clicks"])
    fresh = _places(work, list(range(2, n))) if made else {}
    here = current(key)
    keynote._DOC["ref"] = ref
    _save(key, **{**state, "half_done": True})
    # new slides in front of the old ones that follow them, walking backwards so that positions stay valid
    at = {}
    for j in made:
        after = [keep[x] for x in range(j + 1, len(new)) if x in keep]
        at.setdefault(after[0] if after else len(old), []).append(j)
    swap = []
    for i in reversed(range(len(old) + 1)):
        start, group = first(old, i), at.get(i, [])
        lost_here = len(old[i]["clicks"]) if i in lost else 0
        total = sum(len(new[j]["clicks"]) for j in group)
        if total:               # the groups go from the last one to the first: those before keep their numbers
            swap += [f"set n to count of slides of d",
                     f"if {start} > n then",
                     f"move (slides {page[group[0]]} thru {page[group[0]] + total - 1} of w) to end of slides of d",
                     "else",
                     f"move (slides {page[group[0]]} thru {page[group[0]] + total - 1} of w) to before slide {start} of d",
                     "end if", f"if (count of slides of d) is not n + {total} then error \"slides were not moved\""]
        swap += [f"delete slide {k} of d" for k in range(start + total + lost_here - 1, start + total - 1, -1)]
    # notes are lost when a slide moves to another document
    swap += [f"set presenter notes of slide {first(new, j) + k} of d to {keynote.q(words_)}"
             for j in made for k, words_ in enumerate(new[j]["notes"])]
    if swap:
        print("Keynote: swapping them in and saving", flush=True)
        pages_new = [(e["block"], k) for e in new for k in range(len(e["clicks"]))]
        if here:
            same = [n for n, p in enumerate(pages_new, 1) if p[0] == here[0] and p[1] <= here[1]]
            swap += [f"set current slide of d to slide {same[-1]} of d"] if same else []
        keynote.run_applescript("\n".join(["with timeout of 600 seconds", f'tell application "{keynote.APP}"',
                                           f"set d to {ref}", *([f"set w to {work}"] if work else []), *swap,
                                           *(["save w"] if work else []), "save d", "end tell", "end timeout"]))
    edits = []
    for j, k in texts:
        edits.append(f"set presenter notes of slide {first(new, j) + k} of d to {keynote.q(new[j]['notes'][k])}")
    for j, k in rings:
        for i, file in new[j]["rings"][k]:      # (unless something was moved around by hand and that is another picture)
            it = f"image {i} of slide {first(new, j) + k} of d"
            edits.append(f'try\nif file name of {it} starts with "ring_" then set file '
                         f"name of {it} to POSIX file {keynote.q(file)}\nend try")
    for k in range(0, len(edits), 100):         # (a ring is one edit of three lines)
        keynote.run_applescript("\n".join([f'tell application "{keynote.APP}"', f"set d to {ref}", *edits[k:k + 100],
                                           "end tell"]))
        _save_doc(ref)
    seen = _look(ref)
    # hand edits that were left alone stay known as hand edits
    i_of = {new[j]["block"]: keep[j] for j in keep}
    for e in new:
        if e["block"] in hand and e["block"] in i_of:
            p, o = first(new, new.index(e)) - 1, first(old, i_of[e["block"]]) - 1
            seen[p:p + len(e["clicks"])] = state["seen"][o:o + len(e["clicks"])]
    places = []
    for j in range(len(new)):
        if j in keep:
            places += state["places"][first(old, keep[j]) - 1:first(old, keep[j] + 1) - 1]
        else:
            places += [fresh[page[j] + k] for k in range(len(new[j]["clicks"]))]
    _save(key, blocks=new, seen=seen, places=places)
    if edits and here and here in (same := [(p["slide"], p["click"]) for p in pages(key)]):
        goto(key, same.index(here) + 1, activate=False)
    changed = [new[j]["block"] for j in made]
    gone = [old[i]["block"] for i in lost if old[i]["block"] not in {e["block"] for e in new}]
    for what, names in (("made again", [n for n in changed if n in was]), ("added", [n for n in changed if n not in was]),
                        ("removed", gone), ("notes", sorted({new[j]["block"] for j, _ in texts}))):
        if names:
            print(f"{what}: {', '.join(names)}")
    if rings:
        print(f"progress ring: {len(rings)} slides")
    if late:
        print(f"(progress rings of {late} slides: talk.py finish)")
    return changed


# ── navigation ───────────────────────────────────────────────────────────────
def _doc(key: Path, body: str) -> str:
    return keynote.run_applescript(f'''tell application "{keynote.APP}"
repeat with x in documents
  try
    if POSIX path of (file of x as alias) is "{key}" then
      set d to contents of x
      {body}
    end if
  end try
end repeat
return ""
end tell''')


def _close(key: Path) -> None:
    if key.exists():
        _doc(key, "close d saving yes\nreturn 1")


def pages(key: Path) -> list[dict]:
    """One entry per Keynote slide."""
    return [{"slide": e["block"], "title": e["title"], "click": k, "name": c, "file": e["file"]}
            for e in _state(key).get("blocks", []) for k, c in enumerate(e["clicks"])]


def number(key: Path) -> int | None:
    if not key.exists():
        return None
    n = _doc(key, """set c to current slide of d
      repeat with i from 1 to count of slides of d
        if slide i of d is c then return i as text
      end repeat""")       # not `slide number`: skipped slides have none
    return int(n) if n.isdigit() else None


def current(key: Path):
    n, ps = number(key), pages(key)
    return (ps[n - 1]["slide"], ps[n - 1]["click"]) if n and n <= len(ps) else None


def goto(key: Path, n: int, activate=True) -> None:
    _doc(key, ("activate\n" if activate else "") + f"set current slide of d to slide {n} of d\nreturn 1")


def _blocks(file: Path) -> dict[str, tuple]:
    """Slide -> (first line, last line, lines where its clicks start), from the file as it is now."""
    out = {}
    for node in ast.parse(file.read_text()).body:
        if isinstance(node, ast.ClassDef):
            clicks = sorted(c.lineno for c in ast.walk(node) if isinstance(c, ast.Call)
                            and isinstance(c.func, ast.Attribute) and c.func.attr == "click")
            out[stage.snake(node.name)] = (node.lineno, node.end_lineno, [node.lineno] + clicks)
    return out


def where(key: Path, n: int | None = None) -> tuple[Path, int, dict]:
    """Code of Keynote slide n (the selected one)."""
    n = n or number(key)
    ps = pages(key)
    if not n or n > len(ps):
        raise SystemExit(f"open {key.name} in Keynote, or give a slide number between 1 and {len(ps)}")
    p = ps[n - 1]
    b = _blocks(Path(p["file"])).get(p["slide"])
    if not b:
        raise SystemExit(f"{p['slide']} is no longer in {p['file']}: rebuild")
    return Path(p["file"]), b[2][min(p["click"], len(b[2]) - 1)], dict(p, number=n)


def find(key: Path, target: str) -> int:
    """Keynote slide of `name`, `name:click` (its name or number) or `file.py:line`."""
    ps = pages(key)
    name, _, k = target.partition(":")
    if k and not k.isdigit():
        hits = [i for i, p in enumerate(ps) if (p["slide"], p["name"]) == (name, k)]
        if not hits:
            raise SystemExit(f"no click {k} in {name}")
        return hits[0] + 1
    click = int(k) if k else 0
    if name.endswith(".py"):
        for fn, (a, z, clicks) in _blocks(Path(name)).items():
            if a <= click <= z:
                name, click = fn, sum(c <= click for c in clicks[1:])
                break
    hits = [i for i, p in enumerate(ps) if p["slide"] == name and p["click"] <= click]
    if not hits:
        raise SystemExit(f"no slide for {target}")
    return hits[-1] + 1
