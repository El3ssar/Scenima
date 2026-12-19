"""A stand-in for the player dev tool (README "Presenting"), for the negative controls. It takes the steps from the
runtime tool's deck.load and the final clips from the render tool (SH_RUNTIME, SH_RENDER: the fakes in the controls)
and dumps the frame on screen with the ffmpeg CLI. FAKE_MODE picks a flaw: good, backplays (back enters the
previous step playing), noautoplay (autoplay steps enter as first), pressplaying (next while playing enters the next
step), wrongframe (held dumps the clip's first frame), playeroldback (Back ignores back_to_opening)."""
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile

MODE = os.environ.get("FAKE_MODE", "good")
HERE = pathlib.Path(__file__).resolve().parent


def die(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(1)


def tool(env_name, *args):
    argv = shlex.split(os.environ[env_name]) + [str(a) for a in args]
    proc = subprocess.run(argv, capture_output=True, text=True, env=dict(os.environ, FAKE_MODE="good"))
    if proc.returncode != 0:
        die(f"{argv} failed: {proc.stderr[-2000:]}")
    return json.loads(proc.stdout)


def entry(step):
    if MODE == "noautoplay":
        return "first" if step.get("animated", True) else "playing"
    return "playing" if step.get("autoplay") or not step.get("animated", True) else "first"


def present(slides, keys):
    s, k = 0, 0
    phase = entry(slides[0]["steps"][0])
    states = [("open", s, k, phase)]
    for key in keys:
        steps = slides[s]["steps"]
        if key == "wait":
            if phase == "playing":
                phase = "held"
        elif key == "next":
            if phase == "first":
                phase = "playing"
            elif phase == "playing" and MODE != "pressplaying":
                phase = "held"
            elif k + 1 < len(steps):
                k += 1
                phase = entry(steps[k])
            elif s + 1 < len(slides):
                s, k = s + 1, 0
                phase = entry(slides[s]["steps"][0])
        elif key == "back":
            back = "playing" if MODE == "backplays" else "held"
            if k > 0:
                k, phase = k - 1, back
            elif phase != "first" and slides[s].get("back_to_opening") and MODE != "playeroldback":
                phase = "first"
            elif s > 0:
                s = s - 1
                k, phase = len(slides[s]["steps"]) - 1, back
        else:
            die(f"unknown key {key!r}")
        states.append((key, s, k, phase))
    return states


def frame(clip, which, out):
    if which == "first":
        argv = ["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-frames:v", "1", str(out)]
    else:
        argv = ["ffmpeg", "-v", "error", "-y", "-sseof", "-0.5", "-i", str(clip), "-update", "1", "-q:v", "1", str(out)]
    proc = subprocess.run(argv, capture_output=True, text=True)
    if proc.returncode != 0:
        die(f"ffmpeg failed: {proc.stderr[-2000:]}")


def main(argv):
    opt, pos, i = {}, [], 0
    while i < len(argv):
        if argv[i].startswith("--"):
            opt[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    deck, dump = pos[0], pathlib.Path(opt["dump"])
    if opt.get("backend", "avf") not in ("avf", "ffmpeg"):
        die(f"unknown backend {opt['backend']}")
    folder = pathlib.Path(tempfile.mkdtemp(prefix="fake-player-"))
    try:
        tool("SH_SCN_TOOL", "extract", deck, folder)
        slides = tool("SH_RUNTIME", "call", "--home", opt["home"], "deck.load",
                      json.dumps({"dir": str(folder)}))["slides"]
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    rendered = tool("SH_RENDER", "--home", opt["home"], "--cache", opt["cache"], deck, "--quality", "final")
    clips = {(s["id"], st["name"]): st["clip"] for s in rendered["slides"] for st in s["steps"]}
    facts = {s["id"]: s.get("back_to_opening", False) for s in rendered["slides"]}
    slides = [dict(s, back_to_opening=facts.get(s["id"], False)) for s in slides]
    keys = [k for k in opt["keys"].split(",") if k]
    dump.mkdir(parents=True, exist_ok=True)
    events, made = [], {}
    for n, (key, s, k, phase) in enumerate(present(slides, keys)):
        slide, step = slides[s]["id"], slides[s]["steps"][k]["name"]
        which = "last" if phase == "held" and MODE != "wrongframe" else "first"
        if (slide, step, which) not in made:
            png = dump / f"{len(made):03d}-{slide}.{step}.{which}.png"
            frame(clips[(slide, step)], which, png)
            made[(slide, step, which)] = png
        events.append({"key": key, "slide": slide, "step": step, "state": phase,
                       "frame": str(made[(slide, step, which)])})
    print(json.dumps({"events": events}))


if __name__ == "__main__":
    main(sys.argv[1:])
