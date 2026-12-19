"""A stand-in for scn_tool (README ".scn v1"), for the negative controls. FAKE_MODE picks a flaw:
good, order (manifest not first), dates (current time), stored (no deflate), accept (reads anything),
exechash (theme counted as executable), extract (assets not materialised), newid (build forgets the deck id),
trust (keeps a trust subcommand), json (unsorted manifest keys), editnewid (edits give the deck a new id),
v0write (writes version 0), nov0 (rejects version 0 files), renderdeflate (deflates renders), droprenders (a save
drops the stored renders), renderaccept (accepts any renders/ name), slowrenders (re-encodes renders slowly)."""
import hashlib
import io
import json
import os
import pathlib
import re
import sys
import time
import uuid
import zipfile

MODE = os.environ.get("FAKE_MODE", "good")
CLASS = re.compile(r"^class\s+(\w+)\s*\(\s*Slide\s*\)", re.M)
SAFE = re.compile(r"^(manifest\.json|theme\.toml|editor\.json|slides/[^/]+\.py|lib/.+\.py|assets/[0-9a-f]{64})$")
KEY = r"[0-9a-f]{64}"
RENDER = re.compile(rf"^renders/({KEY}\.(json|png)|{KEY}\.clips/({KEY}\.mp4|opening\.png|same_start\.json))$")


def die(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(1)


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Deck:
    def __init__(self, title="Untitled", deck_id=None):
        self.deck_id = deck_id or str(uuid.uuid4())
        self.title = title
        self.theme = b'[colors]\nBG = "#FFFFFF"\nINK = "#14213D"\nTEXT = "#2B2D42"\nMUTED = "#8D99AE"\n\n[fonts]\nBODY = "Avenir Next"\n'
        self.editor = b"{}"
        self.slides = []        # [{"id","file","class"}]
        self.files = {}         # slides/... and lib/... -> bytes
        self.assets = {}        # logical -> bytes
        self.renders = {}       # NAME (under renders/) -> bytes
        self.version = 1

    def manifest(self):
        return {"format": "scn", "version": 0 if MODE == "v0write" else 1, "deck_id": self.deck_id, "title": self.title,
                "slides": self.slides, "assets": {k: sha(v) for k, v in sorted(self.assets.items())}}

    def exec_hash(self):
        h = hashlib.sha256()
        items = sorted((p, b) for p, b in self.files.items())
        if MODE == "exechash":
            items.append(("theme.toml", self.theme))
        for path, data in items:
            h.update(path.encode() + b"\0" + len(data).to_bytes(8, "little") + data)
        return h.hexdigest()

    def import_slide(self, name, code):
        stem = pathlib.Path(name).stem
        file = f"slides/{stem}.py"
        self.files[file] = code
        added = []
        for i, cls in enumerate(CLASS.findall(code.decode())):
            sid = stem if i == 0 else f"{stem}_{i + 1}"
            self.slides = [s for s in self.slides if s["id"] != sid]
            entry = {"class": cls, "file": file, "id": sid}
            self.slides.append(entry)
            added.append(entry)
        return added

    def save(self, path):
        man = json.dumps(self.manifest(), indent=2, sort_keys=(MODE != "json"), ensure_ascii=False).encode()
        entries = [("manifest.json", man), ("theme.toml", self.theme), ("editor.json", self.editor)]
        entries += sorted((p, b) for p, b in self.files.items() if p.startswith("slides/"))
        entries += sorted((p, b) for p, b in self.files.items() if p.startswith("lib/"))
        entries += sorted((f"assets/{sha(b)}", b) for b in {sha(b): b for b in self.assets.values()}.values())
        if MODE != "droprenders":
            entries += sorted((f"renders/{n}", b) for n, b in self.renders.items())
        if MODE == "order":
            entries = entries[1:] + entries[:1]
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for name, data in entries:
                info = zipfile.ZipInfo(name, time.localtime()[:6] if MODE == "dates" else (1980, 1, 1, 0, 0, 0))
                render = name.startswith("renders/")
                info.compress_type = zipfile.ZIP_STORED if MODE == "stored" or (
                    render and MODE != "renderdeflate") else zipfile.ZIP_DEFLATED
                if render and MODE == "slowrenders":
                    time.sleep(len(data) / (4 << 20))
                info.external_attr = 0o100644 << 16
                info.create_system = 3
                z.writestr(info, data)
        pathlib.Path(path).write_bytes(buf.getvalue())

    @classmethod
    def open(cls, path):
        try:
            z = zipfile.ZipFile(path)
        except Exception as e:  # noqa: BLE001
            die(f"not a zip: {e}")
        names = z.namelist()
        if MODE != "accept":
            for n in names:
                if ".." in n.split("/") or n.startswith("/") or "\\" in n:
                    die(f"unexpected entry {n!r}")
                if not SAFE.match(n) and not RENDER.match(n) and not (MODE == "renderaccept" and n.startswith("renders/")):
                    die(f"unexpected entry {n!r}")
        if "manifest.json" not in names:
            die("no manifest")
        try:
            m = json.loads(z.read("manifest.json"))
        except Exception as e:  # noqa: BLE001
            die(f"bad manifest: {e}")
        if MODE != "accept":
            if m.get("format") != "scn" or not isinstance(m.get("version"), int):
                die("bad manifest")
            if m["version"] > 1:
                die("newer format")
            if m["version"] == 0 and MODE == "nov0":
                die("old format")
            ids = [s["id"] for s in m.get("slides", [])]
            if len(ids) != len(set(ids)):
                die("duplicate slide id")
            for s in m.get("slides", []):
                if s["file"] not in names:
                    die(f"missing {s['file']}")
            for logical, h in m.get("assets", {}).items():
                if f"assets/{h}" not in names:
                    die(f"missing asset {logical}")
                if sha(z.read(f"assets/{h}")) != h:
                    die(f"asset {logical} does not match its hash")
        d = cls(m.get("title", ""), m.get("deck_id"))
        d.slides = m.get("slides", [])
        d.theme = z.read("theme.toml") if "theme.toml" in names else d.theme
        d.editor = z.read("editor.json") if "editor.json" in names else d.editor
        for n in names:
            if n.startswith(("slides/", "lib/")):
                d.files[n] = z.read(n)
        for logical, h in m.get("assets", {}).items():
            if f"assets/{h}" in names:
                d.assets[logical] = z.read(f"assets/{h}")
        d.renders = {n[len("renders/"):]: z.read(n) for n in names if n.startswith("renders/")}
        d.version = m.get("version")
        return d


def out(obj):
    print(json.dumps(obj))


def build(src, dest, title):
    src = pathlib.Path(src)
    old = Deck.open(dest).deck_id if pathlib.Path(dest).exists() and MODE != "newid" else None
    d = Deck(title or src.name, old)
    if (src / "theme.toml").exists():
        d.theme = (src / "theme.toml").read_bytes()
    for f in sorted((src / "slides").glob("*.py")):
        d.import_slide(f.name, f.read_bytes())
    for f in sorted((src / "lib").rglob("*.py")) if (src / "lib").exists() else []:
        d.files["lib/" + f.relative_to(src / "lib").as_posix()] = f.read_bytes()
    for f in sorted((src / "assets").rglob("*")) if (src / "assets").exists() else []:
        if f.is_file():
            d.assets[f.relative_to(src / "assets").as_posix()] = f.read_bytes()
    d.save(dest)
    out({"deck_id": d.deck_id, "path": str(dest)})


def main(argv):
    cmd, args = argv[0], argv[1:]
    opt = {}
    pos = []
    i = 0
    while i < len(args):
        if args[i].startswith("--"):
            opt[args[i][2:]] = args[i + 1]
            i += 2
        else:
            pos.append(args[i])
            i += 1
    if cmd == "create":
        d = Deck(opt.get("title", "Untitled"))
        d.save(pos[0])
        out({"deck_id": d.deck_id, "path": pos[0]})
    elif cmd == "build":
        build(pos[0], pos[1], opt.get("title"))
    elif cmd == "import-slide":
        d = Deck.open(pos[0])
        if MODE == "editnewid":
            d.deck_id = str(uuid.uuid4())
        added = d.import_slide(pathlib.Path(pos[1]).name, pathlib.Path(pos[1]).read_bytes())
        d.save(pos[0])
        out({"added": added})
    elif cmd == "set-lib":
        d = Deck.open(pos[0])
        d.files["lib/" + pos[1]] = pathlib.Path(pos[2]).read_bytes()
        d.save(pos[0])
        out({"path": "lib/" + pos[1]})
    elif cmd == "add-asset":
        d = Deck.open(pos[0])
        d.assets[pos[1]] = pathlib.Path(pos[2]).read_bytes()
        d.save(pos[0])
        out({"logical": pos[1], "sha256": sha(d.assets[pos[1]])})
    elif cmd == "info":
        d = Deck.open(pos[0])
        out({"deck_id": d.deck_id, "title": d.title, "version": d.version, "slides": d.slides,
             "renders": sorted(d.renders),
             "lib": sorted(p for p in d.files if p.startswith("lib/")),
             "assets": {k: sha(v) for k, v in sorted(d.assets.items())},
             "theme": d.theme.decode(), "executable_hash": d.exec_hash()})
    elif cmd == "extract":
        d = Deck.open(pos[0])
        root = pathlib.Path(pos[1])
        for name, data in [("manifest.json", json.dumps(d.manifest(), indent=2, sort_keys=True).encode()),
                           ("theme.toml", d.theme), ("editor.json", d.editor), *d.files.items()]:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(data)
        for logical, data in d.assets.items():
            where = root / "assets" / (sha(data) if MODE == "extract" else logical)
            where.parent.mkdir(parents=True, exist_ok=True)
            where.write_bytes(data)
        out({"dir": str(root)})
    elif cmd == "resave":
        Deck.open(pos[0]).save(pos[1])
        out({"path": pos[1]})
    elif cmd == "trust" and MODE == "trust":
        d = Deck.open(pos[0])
        home = pathlib.Path(opt["home"])
        home.mkdir(parents=True, exist_ok=True)
        store = home / "trust.json"
        entries = json.loads(store.read_text()) if store.exists() else []
        entries.append({"deck_id": d.deck_id, "executable_hash": d.exec_hash()})
        store.write_text(json.dumps(entries, indent=2))
        out({"deck_id": d.deck_id, "executable_hash": d.exec_hash()})
    else:
        die(f"unknown command {cmd}")


if __name__ == "__main__":
    main(sys.argv[1:])
