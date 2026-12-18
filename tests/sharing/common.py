"""Shared helpers for the sharing checks (run by run.sh: Python 3.12, NumPy, Pillow, PyYAML).

A check runs in a projection that holds only its declared source files (README "How the checks run"). It never
writes there. Everything it keeps between runs lives in the checks cache (SCENIMA_CHECKS, set by run.sh): the Rust
build folders, the shared Scenima home (runtime and render cache) and the check environment. Everything else goes in
a private temporary folder that Foreman removes."""
import contextlib
import fcntl
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = ROOT / "tests" / "sharing"
FIXTURES = HERE / "fixtures"
WS_FIXTURES = ROOT / "tests" / "walking-skeleton" / "fixtures"   # walking-skeleton's fixtures, reused as they are
REFERENCE = WS_FIXTURES / "reference"
CHECKS = pathlib.Path(os.environ.get("SCENIMA_CHECKS") or tempfile.mkdtemp(prefix="scenima-checks-"))
CLIP_BOX = (100, 175, 1720, 820)                      # x, y, w, h: where the defense deck's Manim clips sit
PLOT_BOX = (100, 180, 1720, 780)                      # where Optima's picture sits
CLIP_MS = 3000                                        # ms: longer than any clip of the ported deck (the longest ~2 s)


def fail(message):
    sys.exit(f"FAIL: {message}")


def ok(message):
    print(f"ok: {message}", flush=True)


def tempdir(name):
    return pathlib.Path(tempfile.mkdtemp(prefix=f"sh-{name}-"))


def cleanup(*paths):
    for p in paths:
        shutil.rmtree(p, ignore_errors=True)


# ── the Rust build, shared through the checks cache ─────────────────────────────────────────────────────────
# One build folder per kind ("bin", "clippy", "test"), each with its own lock, copy of the sources (ws/) and
# CARGO_TARGET_DIR (target/). Under the lock the copy is brought to the projection's exact content: changed files
# are rewritten (so cargo sees them as new), unchanged files keep their old times, others are deleted. Built tools are
# copied out to a private folder before the lock is released, so a later build never changes a running check's tools.
RUST_INPUTS = ("Cargo.toml", "Cargo.lock", "rust-toolchain.toml", "crates/", "python/")
TEST_INPUTS = RUST_INPUTS + ("tests/walking-skeleton/fixtures/",)    # Rust tests read fixtures from there


@contextlib.contextmanager
def locked(name):
    CHECKS.mkdir(parents=True, exist_ok=True)
    with open(CHECKS / f"{name}.lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def sync(prefixes, dest):
    """Make dest hold exactly ROOT's files under prefixes, rewriting only files whose bytes differ."""
    wanted = set()
    for prefix in prefixes:
        base = ROOT / prefix
        if base.is_file():
            wanted.add(prefix)
        elif base.is_dir():
            wanted.update(p.relative_to(ROOT).as_posix() for p in base.rglob("*") if p.is_file())
    dest.mkdir(parents=True, exist_ok=True)
    for rel in sorted(wanted):
        src, dst = ROOT / rel, dest / rel
        data = src.read_bytes()
        if not dst.is_file() or dst.read_bytes() != data:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.unlink(missing_ok=True)
            dst.write_bytes(data)
            dst.chmod(src.stat().st_mode & 0o777)
    for path in sorted(dest.rglob("*"), reverse=True):
        rel = path.relative_to(dest).as_posix()
        if path.is_file() and rel not in wanted:
            path.unlink()
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()


def cargo(kind, args, prefixes=RUST_INPUTS, timeout=1800, target="target"):
    """Run cargo in the kind's build folder (the caller holds its lock); returns (ws, target). Fails the check on
    error."""
    folder = CHECKS / kind
    ws, target = folder / "ws", folder / target
    sync(prefixes, ws)
    env = dict(os.environ, CARGO_TARGET_DIR=str(target))
    proc = subprocess.run(["cargo", *args], cwd=ws, env=env, timeout=timeout)
    if proc.returncode != 0:
        fail(f"cargo {' '.join(args)} exited {proc.returncode}")
    return ws, target


def copy(src, dst):
    if sys.platform == "darwin":
        subprocess.run(["cp", "-c", str(src), str(dst)], check=True)   # a clone on APFS: instant
    else:
        shutil.copy2(src, dst)


TOOLS = {"scn_tool": "scn-core", "runtime": "scn-runtime", "render": "scn-runtime", "player": "scn-media"}
_built = {}


def built(name):
    """Path of a built tool (scn_tool, runtime, render, player, player-ffmpeg, scenima), private to this
    check. The first call builds every tool once; tools whose source does not exist yet are skipped."""
    if not _built:
        out = tempdir("bin")
        args = ["build", "--locked", "-q"]
        for tool_name, package in TOOLS.items():
            if (ROOT / "crates" / package / "examples" / f"{tool_name}.rs").is_file():
                args += ["-p", package, "--example", tool_name]
        args += ["-p", "scenima", "--bin", "scenima"]
        with locked("bin"):
            _, target = cargo("bin", args)
            for tool_name in [*TOOLS, "scenima"]:
                src = target / "debug" / ("scenima" if tool_name == "scenima" else f"examples/{tool_name}")
                if src.is_file():
                    copy(src, out / tool_name)
                    _built[tool_name] = out / tool_name
        _built["_out"] = out
    if name == "player-ffmpeg" and name not in _built:
        with locked("bin"):
            # Its own target folder: the default player's binary is never overwritten by this one.
            _, target = cargo("bin", ["build", "--locked", "-q", "-p", "scn-media", "--features", "ffmpeg",
                                      "--example", "player"], target="target-ffmpeg")
            copy(target / "debug" / "examples" / "player", _built["_out"] / "player-ffmpeg")
            _built[name] = _built["_out"] / "player-ffmpeg"
    if name not in _built:
        fail(f"no {name} was built (its source is missing)")
    return _built[name]


def command(env_name, default):
    """The tool under test: the built tool, or an override (used by the negative controls)."""
    value = os.environ.get(env_name)
    if value:
        return shlex.split(value)
    return [str(built(default[0])), *default[1:]]


SCN_TOOL = ("SH_SCN_TOOL", ["scn_tool"])
RUNTIME = ("SH_RUNTIME", ["runtime"])
RENDER = ("SH_RENDER", ["render"])
PLAYER = ("SH_PLAYER", ["player"])
PLAYER_FFMPEG = ("SH_PLAYER_FFMPEG", ["player-ffmpeg"])
APP = ("SH_APP", ["scenima"])
EXPORT = ("SH_EXPORT", ["scenima", "export"])


def run(argv, timeout=1800, check=True, env=None, cwd=None):
    """Run a command; returns the CompletedProcess. With check, a non-zero exit fails the check."""
    full_env = dict(os.environ, **(env or {}))
    try:
        proc = subprocess.run(argv, cwd=cwd or ROOT, capture_output=True, text=True, timeout=timeout, env=full_env)
    except subprocess.TimeoutExpired:
        fail(f"{' '.join(map(str, argv))} took longer than {timeout} s")
    if check and proc.returncode != 0:
        fail(f"{' '.join(map(str, argv))} exited {proc.returncode}\n{proc.stderr[-4000:]}")
    return proc


def tool(spec, *args, timeout=1800, env=None, check=True):
    """Run a dev tool (spec from above) and parse the single JSON value it prints."""
    argv = command(*spec) + [str(a) for a in args]
    proc = run(argv, timeout=timeout, env=env, check=check)
    if not check and proc.returncode != 0:
        return proc
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        fail(f"{' '.join(map(str, argv))} printed no single JSON value:\n{proc.stdout[-2000:]}")


def json_lines(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                fail(f"not a JSON line on stdout: {line[:200]!r}")
    return out


# ── Scenima homes ───────────────────────────────────────────────────────────────────────────────────────────
def shared_home():
    """The home shared by the checks: its runtime is installed once and its render cache stays warm. The cache is
    content-addressed, so a stale entry is never used. Checks that look at home-local state use private_home()."""
    if os.environ.get("SH_WORK"):                               # the negative controls keep fakes out of the cache
        home = pathlib.Path(os.environ["SH_WORK"]) / "home"
    else:
        home = CHECKS / "home"
    home.mkdir(parents=True, exist_ok=True)
    return home


def private_home(name, cache=True):
    """A fresh home whose runtime (and, with cache, render cache) are the shared home's, through symbolic links:
    its known.json and other files are its own."""
    shared = shared_home()
    home = tempdir(name) / "home"
    home.mkdir()
    (shared / "runtime").mkdir(exist_ok=True)
    (home / "runtime").symlink_to(shared / "runtime", target_is_directory=True)
    if cache:
        (shared / "cache").mkdir(exist_ok=True)
        (home / "cache").symlink_to(shared / "cache", target_is_directory=True)
    return home


def deck_source():
    """The ported defense deck's source folder (override with SH_DECK_SOURCE)."""
    return pathlib.Path(os.environ.get("SH_DECK_SOURCE", ROOT / "examples" / "defense"))


def build_deck(out, source=None, title="Defense (port)"):
    """Build a .scn from a source folder with scn_tool; returns its info."""
    tool(SCN_TOOL, "build", source or deck_source(), out, "--title", title)
    return tool(SCN_TOOL, "info", out)


def nonce_slide(folder, name="hello"):
    """hello.py with a unique comment: its renders are never cached, so rendering it needs a worker."""
    path = pathlib.Path(folder) / f"{name}.py"
    path.write_text((WS_FIXTURES / "hello.py").read_text() + f"\n# {os.urandom(8).hex()}\n")
    return path


def displays(home):
    listed = json.loads(run(command(*APP) + ["--list-displays"], timeout=600,
                            env={"SCENIMA_HOME": str(home)}).stdout)
    if not isinstance(listed, list) or not listed or not {"id", "width", "height"} <= set(listed[0]):
        fail(f"--list-displays printed {listed}, expected a non-empty array of {{id, width, height, primary}}")
    return listed


@contextlib.contextmanager
def screen():
    """Full-screen presenting is one at a time across checks (README "How the checks run"). A fake app (the
    negative controls) presents nothing, so it takes no lock."""
    if os.environ.get("SH_APP"):
        yield
        return
    with locked("screen"):
        yield


# ── images ────────────────────────────────────────────────────────────────────
def image(path):
    import numpy as np
    from PIL import Image
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB")).astype(np.float32)


def crop(img, box):
    x, y, w, h = box
    return img[y:y + h, x:x + w]


def difference(a, b, tile=80):
    """Mean absolute difference per channel (0-255) and the worst tile's mean."""
    import numpy as np
    if a.shape != b.shape:
        fail(f"image sizes differ: {a.shape} and {b.shape}")
    d = np.abs(a - b).mean(axis=2)
    h, w = d.shape
    worst = max(float(d[i:i + tile, j:j + tile].mean()) for i in range(0, h, tile) for j in range(0, w, tile))
    return float(d.mean()), worst


def same_picture(a, b, what, mean_max, tile_max, tile=80):
    mean, worst = difference(a, b, tile)
    if mean > mean_max or worst > tile_max:
        fail(f"{what}: mean difference {mean:.2f} (max {mean_max}), worst {tile}px tile {worst:.2f} (max {tile_max})")
    return mean, worst


# ── video ─────────────────────────────────────────────────────────────────────
def probe(path):
    """ffprobe facts about the first video stream: codec, pix_fmt, width, height, fps, frames, seconds."""
    proc = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                "stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_read_frames:format=duration",
                "-of", "json", str(path)], timeout=300)
    data = json.loads(proc.stdout)
    s = data["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return {"codec": s["codec_name"], "pix_fmt": s["pix_fmt"], "width": int(s["width"]), "height": int(s["height"]),
            "fps": float(num) / float(den), "frames": int(s["nb_read_frames"]),
            "seconds": float(data["format"]["duration"])}


def faststart(path):
    """True when the moov box comes before the mdat box (top level)."""
    data = pathlib.Path(path).read_bytes()
    pos, order = 0, []
    while pos + 8 <= len(data):
        size = int.from_bytes(data[pos:pos + 4], "big")
        kind = data[pos + 4:pos + 8].decode("latin-1")
        if size == 1:
            size = int.from_bytes(data[pos + 8:pos + 16], "big")
        elif size == 0:
            size = len(data) - pos
        order.append(kind)
        if size < 8:
            break
        pos += size
    return "moov" in order and "mdat" in order and order.index("moov") < order.index("mdat")


def clip_frame(path, which, out_png):
    """Extract the first or last frame of a clip as PNG with the ffmpeg CLI."""
    if which == "first":
        argv = ["ffmpeg", "-v", "error", "-y", "-i", str(path), "-frames:v", "1", str(out_png)]
    else:
        argv = ["ffmpeg", "-v", "error", "-y", "-sseof", "-0.5", "-i", str(path), "-update", "1", "-q:v", "1",
                str(out_png)]
    run(argv, timeout=300)
    return out_png


def check_clip(path, width, height, what):
    facts = probe(path)
    if facts["codec"] != "h264" or facts["pix_fmt"] != "yuv420p":
        fail(f"{what}: {facts['codec']} {facts['pix_fmt']}, expected h264 yuv420p")
    if (facts["width"], facts["height"]) != (width, height):
        fail(f"{what}: {facts['width']}x{facts['height']}, expected {width}x{height}")
    if abs(facts["fps"] - 30) > 0.01:
        fail(f"{what}: {facts['fps']} fps, expected 30")
    if not faststart(path):
        fail(f"{what}: not +faststart (moov after mdat)")
    return facts


# ── the app ───────────────────────────────────────────────────────────────────
def automate(name, actions, home, env=None, folder=None, timed=False):
    """Run the app with an automation script; fails on an error event or a non-zero exit. Returns the events, or with
    timed [(seconds since start, event)...], timed as each line arrives."""
    import time
    folder = pathlib.Path(folder or tempdir("automation"))
    script = folder / f"{name}.json"
    script.write_text(json.dumps(actions, indent=2))
    start = time.monotonic()
    proc = subprocess.Popen([*command(*APP), "--automation", str(script)], cwd=ROOT, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True,
                            env=dict(os.environ, SCENIMA_HOME=str(home), **(env or {})))
    events = []
    for line in proc.stdout:
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            fail(f"{name}: not a JSON line on stdout: {line[:200]!r}")
        if not isinstance(event, dict) or "event" not in event:
            fail(f"{name}: not an event: {event}")
        events.append((time.monotonic() - start, event))
    try:
        stderr = proc.communicate(timeout=1800)[1]
    except subprocess.TimeoutExpired:
        proc.kill()
        fail(f"{name}: the app did not exit")
    for _, e in events:
        if e["event"] == "error":
            fail(f"{name}: the app reported an error: {e.get('message')}\n{stderr[-2000:]}")
    if proc.returncode != 0:
        fail(f"{name}: the app exited {proc.returncode}\n{stderr[-3000:]}")
    return events if timed else [e for _, e in events]


def only(events, kind, what):
    found = [e for e in events if e["event"] == kind]
    if not found:
        fail(f"{what}: no {kind} event (events: {[e['event'] for e in events]})")
    return found


def none(events, kind, what):
    found = [e for e in events if e["event"] == kind]
    if found:
        fail(f"{what}: unexpected {kind} event {found[0]}")
