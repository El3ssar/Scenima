"""Not a check: `sh tests/sharing/run.sh warm` fills the checks cache before the first run on a machine, or after the
runtime VERSION or Cargo.lock changed (README "How the checks run"): the three Rust build folders, the runtime in the
shared home, the ported deck's renders there, and the negative controls' fake media."""
import pathlib
import sys
import threading

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common  # noqa: E402


def clippy():
    with common.locked("clippy"):
        common.cargo("clippy", ["clippy", "--locked", "--workspace", "--all-targets", "--", "-D", "warnings"])


def test():
    with common.locked("test"):
        common.cargo("test", ["test", "--locked", "--workspace", "--no-run"], prefixes=common.TEST_INPUTS)


threads = [threading.Thread(target=f) for f in (clippy, test)]
for t in threads:
    t.start()
home = common.shared_home()
common.tool(common.RUNTIME, "install", "--home", home)
common.built("player-ffmpeg")
deck = common.tempdir("warm") / "defense.scn"
common.build_deck(deck)
common.tool(common.RENDER, "--home", home, "--cache", home / "cache", deck, "--quality", "final")
common.tool(common.RENDER, "--home", home, "--cache", home / "cache", deck, "--quality", "draft", "--slide", "zero_input")
for t in threads:
    t.join()
common.run(["sh", str(common.HERE / "negative_controls.sh")], timeout=1800)   # fills the fake media too
print("warm ok")
