"""W2 acceptance: the runtime tool installs the pinned Python and Manim runtime once, and its worker pool answers,
spreads requests, enforces deadlines and replaces crashed workers (README "Runtime and workers").

Installs into fresh temporary homes; uv's own cache is shared, so a warm-cache install is quick."""
import json
import os
import pathlib
import re
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # -I drops the script's folder from sys.path
from common import RUNTIME, cleanup, command, fail, ok, run, tempdir, tool  # noqa: E402


def pid_alive(pid):
    """True while the process exists and is not a zombie."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    state = run(["ps", "-o", "stat=", "-p", str(pid)], check=False).stdout.strip()
    return bool(state) and not state.startswith("Z")

MANIM = "0.22.1"
INSTALL_TIMEOUT = 900


def same(a, b):
    return pathlib.Path(a).resolve() == pathlib.Path(b).resolve()


def check_versions(r, what):
    if not re.fullmatch(r"3\.12\.\d+", str(r.get("python"))):
        fail(f"{what}: python {r.get('python')!r}, expected 3.12.x")
    if r.get("manim") != MANIM:
        fail(f"{what}: manim {r.get('manim')!r}, expected {MANIM!r}")
    if not isinstance(r.get("scenima"), str) or not r["scenima"]:
        fail(f"{what}: scenima version {r.get('scenima')!r}")


def flag(r, key, want, what):
    if r.get(key) is not want:
        fail(f"{what}: {key} is {r.get(key)!r}, expected {want}")


home = tempdir("runtime-home")
nouv = tempdir("runtime-nouv")
try:
    # install ─────────────────────────────────────────────────────────────────────────────────────────────
    first = tool(RUNTIME, "install", "--home", home, timeout=INSTALL_TIMEOUT)
    flag(first, "installed", True, "first install")
    check_versions(first, "first install")
    version = str(first.get("version"))
    if not re.fullmatch(r"[0-9a-f]{16}", version):
        fail(f"first install: version {version!r} is not 16 lowercase hex digits")
    root = home / "runtime" / version
    venv = pathlib.Path(str(first.get("venv")))
    if not same(venv, root / "venv"):
        fail(f"first install: venv {venv} is not HOME/runtime/{version}/venv ({root / 'venv'})")
    if not venv.is_dir() or not any((venv / p).exists() for p in ("bin/python", "Scripts/python.exe")):
        fail(f"first install: no environment with a python at {venv}")
    if not (root / "src" / "scenima" / "__init__.py").is_file():
        fail(f"first install: HOME/runtime/{version}/src/scenima/__init__.py is missing")
    ok(f"first install: python {first['python']}, manim {first['manim']}, scenima {first['scenima']}, "
       f"in HOME/runtime/{version}/venv ({first.get('ms')} ms)")

    started = time.monotonic()
    second = tool(RUNTIME, "install", "--home", home, timeout=INSTALL_TIMEOUT)
    wall = time.monotonic() - started
    flag(second, "installed", False, "second install")
    if second.get("version") != version or not same(str(second.get("venv")), venv):
        fail(f"second install: version/venv {second.get('version')!r} {second.get('venv')!r} changed")
    check_versions(second, "second install")
    ms = second.get("ms")
    if not isinstance(ms, (int, float)) or ms >= 10000:
        fail(f"second install: {ms!r} ms, expected under 10000 (nothing downloaded or rebuilt)")
    ok(f"second install: installed false, same version, {ms} ms ({wall:.1f} s wall)")

    missing = nouv / "no-such-uv"
    proc = run(command(*RUNTIME) + ["install", "--home", str(nouv)], check=False, timeout=INSTALL_TIMEOUT,
               env={"SCENIMA_UV": str(missing)})
    if proc.returncode == 0:
        fail(f"install with SCENIMA_UV={missing} must fail, but exited 0: {proc.stdout[:200]!r}")
    if "uv" not in proc.stderr.lower():
        fail(f"install with a missing uv must say so on stderr, got {proc.stderr.strip()[-300:]!r}")
    ok(f"install with a missing uv fails clearly ({proc.stderr.strip().splitlines()[-1][:80] if proc.stderr.strip() else ''})")

    # workers ─────────────────────────────────────────────────────────────────────────────────────────────
    ping = tool(RUNTIME, "ping", "--home", home, "--workers", 2, "--requests", 8, timeout=600)
    pids = ping.get("pids")
    if ping.get("answers") != 8:
        fail(f"ping: {ping.get('answers')!r} answers, expected 8")
    if not isinstance(pids, list) or not pids or not all(isinstance(p, int) and p > 0 for p in pids):
        fail(f"ping: pids {pids!r}")
    if len(set(pids)) != 2:
        fail(f"ping: answers came from {len(set(pids))} distinct pids {sorted(set(pids))}, expected 2 workers")
    if os.getpid() in pids:
        fail("ping: a pid is the check's own process")
    ok(f"ping: 8 answers from 2 workers {sorted(set(pids))} ({ping.get('ms')} ms)")

    dl = tool(RUNTIME, "deadline", "--home", home, "--seconds", 10, "--deadline", 2, timeout=600)
    flag(dl, "timed_out", True, "deadline")
    flag(dl, "replaced", True, "deadline")
    if not isinstance(dl.get("answers_after"), int) or dl["answers_after"] < 1:
        fail(f"deadline: answers_after {dl.get('answers_after')!r}, expected >= 1")
    ms = dl.get("ms")
    if not isinstance(ms, (int, float)) or not 1900 <= ms < 8000:
        fail(f"deadline: {ms!r} ms, expected at least the 2 s deadline and under 8000")
    ok(f"deadline: a 10 s request times out at 2 s, the worker is replaced and answers again ({ms} ms)")

    crash = tool(RUNTIME, "crash", "--home", home, timeout=600)
    flag(crash, "crashed", True, "crash")
    flag(crash, "replaced", True, "crash")
    if not isinstance(crash.get("answers_after"), int) or crash["answers_after"] < 1:
        fail(f"crash: answers_after {crash.get('answers_after')!r}, expected >= 1")
    ok("crash: a worker that exits is replaced and the pool answers again")

    broken = tool(RUNTIME, "protocol", "--home", home, timeout=600)
    flag(broken, "broken", True, "protocol")
    flag(broken, "replaced", True, "protocol")
    if not isinstance(broken.get("answers_after"), int) or broken["answers_after"] < 1:
        fail(f"protocol: answers_after {broken.get('answers_after')!r}, expected >= 1")
    ok("protocol: a worker that prints a non-protocol line is replaced and the pool answers again")

    dropped = tool(RUNTIME, "drop", "--home", home, "--workers", 2, timeout=600)
    pids = dropped.get("pids")
    if not isinstance(pids, list) or len(set(pids)) != 2 or not all(isinstance(p, int) and p > 1 for p in pids):
        fail(f"drop: pids {pids!r}, expected the 2 workers that were running")
    deadline = time.time() + 7
    alive = list(pids)
    while alive and time.time() < deadline:
        alive = [p for p in alive if pid_alive(p)]
        time.sleep(0.2)
    if alive:
        fail(f"drop: workers {alive} still run 7 s after the pool was dropped")
    ok("drop: dropping the pool ends its workers")

    called = tool(RUNTIME, "call", "--home", home, "ping", "{}", timeout=600)
    check_versions(called, "call ping")
    if not isinstance(called.get("pid"), int) or called["pid"] <= 0:
        fail(f"call ping: pid {called.get('pid')!r}")
    ok(f"call ping: python {called['python']}, manim {called['manim']}, scenima {called['scenima']}")
finally:
    cleanup(home, nouv)
