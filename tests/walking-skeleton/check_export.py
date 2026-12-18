"""Acceptance (export): `scenima export` writes one self-contained HTML file (README "HTML export") with every step's
final clip as a data URI, the step table as JSON and a player for the presenting keys, and refuses untrusted decks."""
import base64
import html.parser
import json
import os
import pathlib
import re
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
from common import fail, ok  # noqa: E402

WORK = pathlib.Path(os.environ.get("WS_WORK", common.WORK))  # WS_WORK: the negative controls keep fakes out of target/
HOME = WORK / "home"                                         # common.shared_home() unless WS_WORK is set
OUT = WORK / "export"
EXPORT = common.command(*common.EXPORT)
VIDEO = re.compile(r"data:video/mp4;base64,([A-Za-z0-9+/=\s]+)")
BANNED = ["http:", "https:", "//cdn", "fetch(", "xmlhttprequest", "@import", "<link"]
URL_ATTRS = {"src", "href", "poster", "srcset", "data", "action", "xlink:href"}


class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.urls, self.scripts, self._script = [], [], None
        self.preloads = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name.lower() in URL_ATTRS:
                self.urls.append((tag, name, value or ""))
        if tag == "video":
            self.preloads.append(dict(attrs).get("preload"))
        if tag == "script":
            self._script = (dict(attrs), [])

    def handle_data(self, data):
        if self._script is not None:
            self._script[1].append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._script is not None:
            self.scripts.append((self._script[0], "".join(self._script[1])))
            self._script = None


def table_of(slides):
    return [{"id": s.get("id"), "steps": [{k: st.get(k, "<missing>") for k in ("name", "autoplay", "transition")}
                                          for st in s.get("steps", [])]} for s in slides]


OUT.mkdir(parents=True, exist_ok=True)
HOME.mkdir(parents=True, exist_ok=True)
common.tool(common.RUNTIME, "install", "--home", HOME, timeout=3600)
deck = OUT / "defense.scn"
deck.unlink(missing_ok=True)
common.build_deck(deck)
common.tool(common.SCN_TOOL, "trust", deck, "--home", HOME)
tmp = common.tempdir("export")
folder = tmp / "deck"
common.tool(common.SCN_TOOL, "extract", deck, folder)
loaded = common.tool(common.RUNTIME, "call", "--home", HOME, "deck.load", json.dumps({"dir": str(folder)}))["slides"]
steps = [(s["id"], st["name"]) for s in loaded for st in s["steps"]]
index = {(s["id"], st["name"]): k for s in loaded for k, st in enumerate(s["steps"])}  # render_frame takes indices
ok(f"deck built and trusted: {len(steps)} steps in {len(loaded)} slides")

out = tmp / "defense.html"
proc = common.run([*EXPORT, str(deck), "--html", str(out), "--home", str(HOME)], timeout=3600)
try:
    printed = json.loads(proc.stdout)
except json.JSONDecodeError:
    fail(f"export printed no single JSON value:\n{proc.stdout[-2000:]}")
if not out.is_file():
    fail(f"export wrote no {out}")
if not {"path", "bytes", "videos"} <= set(printed):
    fail(f"export printed {printed}, expected path, bytes and videos")
if pathlib.Path(printed["path"]).resolve() != out.resolve():
    fail(f"export printed path {printed['path']}, wrote {out}")
if printed["bytes"] != out.stat().st_size:
    fail(f"export printed bytes {printed['bytes']}, the file has {out.stat().st_size}")
if printed["videos"] != len(steps):
    fail(f"export printed videos {printed['videos']}, the deck has {len(steps)} steps")
ok(f"export: {printed['bytes']} bytes, {printed['videos']} videos")

text = out.read_text(encoding="utf-8")
siblings = [p.name for p in out.parent.iterdir() if p.name not in ("defense.html", "deck")]
if siblings:
    fail(f"export wrote other files next to the HTML: {siblings}")
page = Page()
page.feed(text)
page.close()
for tag, name, value in page.urls:
    if not (value.startswith("data:") or value.startswith("#")):
        fail(f"<{tag} {name}={value[:120]!r}> points outside the file")
stripped = re.sub(r"data:[A-Za-z0-9.+/-]+(;[A-Za-z0-9=.+-]+)*,[A-Za-z0-9+/=%\s]*", "data:", text).lower()
for banned in BANNED:
    if banned in stripped:
        at = stripped.index(banned)
        fail(f"the file contains {banned!r}: ...{stripped[max(0, at - 60):at + 60]!r}...")
ok("self-contained: no URL, link, import or network call")

tables = [body for attrs, body in page.scripts
          if attrs.get("id") == "scenima-deck" and attrs.get("type") == "application/json"]
if len(tables) != 1:
    fail(f'expected one <script type="application/json" id="scenima-deck">, found {len(tables)}')
try:
    table = json.loads(tables[0])
except json.JSONDecodeError as e:
    fail(f"the scenima-deck step table is not JSON: {e}")
if not isinstance(table, dict) or "title" not in table or not isinstance(table.get("slides"), list):
    fail(f"the step table must be {{title, slides}}: {str(table)[:300]}")
if table_of(table["slides"]) != table_of(loaded):
    fail(f"the step table {table_of(table['slides'])} differs from deck.load's {table_of(loaded)}")
ok("the step table matches deck.load (names, autoplay, transitions)")

videos = [m.group(1) for m in VIDEO.finditer(text)]
if len(videos) != len(steps):
    fail(f"{len(videos)} data:video/mp4 sources, expected one per step ({len(steps)})")
for i, ((slide, step), data) in enumerate(zip(steps, videos)):
    clip = tmp / f"video-{i}.mp4"
    try:
        clip.write_bytes(base64.b64decode(re.sub(r"\s", "", data), validate=True))
    except ValueError as e:
        fail(f"video {i} ({slide}.{step}) is not valid base64: {e}")
    common.check_clip(clip, 1920, 1080, f"video {i} ({slide}.{step})")
    last = common.image(common.clip_frame(clip, "last", tmp / f"video-{i}.last.png"))
    frame = tmp / f"frame-{i}.png"
    common.tool(common.RUNTIME, "call", "--home", HOME, "render_frame",
                json.dumps({"dir": str(folder), "slide": slide, "step": index[slide, step], "out": str(frame)}))
    common.same_picture(last, common.image(frame), f"video {i}: last frame vs render_frame of {slide}.{step} "
                        "(videos are matched to steps in step-table order)", 4, 20)
ok(f"{len(videos)} videos: H.264 1920x1080 30 fps, each ending on its step's frame")
if len(page.preloads) != len(steps) or any(p != "auto" for p in page.preloads):
    fail(f'every step needs one <video preload="auto"> (no flash between steps); found preload {page.preloads}')
ok('every video has preload="auto"')

code_types = (None, "", "text/javascript", "module")
players = "\n".join(body for attrs, body in page.scripts if attrs.get("type") in code_types)


def quoted(s):
    return f'"{s}"' in players or f"'{s}'" in players or f"`{s}`" in players


for what, found in [("Space", quoted(" ") or quoted("Space")), ("ArrowRight", quoted("ArrowRight")),
                    ("ArrowLeft", quoted("ArrowLeft")), ("f", quoted("f") or quoted("KeyF")),
                    ("F", quoted("F") or quoted("KeyF") or "toLowerCase()" in players)]:
    if not found:
        fail(f"the player script does not handle the {what} key")
ok("the player script handles Space, ArrowRight, ArrowLeft and F")

changed = tmp / "changed.scn"
shutil.copyfile(deck, changed)
extra = tmp / "ws_untrusted.py"
extra.write_text("VALUE = 1  # changed outside the app\n")
common.tool(common.SCN_TOOL, "set-lib", changed, "ws_untrusted.py", extra)
refused = tmp / "refused.html"
proc = common.run([*EXPORT, str(changed), "--html", str(refused), "--home", str(HOME)], timeout=3600, check=False)
if proc.returncode == 0:
    fail("export of an untrusted deck (code changed, not re-trusted) exited 0")
if refused.exists():
    fail("export of an untrusted deck wrote an output file")
ok("an untrusted deck is refused with no output")
common.cleanup(tmp)
print("export ok")
