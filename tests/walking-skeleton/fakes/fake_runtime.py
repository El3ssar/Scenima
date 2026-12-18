"""A stand-in for the runtime dev tool (README "Runtime and workers"), for the negative controls. Fast and offline:
install writes a fake venv tree under HOME/runtime/VERSION and keeps its state there. FAKE_MODE picks a flaw:
good, reinstall (a second install still says installed true), onepid (every answer from one pid),
nodeadline (timed_out false), nocrash (replaced false), wrongmanim (manim "0.19.0"),
layout (the venv outside HOME/runtime/VERSION/).

`call` answers ping itself. Any other method is handed to fakes/fake_worker_methods.py when that file exists:
it is exec'd as `python -I fake_worker_methods.py --home HOME METHOD PARAMS_JSON` and its stdout and exit code
become this tool's. Without it, other methods fail."""
import hashlib
import json
import os
import pathlib
import sys

MODE = os.environ.get("FAKE_MODE", "good")
HERE = pathlib.Path(__file__).resolve().parent
VERSION = hashlib.sha256(b"fake runtime: pyproject, uv.lock, .python-version, scenima sources").hexdigest()[:16]
PYTHON = "3.12.7"
MANIM = "0.19.0" if MODE == "wrongmanim" else "0.22.1"
SCENIMA = "0.1.0"


def die(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(1)


def out(obj):
    print(json.dumps(obj))


def paths(home):
    root = home / "runtime" / VERSION
    venv = (home / "venv") if MODE == "layout" else (root / "venv")
    return root, venv


def install(home):
    uv = os.environ.get("SCENIMA_UV")
    if uv is not None and not os.access(uv, os.X_OK):
        die(f"uv not found at SCENIMA_UV={uv}; install uv or point SCENIMA_UV at it")
    root, venv = paths(home)
    marker = root / ".installed"
    fresh = not marker.exists() or MODE == "reinstall"
    if fresh:
        (venv / "bin").mkdir(parents=True, exist_ok=True)
        (venv / "bin" / "python").write_text("#!/bin/sh\n")
        (venv / "pyvenv.cfg").write_text(f"version = {PYTHON}\n")
        (root / "src" / "scenima").mkdir(parents=True, exist_ok=True)
        (root / "src" / "scenima" / "__init__.py").write_text(f'__version__ = "{SCENIMA}"\n')
        for name in ("pyproject.toml", "uv.lock", ".python-version"):
            (root / name).write_text("# fake\n")
        marker.write_text("ok\n")
    out({"installed": fresh, "version": VERSION, "venv": str(venv), "python": PYTHON, "manim": MANIM,
         "scenima": SCENIMA, "ms": 41000 if fresh else 12})


def ping_result(pid):
    return {"python": PYTHON, "manim": MANIM, "scenima": SCENIMA, "pid": pid}


def main(argv):
    cmd, args = argv[0], argv[1:]
    opt, pos, i = {}, [], 0
    while i < len(args):
        if args[i].startswith("--"):
            opt[args[i][2:]] = args[i + 1]
            i += 2
        else:
            pos.append(args[i])
            i += 1
    home = pathlib.Path(opt["home"])
    base = 40000 + os.getpid() % 10000
    if cmd == "install":
        install(home)
    elif cmd == "ping":
        workers, requests = int(opt["workers"]), int(opt["requests"])
        pids = [base if MODE == "onepid" else base + (r % workers) for r in range(requests)]
        out({"answers": requests, "pids": pids, "ms": 30})
    elif cmd == "deadline":
        deadline = float(opt["deadline"])
        timed_out = MODE != "nodeadline"
        out({"timed_out": timed_out, "replaced": timed_out, "answers_after": 1,
             "ms": int(deadline * 1000) + 180 if timed_out else int(float(opt["seconds"]) * 1000) + 20})
    elif cmd == "crash":
        out({"crashed": True, "replaced": MODE != "nocrash", "answers_after": 1 if MODE != "nocrash" else 0})
    elif cmd == "protocol":
        out({"broken": True, "replaced": MODE != "noprotocol", "answers_after": 0 if MODE == "noprotocol" else 1})
    elif cmd == "drop":
        import subprocess
        n = int(opt.get("workers", 2))
        if MODE == "nodrop":     # workers outlive the pool: leave real processes running
            procs = [subprocess.Popen(["sleep", "30"], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in range(n)]
            out({"pids": [p.pid for p in procs]})
        else:
            procs = [subprocess.Popen(["sleep", "30"]) for _ in range(n)]
            for p in procs:
                p.kill()
                p.wait()
            out({"pids": [p.pid for p in procs]})
    elif cmd == "call":
        method, params = pos[0], pos[1] if len(pos) > 1 else "{}"
        json.loads(params)
        if method == "ping":
            out(ping_result(base))
            return
        delegate = HERE / "fake_worker_methods.py"
        if not delegate.exists():
            die(f"fake runtime: no method {method}")
        sys.stdout.flush()
        os.execv(sys.executable, [sys.executable, "-I", str(delegate), "--home", str(home), method, params])
    else:
        die(f"unknown command {cmd}")


if __name__ == "__main__":
    main(sys.argv[1:])
