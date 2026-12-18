"""A stand-in for `scenima export DECK.scn --html OUT.html [--home H]` (README "HTML export"), for the negative
controls. The step table comes from the runtime tool's deck.load (SH_RUNTIME), the videos from the render tool's
final clips (SH_RENDER) after restoring the deck's stored renders into HOME/cache. FAKE_MODE picks a flaw: good,
external (a script loaded from https://), missingvideo (one step has no video), table (the step table lacks
autoplay), trustgate (refuses a deck this home never saw), preloadnone (videos load only when shown),
tablenoopening (the step table lacks back_to_opening), noshell (never asks the login shell for PATH: README "Runtime
and workers"), exportcold (ignores the stored renders and renders everything).
Like the real export it gives its tools the login PATH: `"$SHELL" -l -c 'printf %s "$PATH"'` first, then the
inherited entries."""
import base64
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile

MODE = os.environ.get("FAKE_MODE", "good")

PLAYER = """
const deck = JSON.parse(document.getElementById("scenima-deck").textContent);
const steps = [];
deck.slides.forEach((s, si) => s.steps.forEach((st, k) => steps.push({si, k, st})));
const videos = Array.from(document.querySelectorAll("video"));
let at = 0, phase = "first";
function enter(i, held) {
  videos.forEach((v, j) => { v.hidden = j !== i; if (j !== i) v.pause(); });
  at = i;
  const v = videos[i], st = steps[i].st;
  if (held) { phase = "held"; v.currentTime = v.duration || 0; return; }
  v.currentTime = 0;
  if (st.autoplay || !st.animated) { phase = "playing"; v.play(); } else { phase = "first"; }
}
videos.forEach(v => v.addEventListener("ended", () => { phase = "held"; }));
function next() {
  const v = videos[at];
  if (phase === "first") { phase = "playing"; v.play(); }
  else if (phase === "playing") { v.pause(); v.currentTime = v.duration; phase = "held"; }
  else if (at + 1 < steps.length) enter(at + 1, false);
}
function back() { if (at > 0) enter(at - 1, true); }
document.addEventListener("keydown", e => {
  if (e.key === " " || e.key === "ArrowRight") next();
  else if (e.key === "ArrowLeft") back();
  else if (e.key === "f" || e.key === "F") document.documentElement.requestFullscreen();
});
enter(0, false);
"""


def die(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(1)


def tool(env_name, *args):
    argv = shlex.split(os.environ[env_name]) + [str(a) for a in args]
    proc = subprocess.run(argv, capture_output=True, text=True, env=dict(os.environ, FAKE_MODE="good"))
    if proc.returncode != 0:
        die(f"{argv} failed: {proc.stderr[-2000:]}")
    return json.loads(proc.stdout)


def login_path():
    """README "Runtime and workers": the login shell's PATH, then the inherited entries not already in it."""
    inherited = os.environ.get("PATH", "")
    shell = os.environ.get("SHELL")
    if not shell or MODE == "noshell":
        return inherited
    try:
        proc = subprocess.run([shell, "-l", "-c", 'printf %s "$PATH"'], capture_output=True, text=True, timeout=5,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return inherited
    login = proc.stdout.strip() if proc.returncode == 0 else ""
    if not login:
        return inherited
    parts = login.split(":")
    return ":".join(parts + [p for p in inherited.split(":") if p and p not in parts])


def main(argv):
    opt, pos, i = {}, [], 0
    while i < len(argv):
        if argv[i].startswith("--"):
            opt[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    os.environ["PATH"] = login_path()
    deck, out = pos[0], pathlib.Path(opt["html"])
    home = pathlib.Path(opt.get("home") or os.environ["SCENIMA_HOME"])
    info = tool("SH_SCN_TOOL", "info", deck)
    known = home / "known.json"
    if MODE == "trustgate" and (not known.exists() or info["deck_id"] not in json.loads(known.read_text())):
        die(f"deck {info['deck_id']} is not trusted here: its code can't run")
    if MODE != "exportcold":
        tool("SH_RENDER", "--cache", home / "cache", "--restore", deck)
    folder = pathlib.Path(tempfile.mkdtemp(prefix="fake-export-"))
    try:
        tool("SH_SCN_TOOL", "extract", deck, folder)
        slides = tool("SH_RUNTIME", "call", "--home", home, "deck.load", json.dumps({"dir": str(folder)}))["slides"]
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    rendered = tool("SH_RENDER", "--home", home, "--cache", home / ("cache-cold" if MODE == "exportcold" else "cache"),
                    deck, "--quality", "final")
    clips = {(s["id"], st["name"]): st["clip"] for s in rendered["slides"] for st in s["steps"]}
    facts = {s["id"]: s.get("back_to_opening", False) for s in rendered["slides"]}
    table = {"title": info["title"], "slides": [
        {"id": s["id"], "title": s.get("title", ""),
         **({} if MODE == "tablenoopening" else {"back_to_opening": facts.get(s["id"], False)}),
         "steps": [{k: v for k, v in st.items() if not (MODE == "table" and k == "autoplay")} for st in s["steps"]]}
        for s in slides]}
    videos = []
    for s in slides:
        for st in s["steps"]:
            if MODE == "missingvideo" and (s["id"], st["name"]) == (slides[-1]["id"], s["steps"][-1]["name"]):
                continue
            data = base64.b64encode(pathlib.Path(clips[(s["id"], st["name"])]).read_bytes()).decode()
            preload = "none" if MODE == "preloadnone" else "auto"
            videos.append(f'<video muted playsinline preload="{preload}" hidden src="data:video/mp4;base64,{data}"></video>')
    extra = '<script src="https://cdn.example.com/player.js"></script>\n' if MODE == "external" else ""
    page = (f'<!DOCTYPE html>\n<html><head><meta charset="utf-8"><title>{info["title"]}</title>\n'
            '<style>body{margin:0;background:#000}video{width:100vw;height:100vh;object-fit:contain}</style>\n'
            f'{extra}</head><body>\n'
            f'<script type="application/json" id="scenima-deck">{json.dumps(table)}</script>\n'
            + "\n".join(videos) + f"\n<script>{PLAYER}</script>\n</body></html>\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(json.dumps({"path": str(out), "bytes": out.stat().st_size, "videos": len(videos) + (MODE == "missingvideo")}))


if __name__ == "__main__":
    main(sys.argv[1:])
