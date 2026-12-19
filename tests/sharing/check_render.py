"""Acceptance (render, W3): the render tool caches frames and per-step clips by content (README "Rendering"): a second
run is all cached, an edit invalidates exactly what it should, the visible step's frame comes first, and a failing
slide caches nothing. Works on the small mini deck (fixtures/mini-deck: two slides, a lib module, a CSV asset) in
private caches, so its renders are cold by design and quick."""
import atexit
import pathlib
import re
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import os  # noqa: E402
from common import (FIXTURES, RENDER, RUNTIME, WS_FIXTURES, build_deck, cleanup, fail, ok, run, command,
                    shared_home, tempdir, tool)

SLIDES = {"first": 2, "second": 2}           # steps per slide in the mini deck
SOURCE = pathlib.Path(os.environ.get("SH_MINI_SOURCE", FIXTURES / "mini-deck"))


def files(folder):
    return {p for p in pathlib.Path(folder).rglob("*") if p.is_file()}


def render(cache, deck, *extra):
    res = tool(RENDER, "--home", home, "--cache", cache, deck, "--quality", "draft", *extra)
    if not isinstance(res, dict) or not isinstance(res.get("slides"), list) or not isinstance(res.get("order"), list):
        fail(f"render printed {str(res)[:300]}, expected slides and order")
    return res


def states(res, want=SLIDES):
    """{slide: [(frame_cached, clip_cached)...]}, after checking every wanted slide's steps have their files."""
    out = {}
    for s in res["slides"]:
        out[s.get("id")] = s.get("steps") or []
    for sid, n in want.items():
        steps = out.get(sid)
        if steps is None or len(steps) != n:
            fail(f"render: slide {sid} has {None if steps is None else len(steps)} steps in the output, expected {n}")
        for st in steps:
            for kind in ("frame", "clip"):
                if not st.get(kind) or not pathlib.Path(st[kind]).is_file():
                    fail(f"render: {sid} {st.get('name')}: no {kind} file at {st.get(kind)!r}")
                if not isinstance(st.get(f"{kind}_cached"), bool):
                    fail(f"render: {sid} {st.get('name')}: {kind}_cached is {st.get(f'{kind}_cached')!r}")
    return {sid: [(st["frame_cached"], st["clip_cached"]) for st in out[sid]] for sid in want}


def expect(res, what, want=SLIDES, **cached):
    got = states(res, want)
    for sid, value in cached.items():
        if any(pair != (value, value) for pair in got[sid]):
            fail(f"{what}: {sid} (frame_cached, clip_cached) per step are {got[sid]}, expected all {value}")


def rebuild(edit):
    edit()
    build_deck(deck, source=src)


def append(path, data):
    with open(path, "ab") as f:
        f.write(data)


home = shared_home()
tool(RUNTIME, "install", "--home", home)
work = tempdir("render")
atexit.register(cleanup, work)
src = work / "src"
shutil.copytree(SOURCE, src)
deck = work / "deck.scn"
build_deck(deck, source=src)
cache = work / "cache"

res = render(cache, deck)
expect(res, "first run", first=False, second=False)
ok(f"first run renders every step's frame and clip, nothing cached ({res.get('ms')} ms)")
res = render(cache, deck)
expect(res, "second run", first=True, second=True)
if not isinstance(res.get("ms"), (int, float)) or res["ms"] >= 3000:
    fail(f"second run took {res.get('ms')!r} ms, expected under 3000 (all cached)")
ok(f"second run is all cached ({res['ms']} ms)")

rebuild(lambda: append(src / "slides" / "first.py", b"\n# edited by check_render\n"))
expect(render(cache, deck), "after editing first.py", first=False, second=True)
ok("editing first's code re-renders first only")

libs = sorted((src / "lib").rglob("*.py")) if (src / "lib").is_dir() else []
if not libs:
    fail(f"{SOURCE} has no lib/*.py")
rebuild(lambda: append(libs[0], b"\n# edited by check_render\n"))
expect(render(cache, deck), f"after editing {libs[0].relative_to(src)}", first=False, second=False)
ok(f"editing {libs[0].relative_to(src)} re-renders every slide")

csvs = sorted((src / "assets").rglob("*.csv")) if (src / "assets").is_dir() else []
if not csvs:
    fail(f"{SOURCE} has no assets/**/*.csv")
rebuild(lambda: append(csvs[0], b"\n"))
expect(render(cache, deck, "--slide", "first"), f"after changing {csvs[0].relative_to(src)}",
       want={"first": 2}, first=False)
ok(f"changing {csvs[0].relative_to(src)} re-renders first (assets are shared inputs)")

theme = src / "theme.toml"
text = theme.read_text() if theme.is_file() else ""
match = re.search(r'"#([0-9A-Fa-f]{6})"', text)
if not match:
    fail(f"{SOURCE}/theme.toml has no colour \"#RRGGBB\"")
colour = "#000001" if match.group(1).upper() != "000001" else "#000002"
rebuild(lambda: theme.write_text(text[:match.start()] + f'"{colour}"' + text[match.end():]))
expect(render(cache, deck, "--slide", "first"), "after changing a theme colour", want={"first": 2}, first=False)
ok("changing a theme colour re-renders first")

res = render(work / "cache-visible", deck, "--visible", "second:1")
states(res)
if not res["order"] or res["order"][0] != "frame second 1":
    fail(f"with --visible second:1 the jobs finished in order {res['order'][:4]}..., expected "
         "'frame second 1' first")
ok("--visible second:1 finishes that frame first")

# an interrupted render leaves nothing a later run would take as done
import signal, subprocess, time  # noqa: E401,E402
import common  # noqa: E402
killed = work / "cache-killed"
proc = subprocess.Popen(command(*RENDER) + ["--home", str(home), "--cache", str(killed), str(deck), "--quality", "draft"],
                        cwd=common.ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
time.sleep(float(os.environ.get("SH_KILL_AFTER", "6")))
if proc.poll() is None:
    try:
        __import__("os").killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):   # already gone (macOS answers EPERM for a dead group)
        pass
proc.wait()
res = render(killed, deck)
for slide in res["slides"]:
    for st in slide["steps"]:
        img = common.image(st["frame"])
        if img.shape[:2] != (540, 960) and img.shape[:2] != (1080, 1920):
            fail(f"after an interrupted render, {slide['id']} {st['name']} frame is {img.shape[1]}x{img.shape[0]}")
        common.check_clip(st["clip"], 960, 540, f"after an interrupted render, {slide['id']} {st['name']} clip")
ok("after a render killed part-way, the next run gives only whole frames and clips")

broken = work / "broken-src"
(broken / "slides").mkdir(parents=True)
shutil.copyfile(WS_FIXTURES / "broken.py", broken / "slides" / "broken.py")
if theme.is_file():
    shutil.copyfile(theme, broken / "theme.toml")
broken_deck = work / "broken.scn"
build_deck(broken_deck, source=broken)
before = files(cache)
proc = run(command(*RENDER) + ["--home", str(home), "--cache", str(cache), str(broken_deck), "--quality", "draft"],
           check=False)
if proc.returncode == 0:
    fail(f"rendering a slide that raises exited 0: {proc.stdout[-300:]}")
gained = sorted(str(p) for p in files(cache) - before)
if gained:
    fail(f"a failed render left files in the cache: {gained[:5]}")
ok(f"a failing slide exits {proc.returncode} and caches nothing")

print("render ok")
