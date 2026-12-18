"""Acceptance (preload): the exported HTML never flashes between steps (README "HTML export"): every <video> has
preload="auto", one per step. Whether the player waits for a decoded frame stays an owner check in Safari and
Chrome."""
import html.parser
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402
from common import fail, ok  # noqa: E402

WORK = pathlib.Path(os.environ.get("WS_WORK", common.WORK))  # WS_WORK: the negative controls keep fakes out of target/
HOME = WORK / "home"                                         # shared with check_export.py, so its clips are cached
OUT = WORK / "preload"
EXPORT = common.command(*common.EXPORT)


class Videos(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.preloads = []

    def handle_starttag(self, tag, attrs):
        if tag == "video":
            self.preloads.append(dict(attrs).get("preload"))


OUT.mkdir(parents=True, exist_ok=True)
HOME.mkdir(parents=True, exist_ok=True)
common.tool(common.RUNTIME, "install", "--home", HOME, timeout=3600)
deck = OUT / "defense.scn"
deck.unlink(missing_ok=True)
common.build_deck(deck)
common.tool(common.SCN_TOOL, "trust", deck, "--home", HOME)
tmp = common.tempdir("preload")
out = tmp / "defense.html"
proc = common.run([*EXPORT, str(deck), "--html", str(out), "--home", str(HOME)], timeout=3600)
try:
    videos = json.loads(proc.stdout)["videos"]
except (json.JSONDecodeError, KeyError, TypeError):
    fail(f"export printed no {{videos}} JSON:\n{proc.stdout[-2000:]}")
page = Videos()
page.feed(out.read_text())
if len(page.preloads) != videos or any(p != "auto" for p in page.preloads):
    fail(f'every step needs one <video preload="auto"> (no flash between steps); export printed videos {videos}, '
         f"found preload {page.preloads}")
ok(f'{videos} videos, every one preload="auto"')
common.cleanup(tmp)
print("preload ok")
