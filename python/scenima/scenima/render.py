"""Replay a slide on one Cairo scene. Stills skip all intermediate samples."""
from contextlib import contextmanager
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from manim import Mobject, Scene, tempconfig

from . import assets, theme
from .manim_base import place, txt
from .objects import FORMULAS


@contextmanager
def deck(directory, quality="final"):
    root = Path(directory).resolve()
    entries = json.loads((root / "manifest.json").read_text())["slides"]
    if quality not in ("draft", "final"):
        raise ValueError(f"Unknown quality {quality!r}")
    scale = 2 if quality == "draft" else 1
    theme.configure(root / "theme.toml")
    assets.root = root
    # Only the deck's `lib` package is importable. Putting the deck root itself on
    # sys.path would also make `assets/` importable, and assets are outside the
    # executable hash that trust is granted on.
    imports = TemporaryDirectory()
    if (root / "lib").is_dir():
        (Path(imports.name) / "lib").symlink_to(root / "lib", target_is_directory=True)
    sys.path.insert(0, imports.name)
    old_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        with TemporaryDirectory() as media, tempconfig(dict(
            media_dir=media, write_to_movie=False, save_last_frame=False,
            pixel_width=1920 // scale, pixel_height=1080 // scale,
            frame_width=19.2, frame_height=10.8, frame_rate=30,
            background_color=theme.BG, verbosity="ERROR",
        )):
            yield entries
    finally:
        sys.dont_write_bytecode = old_bytecode
        sys.path.remove(imports.name)
        imports.cleanup()
        for name in list(sys.modules):
            if name == "lib" or name.startswith("lib."):
                del sys.modules[name]
        theme.configure()
        assets.root = Path.cwd()
        FORMULAS.clear()


def read_slide(entry):
    path = assets.root / entry["file"]
    spec = importlib.util.spec_from_file_location("_scenima_slide", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
        return getattr(module, entry["class"])()
    finally:
        del sys.modules[spec.name]


def load(dir):
    with deck(dir) as entries:
        return {"slides": [{"id": e["id"], "class": e["class"], **read_slide(e).describe()}
                           for e in entries]}


class Stage(Scene):
    def __init__(self, entries, slide):
        super().__init__()
        entry = next((e for e in entries if e["id"] == slide), None)
        if entry is None:
            raise ValueError(f"Unknown slide {slide!r}")
        self.script = read_slide(entry)
        self.clicks = self.script._clicks
        self.formulas = list(FORMULAS)
        if self.script.title:
            self.add(place(txt(self.script.title, 44, theme.INK, "SEMIBOLD"), 94, 62, "tl"))
        if self.script.settings:
            self.add(place(txt(self.script.settings, 22, theme.CAPTION), 96, 128, "tl"))
        # Preserve the deck's point correspondence through chained replacements.
        for click in self.clicks:
            for moves in click.moments:
                if isinstance(moves, list):
                    for move, *_ in moves:
                        for a, b in move.pairs:
                            a.align_data(b.copy())

    def picture(self):
        self.camera.reset()
        self.camera.capture_mobjects(self.mobjects)
        return self.camera.get_image().convert("RGB")

    def bounds(self):
        visible = {x for m in self.mobjects for x in m.get_family()}
        for name, obj in vars(self.script).items():
            if isinstance(obj, SimpleNamespace):
                obj = getattr(obj, "all", None)
            if isinstance(obj, Mobject):
                yield dict(name=name, visible=any(x in visible for x in obj.get_family()),
                           x=960 + 100 * obj.get_left()[0], y=540 - 100 * obj.get_top()[1],
                           w=100 * obj.width, h=100 * obj.height)

    def regroup(self):
        """A formula whose pieces are all on stage becomes one item again."""
        there = {id(x) for m in self.mobjects for x in m.get_family()}
        for f in self.formulas:
            glyphs = f.family_members_with_points()
            if all(id(x) in there for x in glyphs) and id(f) not in there:
                self.remove(*glyphs)
                self.add(f)

    def advance(self, moment, samples=()):
        """Yield requested times within a play, then commit its exact final state."""
        if callable(moment):
            moment(self)
            return
        if not isinstance(moment, list):
            still = self.picture() if samples else None
            for _ in samples:
                yield still
            return
        for move, *_ in moment:
            if move.before:
                move.before(self)
        self.compile_animation_data(*(anim for move, t, a, w in moment for anim in move.anims(t, a, w)))
        self.begin_animations()
        for t in samples:
            self.update_to_time(t)
            yield self.picture()
        for animation in self.animations:
            animation.finish()
            animation.clean_up_from_scene(self)
        self.update_mobjects(0)
        for move, *_ in moment:
            if move.after:
                move.after(self)
        self.regroup()


def render_frame(dir, slide, step, out):
    with deck(dir) as entries:
        scene = Stage(entries, slide)
        if not 0 <= step < len(scene.clicks):
            raise ValueError(f"Unknown step {step}")
        for click in scene.clicks[:step + 1]:
            for moment in click.moments:
                list(scene.advance(moment))
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        scene.picture().save(out, format="PNG")
        return dict(png=str(out), width=1920, height=1080, objects=list(scene.bounds()))
