"""A stand-in for `scenima --automation` and `scenima --list-displays` (README "App automation"), for the negative
controls. Decks go through the scn_tool fake (WS_SCN_TOOL), steps through the runtime tool's deck.load (WS_RUNTIME),
frames through the render tool (WS_RENDER); the trust store is HOME/trust.json as fake_scn_tool writes it. Actions run
at once (sleep_ms lets a playing clip end instead of sleeping). FAKE_MODE picks a flaw: good, trustall (an
untrusted deck opens trusted and starts a worker), windowed (present_started fullscreen false), backplays (left
enters the previous step playing), noframe (no frame_shown), idonly (trusts a known deck id whatever its code),
installs (calls uv and makes HOME/runtime for an untrusted deck), coldopen (starts a worker even when every render
is cached), noready (never says deck_ready), appoldback (Back ignores back_to_opening). Opening a trusted deck
renders it at final quality into HOME/cache, starts a worker only if something was not cached, shows the first
slide's frame and says deck_ready."""
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile

MODE = os.environ.get("FAKE_MODE", "good")
DISPLAYS = [{"id": 1, "width": 1512.0, "height": 982.0, "primary": True}]


def die(msg):
    emit("error", message=msg)
    sys.exit(1)


def emit(event, **fields):
    print(json.dumps({"event": event, **fields}), flush=True)


def tool(env_name, *args):
    argv = shlex.split(os.environ[env_name]) + [str(a) for a in args]
    proc = subprocess.run(argv, capture_output=True, text=True, env=dict(os.environ, FAKE_MODE="good"))
    if proc.returncode != 0:
        die(f"{argv} failed: {proc.stderr[-2000:]}")
    return json.loads(proc.stdout)


class App:
    def __init__(self, home):
        self.home = home
        self.deck = None
        self.trusted = False
        self.worker = False
        self.emitted = set()
        self.slides = None
        self.presenting = None
        self.facts = {}

    def emit(self, event, **fields):
        self.emitted.add(event)
        emit(event, **fields)

    def store(self):
        path = self.home / "trust.json"
        return path, (json.loads(path.read_text()) if path.exists() else [])

    def record(self):
        info = tool("WS_SCN_TOOL", "info", self.deck)
        path, entries = self.store()
        entries = [e for e in entries if e["deck_id"] != info["deck_id"]]
        entries.append({"deck_id": info["deck_id"], "executable_hash": info["executable_hash"]})
        self.home.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(entries, indent=2))
        return info

    def opened(self, info, trusted):
        self.trusted = trusted
        self.slides = None
        self.emit("deck_opened", deck_id=info["deck_id"], trusted=trusted, slides=[s["id"] for s in info["slides"]])
        if not trusted:
            self.emit("untrusted_notice", deck_id=info["deck_id"])

    def steps(self):
        if self.slides is None:
            folder = pathlib.Path(tempfile.mkdtemp(prefix="fake-app-"))
            try:
                tool("WS_SCN_TOOL", "extract", self.deck, folder)
                self.slides = tool("WS_RUNTIME", "call", "--home", self.home, "deck.load",
                                   json.dumps({"dir": str(folder)}))["slides"]
            finally:
                shutil.rmtree(folder, ignore_errors=True)
        return self.slides

    def ready(self):
        """Render the open deck at final quality; a worker starts only for what is not cached (README)."""
        rendered = tool("WS_RENDER", "--home", self.home, "--cache", self.home / "cache", self.deck,
                        "--quality", "final")
        cached = all(st["frame_cached"] and st["clip_cached"] for s in rendered["slides"] for st in s["steps"])
        if not cached or MODE == "coldopen":
            self.start_worker()
        self.facts = {s["id"]: s.get("back_to_opening", False) for s in rendered["slides"]}
        first = rendered["slides"][0]
        if MODE != "noframe":
            self.emit("frame_shown", slide=first["id"], step=0,
                      png=str(self.drawn(first["steps"][0]["frame"], first["id"])))
        if MODE != "noready":
            self.emit("deck_ready")

    def start_worker(self):
        if not self.worker:
            self.worker = True
            self.emit("worker_started", pid=os.getpid())

    def select(self, slide, step):
        if not self.trusted:
            return
        self.start_worker()
        rendered = tool("WS_RENDER", "--home", self.home, "--cache", self.home / "cache", self.deck,
                        "--slide", slide, "--visible", f"{slide}:{step}")
        for s in rendered["slides"]:
            if s["id"] == slide:
                st = s["steps"][step] if isinstance(step, int) else next(x for x in s["steps"] if x["name"] == step)
                if MODE != "noframe":
                    self.emit("frame_shown", slide=slide, step=step, png=str(self.drawn(st["frame"], slide)))
                return
        die(f"no slide {slide}")

    def drawn(self, png, slide):
        """The fake worker leaves slides it does not know (hello) white: draw a mark on those, as the real one would."""
        from PIL import Image, ImageDraw
        with Image.open(png) as im:
            if im.convert("L").getextrema()[0] < 250:
                return png
            im = im.convert("RGB")
        ImageDraw.Draw(im).rectangle((660, 440, 1260, 640), fill=(20, 20, 20))
        out = self.home / "frames" / f"{slide}.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        im.save(out)
        return out

    # presenting
    def entry(self, step):
        return "playing" if step.get("autoplay") or not step.get("animated", True) else "first"

    def show(self):
        s, k, phase = self.presenting
        slides = self.steps()
        self.emit("step_shown", slide=slides[s]["id"], step=slides[s]["steps"][k]["name"], state=phase)

    def press(self, key):
        if self.presenting is None:
            return
        slides = self.steps()
        s, k, phase = self.presenting
        if key == "escape":
            self.presenting = None
            self.emit("present_ended")
            return
        if key in ("space", "right"):
            if phase == "first":
                phase = "playing"
            elif phase == "playing":
                phase = "held"
            elif k + 1 < len(slides[s]["steps"]):
                k += 1
                phase = self.entry(slides[s]["steps"][k])
            elif s + 1 < len(slides):
                s, k = s + 1, 0
                phase = self.entry(slides[s]["steps"][0])
        elif key == "left":
            back = "playing" if MODE == "backplays" else "held"
            if k > 0:
                k, phase = k - 1, back
            elif phase != "first" and self.facts.get(slides[s]["id"]) and MODE != "appoldback":
                phase = "first"
            elif s > 0:
                s = s - 1
                k, phase = len(slides[s]["steps"]) - 1, back
        if (s, k, phase) != self.presenting:
            self.presenting = (s, k, phase)
            self.show()

    def run(self, action):
        if "new_deck" in action:
            self.deck = action["new_deck"]
            tool("WS_SCN_TOOL", "create", self.deck, "--title", action.get("title", "Untitled"))
            self.opened(self.record(), True)
        elif "import_slide" in action:
            tool("WS_SCN_TOOL", "import-slide", self.deck, action["import_slide"])
            self.record()
            self.slides = None
        elif "open" in action:
            self.deck = action["open"]
            info = tool("WS_SCN_TOOL", "info", self.deck)
            _, entries = self.store()
            known = {"deck_id": info["deck_id"], "executable_hash": info["executable_hash"]} in entries
            if MODE == "idonly":
                known = any(e["deck_id"] == info["deck_id"] for e in entries)
            if MODE == "installs" and not known:      # quietly prepares a runtime for an untrusted deck
                uv = os.environ.get("SCENIMA_UV")
                if uv:
                    subprocess.run([uv, "sync"], capture_output=True)
                (self.home / "runtime").mkdir(parents=True, exist_ok=True)
            self.opened(info, known or MODE == "trustall")
            if self.trusted:
                self.ready()
        elif "select" in action:
            self.select(*action["select"])
        elif "present" in action:
            if not self.trusted:
                self.emit("present_refused", reason="this deck can't run code yet")
                return
            d = next((d for d in DISPLAYS if d["id"] == action["present"]), None)
            if d is None:
                die(f"no display {action['present']}")
            self.emit("present_started", display=d["id"], fullscreen=MODE != "windowed", width=d["width"],
                      height=d["height"])
            first = self.steps()[0]["steps"][0]
            self.presenting = (0, 0, self.entry(first))
            self.show()
        elif "key" in action:
            self.press(action["key"])
        elif "wait_for" in action:
            if action["wait_for"] not in self.emitted:
                die(f"timed out waiting for {action['wait_for']}")
        elif "sleep_ms" in action:
            if self.presenting and self.presenting[2] == "playing":
                s, k, _ = self.presenting
                self.presenting = (s, k, "held")
                self.show()
        elif "quit" in action:
            sys.exit(0)
        else:
            die(f"unknown action {action}")


def main(argv):
    if argv == ["--list-displays"]:
        print(json.dumps(DISPLAYS))
        return
    if argv[:1] != ["--automation"]:
        sys.exit(f"usage: fake_app.py --automation SCRIPT.json | --list-displays (got {argv})")
    home = pathlib.Path(os.environ["SCENIMA_HOME"])
    app = App(home)
    for action in json.loads(pathlib.Path(argv[1]).read_text()):
        app.run(action)


if __name__ == "__main__":
    main(sys.argv[1:])
