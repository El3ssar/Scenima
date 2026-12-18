"""Acceptance (format, W1 and S2): scn_tool reads and writes .scn v1 exactly as tests/sharing/README.md (".scn v1")
says, stores renders uncompressed and still reads v0 files.

Every property is verified independently of the tool: entries, dates, modes and hashes with zipfile and hashlib."""
import hashlib
import json
import os
import pathlib
import re
import struct
import sys
import time
import tomllib
import uuid
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # -I drops the script's folder from sys.path
from common import SCN_TOOL, WS_FIXTURES, cleanup, command, fail, ok, run, tempdir, tool  # noqa: E402

SRC = WS_FIXTURES / "format-deck"
TITLE = "Défense"
KEY = r"[0-9a-f]{64}"
RENDER = re.compile(rf"^renders/({KEY}\.(json|png)|{KEY}\.clips/({KEY}\.mp4|opening\.png|same_start\.json))$")
TABLE = re.compile(rf"^(manifest\.json|theme\.toml|editor\.json|slides/[^/]+\.py|lib/.+\.py|assets/{KEY})$")
DOS_1980 = (0, (0 << 9) | (1 << 5) | 1)   # local header time and date fields for 1980-01-01 00:00:00
RENDER_BYTES = 32 << 20                     # a stored clip this large must be copied, not re-encoded
RESAVE_SECONDS = 3.0


def sha(data):
    return hashlib.sha256(data).hexdigest()


def exec_hash(entries):
    """README formula over {path: bytes}: slides/ and lib/ entries sorted by path."""
    h = hashlib.sha256()
    for path in sorted(p for p in entries if p.startswith(("slides/", "lib/"))):
        data = entries[path]
        h.update(path.encode() + b"\0" + len(data).to_bytes(8, "little") + data)
    return h.hexdigest()


def read_zip(path):
    with zipfile.ZipFile(path) as z:
        return z.infolist(), {i.filename: z.read(i) for i in z.infolist()}


def lib_names(info):
    """info's lib list, normalised to paths under lib/ (the tool may give them with or without the prefix)."""
    return sorted(p[4:] if p.startswith("lib/") else p for p in info["lib"])


def check_written(path, what):
    """The deterministic-writing rules; returns {entry: bytes}."""
    data = pathlib.Path(path).read_bytes()
    infos, entries = read_zip(path)
    names = [i.filename for i in infos]
    if len(names) != len(set(names)):
        fail(f"{what}: duplicate entries {names}")
    for n in names:
        if not TABLE.match(n) and not RENDER.match(n):
            fail(f"{what}: entry {n!r} is outside the README's table")
    slides = sorted(n for n in names if n.startswith("slides/"))
    lib = sorted(n for n in names if n.startswith("lib/"))
    assets = sorted(n for n in names if n.startswith("assets/"))
    renders = sorted(n for n in names if n.startswith("renders/"))
    want = ["manifest.json", "theme.toml", "editor.json"] + slides + lib + assets + renders
    if names != want:
        fail(f"{what}: entry order {names}, expected {want}")
    offsets = [i.header_offset for i in infos]
    if offsets != sorted(offsets):
        fail(f"{what}: the local entries are not stored in the table's order")
    for i in infos:
        method = zipfile.ZIP_STORED if i.filename.startswith("renders/") else zipfile.ZIP_DEFLATED
        if i.compress_type != method:
            fail(f"{what}: {i.filename} has compression method {i.compress_type}, expected {method} "
                 "(renders stored, everything else deflated)")
        if i.date_time != (1980, 1, 1, 0, 0, 0):
            fail(f"{what}: {i.filename} is dated {i.date_time}, expected 1980-01-01 00:00:00")
        if (i.external_attr >> 16) & 0o7777 != 0o644:
            fail(f"{what}: {i.filename} has mode {oct((i.external_attr >> 16) & 0o7777)}, expected 0o644")
        if i.extra:
            fail(f"{what}: {i.filename} has a central extra field {i.extra!r}")
        local = data[i.header_offset:i.header_offset + 30]
        if local[:4] != b"PK\x03\x04":
            fail(f"{what}: no local header for {i.filename}")
        mtime, mdate = struct.unpack("<HH", local[10:14])
        name_len, extra_len = struct.unpack("<HH", local[26:30])
        if extra_len:
            fail(f"{what}: {i.filename} has a local extra field ({extra_len} bytes)")
        if (mtime, mdate) != DOS_1980:
            fail(f"{what}: {i.filename} local header is not dated 1980-01-01 00:00:00")
    raw = entries["manifest.json"]
    try:
        manifest = json.loads(raw)
    except ValueError as e:
        fail(f"{what}: manifest.json is not JSON: {e}")
    text = raw.decode("utf-8")
    redumps = {json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=a) for a in (False, True)}
    if text not in redumps and text not in {r + "\n" for r in redumps}:
        fail(f"{what}: manifest.json is not written with sorted keys and two-space indent: {text[:300]!r}")
    if manifest.get("format") != "scn" or manifest.get("version") != 1:
        fail(f"{what}: manifest format/version {manifest.get('format')!r}/{manifest.get('version')!r}")
    try:
        editor = json.loads(entries["editor.json"])
    except ValueError:
        fail(f"{what}: editor.json is not JSON")
    if editor != {}:
        fail(f"{what}: editor.json is {editor!r}, expected {{}} in v1")
    for n in assets:
        if sha(entries[n]) != n[len("assets/"):]:
            fail(f"{what}: {n} does not hold bytes with that SHA-256")
    for s in manifest.get("slides", []):
        if s.get("file") not in entries:
            fail(f"{what}: manifest slide {s} has no entry")
    for logical, h in manifest.get("assets", {}).items():
        if f"assets/{h}" not in entries:
            fail(f"{what}: manifest asset {logical} has no entry")
    return entries


def slide_keys(slides):
    """Slides as (id, file, class) dicts; a tool may add more keys to info's slides."""
    if not isinstance(slides, list) or not all(isinstance(s, dict) for s in slides):
        return slides
    return [{k: s.get(k) for k in ("id", "file", "class")} for s in slides]


def info_of(path):
    return tool(SCN_TOOL, "info", path)


def check_hash(info, entries, what):
    want = exec_hash(entries)
    if info.get("executable_hash") != want:
        fail(f"{what}: executable_hash {info.get('executable_hash')}, recomputed {want}")
    return want


def rejects(path, what, needle=None):
    proc = run(command(*SCN_TOOL) + ["info", str(path)], check=False, timeout=600)
    if proc.returncode == 0:
        fail(f"reading a deck with {what} must fail, but info exited 0 and printed {proc.stdout[:200]!r}")
    if not proc.stderr.strip():
        fail(f"reading a deck with {what} failed without a message on stderr")
    if needle and needle not in proc.stderr.lower():
        fail(f"reading a deck with {what}: the message should say {needle!r}, got {proc.stderr.strip()[:300]!r}")


# ── a hand-written v0 deck (stored entries, other dates, compact unsorted JSON) ─────────────────────────────
HAND_ID = "6f1c2a3b-4d5e-4f60-8a7b-9c0d1e2f3a4b"
HELLO = b"from scenima import *\n\n\nclass Hello(Slide):\n    def script(self):\n        self.start()\n"
UTIL = b"X = 1\n"
ASSET = b"hand-written asset\n"


def hand_manifest(**changes):
    m = {"title": "Hand", "version": 0, "format": "scn", "deck_id": HAND_ID,
         "slides": [{"id": "hello", "file": "slides/hello.py", "class": "Hello"}],
         "assets": {"data/x.txt": sha(ASSET)}}
    m.update(changes)
    return json.dumps(m, separators=(",", ":")).encode()


def hand_entries(manifest=None):
    return [("manifest.json", manifest if manifest is not None else hand_manifest()),
            ("theme.toml", b'[colors]\nBG = "#000000"\n'), ("editor.json", b"{}"),
            ("slides/hello.py", HELLO), ("lib/util.py", UTIL), (f"assets/{sha(ASSET)}", ASSET)]


def write_hand(path, entries):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in entries:
            i = zipfile.ZipInfo(name, (2021, 5, 6, 7, 8, 10))
            i.compress_type = zipfile.ZIP_STORED
            i.external_attr = 0o100600 << 16
            z.writestr(i, data)
    with zipfile.ZipFile(path) as z:   # the flaw must survive zipfile's own name handling
        if z.namelist() != [n for n, _ in entries]:
            fail(f"the check could not write the names {[n for n, _ in entries]} (got {z.namelist()})")
    return path


work = tempdir("format")
try:
    # build ───────────────────────────────────────────────────────────────────────────────────────────────
    deck = work / "deck.scn"
    built = tool(SCN_TOOL, "build", SRC, deck, "--title", TITLE)
    try:
        uuid.UUID(str(built.get("deck_id")))
    except ValueError:
        fail(f"build: deck_id {built.get('deck_id')!r} is not a UUID")
    entries = check_written(deck, "build")
    ok("build writes the entry table in order, deflated, 1980-01-01, mode 0644, no extra fields, sorted JSON")

    manifest = json.loads(entries["manifest.json"])
    want_slides = [{"id": "alpha", "file": "slides/alpha.py", "class": "Alpha"},
                   {"id": "alpha_2", "file": "slides/alpha.py", "class": "Beta"},
                   {"id": "gamma", "file": "slides/gamma.py", "class": "Gamma"}]
    src_assets = {p.relative_to(SRC / "assets").as_posix(): p.read_bytes()
                  for p in sorted((SRC / "assets").rglob("*")) if p.is_file()}
    want_assets = {k: sha(v) for k, v in src_assets.items()}
    src_files = {f"slides/{p.name}": p.read_bytes() for p in (SRC / "slides").glob("*.py")}
    src_files |= {"lib/" + p.relative_to(SRC / "lib").as_posix(): p.read_bytes() for p in (SRC / "lib").rglob("*.py")}
    if manifest.get("deck_id") != built["deck_id"] or manifest.get("title") != TITLE:
        fail(f"manifest deck_id/title {manifest.get('deck_id')!r}/{manifest.get('title')!r}")
    if manifest.get("slides") != want_slides:
        fail(f"manifest slides {manifest.get('slides')}, expected {want_slides}")
    if manifest.get("assets") != want_assets:
        fail(f"manifest assets {manifest.get('assets')}, expected {want_assets}")
    code = {n: b for n, b in entries.items() if n.startswith(("slides/", "lib/"))}
    if code != src_files:
        fail(f"slide and lib entries {sorted(code)} differ from the source {sorted(src_files)} (names or bytes)")
    if sorted(n for n in entries if n.startswith("assets/")) != sorted(f"assets/{h}" for h in want_assets.values()):
        fail("the asset entries are not the source assets named by their SHA-256")
    if tomllib.loads(entries["theme.toml"].decode()) != tomllib.loads((SRC / "theme.toml").read_text()):
        fail("theme.toml in the deck differs from the source theme")
    ok("manifest: title, ids alpha, alpha_2, gamma, classes, files and asset hashes; code and theme carried over")

    if any(n.startswith("renders/") for n in entries):
        fail("build wrote renders/ entries; a deck built from source holds no renders")
    info = info_of(deck)
    if info.get("deck_id") != built["deck_id"] or info.get("title") != TITLE or info.get("version") != 1:
        fail(f"info deck_id/title/version: {info.get('deck_id')!r} {info.get('title')!r} {info.get('version')!r}")
    if slide_keys(info.get("slides")) != want_slides:
        fail(f"info slides {info.get('slides')}, expected {want_slides}")
    if lib_names(info) != ["helpers/__init__.py", "helpers/shapes.py"]:
        fail(f"info lib {info.get('lib')}")
    if info.get("assets") != want_assets:
        fail(f"info assets {info.get('assets')}, expected {want_assets}")
    if "2a9d8f" not in json.dumps(info.get("theme")).lower():
        fail(f"info theme does not carry the source theme: {info.get('theme')!r}")
    deck_hash = check_hash(info, entries, "build")
    ok(f"info agrees; executable_hash {deck_hash[:12]}… matches the README formula")

    # determinism ─────────────────────────────────────────────────────────────────────────────────────────
    again = work / "resaved.scn"
    tool(SCN_TOOL, "resave", deck, again)
    if again.read_bytes() != deck.read_bytes():
        fail("open-then-save changed bytes")
    before = deck.read_bytes()
    rebuilt = tool(SCN_TOOL, "build", SRC, deck, "--title", TITLE)
    if rebuilt.get("deck_id") != built["deck_id"]:
        fail(f"building into an existing deck gave a new deck id {rebuilt.get('deck_id')} (was {built['deck_id']})")
    if deck.read_bytes() != before:
        fail("building the same source into the same deck changed bytes")
    ok("resave changes no byte; rebuilding into the deck keeps its id and its bytes")

    # extract ─────────────────────────────────────────────────────────────────────────────────────────────
    out = work / "extracted"
    tool(SCN_TOOL, "extract", deck, out)
    expected = dict(src_files)
    expected["theme.toml"] = entries["theme.toml"]
    expected |= {f"assets/{k}": v for k, v in src_assets.items()}
    for rel, data in expected.items():
        p = out / rel
        if not p.is_file():
            fail(f"extract: {rel} is missing")
        if p.read_bytes() != data:
            fail(f"extract: {rel} has the wrong bytes")
    hashed = [p for p in (out / "assets").rglob("*") if p.is_file() and re.fullmatch(r"[0-9a-f]{64}", p.name)]
    if hashed:
        fail(f"extract: assets left under their hash names: {[p.name[:12] for p in hashed]}")
    ok("extract writes slides, lib, theme.toml and assets under their logical paths")

    # a hand-written deck is read ─────────────────────────────────────────────────────────────────────────
    hand = write_hand(work / "hand.scn", hand_entries())
    hinfo = info_of(hand)
    if hinfo.get("deck_id") != HAND_ID or hinfo.get("title") != "Hand" or hinfo.get("version") != 0:
        fail(f"hand-written deck: info {hinfo}")
    if slide_keys(hinfo.get("slides")) != [{"id": "hello", "file": "slides/hello.py", "class": "Hello"}]:
        fail(f"hand-written deck: slides {hinfo.get('slides')}")
    if lib_names(hinfo) != ["util.py"] or hinfo.get("assets") != {"data/x.txt": sha(ASSET)}:
        fail(f"hand-written deck: lib {hinfo.get('lib')} assets {hinfo.get('assets')}")
    check_hash(hinfo, dict(hand_entries()), "hand-written deck")
    norm = work / "hand-resaved.scn"
    tool(SCN_TOOL, "resave", hand, norm)
    check_written(norm, "resave of a hand-written deck")
    norm2 = work / "hand-resaved2.scn"
    tool(SCN_TOOL, "resave", norm, norm2)
    if norm.read_bytes() != norm2.read_bytes():
        fail("resaving a resaved hand-written deck changed bytes")
    if json.loads(zipfile.ZipFile(norm).read("manifest.json")).get("version") != 1:
        fail("resaving a v0 deck must write version 1")
    ok("a hand-written v0 deck (stored, other dates, compact JSON) is read, and resaving it writes a normal v1 deck")

    # renders ─────────────────────────────────────────────────────────────────────────────────────────────
    key = [sha(f"key{i}".encode()) for i in range(3)]
    big = os.urandom(RENDER_BYTES)
    stored = {f"renders/{key[0]}.json": b'{"id":"hello","title":"Hello","steps":[]}',
              f"renders/{key[1]}.png": b"\x89PNG fake frame",
              f"renders/{key[2]}.clips/{key[1]}.mp4": big,
              f"renders/{key[2]}.clips/opening.png": b"\x89PNG fake opening",
              f"renders/{key[2]}.clips/same_start.json": b"true"}
    with_renders = write_hand(work / "renders.scn", hand_entries(hand_manifest(version=1)) + list(stored.items()))
    rinfo = info_of(with_renders)
    if sorted(rinfo.get("renders") or []) != sorted(n[len("renders/"):] for n in stored):
        fail(f"info renders {rinfo.get('renders')}, expected the stored names {sorted(n[8:] for n in stored)}")
    check_hash(rinfo, dict(hand_entries()), "a deck with renders (renders are not executable)")
    kept = work / "renders-resaved.scn"
    started = time.monotonic()
    tool(SCN_TOOL, "resave", with_renders, kept)
    seconds = time.monotonic() - started
    after = check_written(kept, "resave of a deck with renders")
    for name, data in stored.items():
        if after.get(name) != data:
            fail(f"resave changed or dropped {name}")
    if seconds > RESAVE_SECONDS:
        fail(f"resaving a deck with {RENDER_BYTES >> 20} MB of renders took {seconds:.1f} s, expected under "
             f"{RESAVE_SECONDS} s (stored renders are copied, not re-encoded)")
    again2 = work / "renders-resaved2.scn"
    tool(SCN_TOOL, "resave", kept, again2)
    if again2.read_bytes() != kept.read_bytes():
        fail("resaving a deck with renders twice changed bytes")
    lib_src = work / "edit.py"
    lib_src.write_bytes(b"Z = 1\n")
    tool(SCN_TOOL, "set-lib", kept, "edit.py", lib_src)
    tool(SCN_TOOL, "import-slide", kept, SRC / "slides" / "gamma.py")
    edited = check_written(kept, "edits of a deck with renders")
    if {n: d for n, d in edited.items() if n.startswith("renders/")} != stored:
        fail("set-lib or import-slide changed the stored renders; dev-tool edits keep them as they are")
    out_r = work / "renders-extracted"
    tool(SCN_TOOL, "extract", kept, out_r)
    if (out_r / "renders").exists():
        fail("extract wrote renders/ into the worker folder")
    ok(f"renders/ entries are read, listed by info, kept byte for byte and stored uncompressed by resave "
       f"({RENDER_BYTES >> 20} MB in {seconds:.1f} s) and by edits, left out of the hash and of extract")

    # rejections ──────────────────────────────────────────────────────────────────────────────────────────
    def variant(name, entries):
        return write_hand(work / f"bad-{name}.scn", entries)

    base = hand_entries()
    rejects(variant("version", hand_entries(hand_manifest(version=2))), "version 2", needle="newer")
    for bad in ("renders/notes.txt", f"renders/{sha(b'x')}.mp4", f"renders/{sha(b'x')}.clips/evil.py",
                f"renders/{sha(b'x')}.clips/{sha(b'y')}.clips/opening.png", "renders/../x.png", f"renders/{'A' * 64}.png"):
        rejects(variant("render" + str(abs(hash(bad)) % 10000), base + [(bad, b"x")]), f"a renders/ entry {bad!r}")
    rejects(variant("nomanifest", base[1:]), "no manifest.json")
    rejects(variant("badjson", hand_entries(b'{"format": "scn", "version": 0,')), "invalid manifest JSON")
    rejects(variant("outside", base + [("notes.txt", b"hi")]), "an entry outside the table (notes.txt)")
    rejects(variant("dotdot", base + [("lib/../evil.py", b"x")]), "a '..' path (lib/../evil.py)")
    rejects(variant("dotdot2", base + [("../x.py", b"x")]), "a '..' path (../x.py)")
    rejects(variant("absolute", base + [("/slides/abs.py", b"x")]), "an absolute path (/slides/abs.py)")
    rejects(variant("absolute2", base + [("/x", b"x")]), "an absolute path (/x)")
    rejects(variant("backslash", base + [("slides\\evil.py", b"x")]), "a backslash path (slides\\evil.py)")
    wrong = [(n, b"tampered\n" if n.startswith("assets/") else d) for n, d in base]
    rejects(variant("assetbytes", wrong), "an asset whose bytes do not match its name")
    gone = hand_manifest(slides=[{"id": "hello", "file": "slides/hello.py", "class": "Hello"},
                                 {"id": "gone", "file": "slides/gone.py", "class": "Gone"}])
    rejects(variant("noslide", hand_entries(gone)), "a manifest slide file with no entry")
    rejects(variant("noasset", hand_entries(hand_manifest(assets={"data/x.txt": sha(ASSET), "y.bin": sha(b"y")}))),
            "a manifest asset with no entry")
    dup = hand_manifest(slides=[{"id": "hello", "file": "slides/hello.py", "class": "Hello"},
                                {"id": "hello", "file": "slides/hello.py", "class": "Hello"}])
    rejects(variant("dupid", hand_entries(dup)), "a duplicate slide id")
    ok("reading rejects version 2, renders/ entries the README does not name, missing/invalid manifest, foreign, '..', "
       "absolute and backslash entries, bad asset bytes, missing slide and asset entries, duplicate ids")

    # create, import-slide, set-lib, add-asset ────────────────────────────────────────────────────────────
    fresh = work / "fresh.scn"
    created = tool(SCN_TOOL, "create", fresh, "--title", TITLE)
    cinfo = info_of(fresh)
    if cinfo.get("deck_id") != created.get("deck_id") or cinfo.get("title") != TITLE:
        fail(f"create: info {cinfo}")
    if slide_keys(cinfo.get("slides")) != [] or lib_names(cinfo) != [] or cinfo.get("assets") != {}:
        fail(f"create must give an empty deck, info says {cinfo}")
    check_written(fresh, "create")
    default_theme = (b'[colors]\nBG = "#FFFFFF"\nINK = "#14213D"\nTEXT = "#2B2D42"\nMUTED = "#8D99AE"\n\n'
                     b'[fonts]\nBODY = "Avenir Next"\n')
    with zipfile.ZipFile(fresh) as z:
        if z.read("theme.toml") != default_theme:
            fail(f"create: theme.toml is {z.read('theme.toml')!r}, expected the README's default theme")
    added = tool(SCN_TOOL, "import-slide", fresh, SRC / "slides" / "alpha.py")
    if slide_keys(added.get("added")) != want_slides[:2]:
        fail(f"import-slide alpha.py added {added.get('added')}, expected {want_slides[:2]}")
    e1 = check_written(fresh, "import-slide")
    i1 = info_of(fresh)
    if slide_keys(i1.get("slides")) != want_slides[:2]:
        fail(f"after import-slide, info slides {i1.get('slides')}")
    h1 = check_hash(i1, e1, "import-slide")
    if h1 == cinfo.get("executable_hash"):
        fail("import-slide did not change the executable hash")

    lib_src = work / "extra.py"
    lib_src.write_bytes(b"Y = 2\n")
    setlib = tool(SCN_TOOL, "set-lib", fresh, "helpers/extra.py", lib_src)
    if setlib.get("path") not in ("lib/helpers/extra.py", "helpers/extra.py"):
        fail(f"set-lib printed {setlib}")
    e2 = check_written(fresh, "set-lib")
    if e2.get("lib/helpers/extra.py") != b"Y = 2\n":
        fail("set-lib did not store lib/helpers/extra.py")
    h2 = check_hash(info_of(fresh), e2, "set-lib")
    if h2 == h1:
        fail("set-lib did not change the executable hash")
    lib_src.write_bytes(b"Y = 3\n")
    tool(SCN_TOOL, "set-lib", fresh, "helpers/extra.py", lib_src)
    e2b = check_written(fresh, "set-lib (replace)")
    if e2b.get("lib/helpers/extra.py") != b"Y = 3\n":
        fail("set-lib did not replace lib/helpers/extra.py")
    h2 = check_hash(info_of(fresh), e2b, "set-lib (replace)")

    csv = SRC / "assets" / "data" / "a.csv"
    asset = tool(SCN_TOOL, "add-asset", fresh, "data/a.csv", csv)
    if asset.get("logical") != "data/a.csv" or asset.get("sha256") != sha(csv.read_bytes()):
        fail(f"add-asset printed {asset}")
    e3 = check_written(fresh, "add-asset")
    i3 = info_of(fresh)
    if i3.get("assets") != {"data/a.csv": sha(csv.read_bytes())}:
        fail(f"after add-asset, info assets {i3.get('assets')}")
    if check_hash(i3, e3, "add-asset") != h2:
        fail("add-asset changed the executable hash (assets are not executable)")

    tool(SCN_TOOL, "import-slide", fresh, SRC / "slides" / "gamma.py")
    e4 = check_written(fresh, "second import-slide")
    i4 = info_of(fresh)
    if slide_keys(i4.get("slides")) != want_slides:
        fail(f"after importing gamma.py, info slides {i4.get('slides')}")
    if check_hash(i4, e4, "second import-slide") == h2:
        fail("importing a second slide file did not change the executable hash")
    if i4.get("deck_id") != created.get("deck_id"):
        fail(f"import-slide, set-lib and add-asset changed the deck id: {created.get('deck_id')} -> {i4.get('deck_id')}")
    ok("create gives an empty deck; import-slide adds alpha and alpha_2; edits keep the deck id; the executable hash changes on "
       "import-slide and set-lib, not on add-asset")

    # no trust store ───────────────────────────────────────────────────────────────────────────────────────
    home = work / "home"
    proc = run(command(*SCN_TOOL) + ["trust", str(fresh), "--home", str(home)], check=False, timeout=600)
    if proc.returncode == 0 or (home / "trust.json").exists():
        fail(f"scn_tool trust still works (exit {proc.returncode}); the trust store is gone (README \"Opening decks\")")
    ok("scn_tool has no trust subcommand and writes no trust.json")
finally:
    cleanup(work)
