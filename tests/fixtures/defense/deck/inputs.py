"""What the videos of a slide depend on: the code of its slide (not its notes) and the project files and data it uses.
If none of it changed, the frames need not even be computed (see deck/clips.py)."""
from __future__ import annotations

import ast
import hashlib
import inspect
import textwrap
from functools import lru_cache
from pathlib import Path

from deck.paths import ROOT, section


def _project_imports(path: Path, seen: set[Path]) -> None:
    if path in seen or path.name in ("keynote.py", "layout.py", "say.py"):      # placing things in Keynote does not change a video
        return
    seen.add(path)
    for node in ast.walk(ast.parse(path.read_text())):
        names = []
        if isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
        elif isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        for n in names:
            p = ROOT / (n.replace(".", "/") + ".py")
            if p.exists():
                _project_imports(p, seen)


class _NoNotes(ast.NodeTransformer):
    def visit_Expr(self, node):
        c = node.value
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr in (
                "notes", "bridge", "not_spoken"):
            return ast.copy_location(ast.Pass(), node)
        return node


def _around(path: Path) -> str:
    """What the blocks of a slides file share: everything in it that is not a block."""
    tree = ast.parse(path.read_text())
    return "".join(ast.dump(n) for n in tree.body if not isinstance(n, ast.ClassDef))


@lru_cache(None)
def _files(path: Path) -> str:
    """The project files that a slides file imports, directly or not, and the data of the sections they belong to."""
    closure: set[Path] = set()
    _project_imports(path, closure)
    closure.discard(path)
    closure |= {ROOT / "deck" / "stage.py", ROOT / "deck" / "clips.py"}
    h, folders = hashlib.sha1(), set()
    for p in sorted(closure):
        h.update(p.read_bytes())
        folders |= {q / "data" for q in p.parents if q.parent == ROOT / "sections"}
    for folder in sorted(folders):
        for d in sorted(folder.rglob("*")):
            if d.is_file() and not d.name.startswith("."):
                h.update(f"{d}{d.stat().st_size}{d.stat().st_mtime_ns}".encode())
    return h.hexdigest()


@lru_cache(None)
def code_and_data(path: Path) -> str:
    """Fingerprint of a script, the project files it imports and the data of the sections it uses."""
    closure: set[Path] = set()
    _project_imports(path, closure)
    h, folders = hashlib.sha1(), set()
    for p in sorted(closure):
        h.update(p.read_bytes())
        folders |= {q / "data" for q in p.parents if q.parent == ROOT / "sections"}
    for folder in sorted(folders):
        for d in sorted(folder.rglob("*.csv")) + sorted(folder.rglob("*.npz")):
            h.update(f"{d.name}{d.stat().st_size}".encode())
    return h.hexdigest()[:12]


def fingerprint(f) -> str:
    """Same fingerprint: the frames of the block cannot have changed. (A different one only means: compute them again.)"""
    tree = ast.parse(textwrap.dedent(inspect.getsource(f)))
    tree.body[0].body = [n for n in tree.body[0].body
                         if isinstance(n, ast.FunctionDef) and n.name != "speaker_notes"]      # (not the title)
    own = Path(inspect.getsourcefile(f)).resolve()
    text = ast.dump(_NoNotes().visit(tree)) + _around(own) + _files(own)
    for n in ast.walk(tree):                # the scripts of its plots and movies
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.endswith(".py"):
            p = ROOT / n.value if n.value.startswith("sections/") else section(f.slide.section).dir / n.value
            if p.exists():
                text += code_and_data(p)
    return hashlib.sha1(text.encode()).hexdigest()[:16]


def everything(f) -> str:
    """Fingerprint of all that a block puts on a slide: its whole code (with the notes), everything its videos depend on,
    and the code that lays out slides."""
    h = hashlib.sha1((fingerprint(f) + inspect.getsource(f) + repr(sorted(vars(f.slide).items()))).encode())
    for p in sorted((ROOT / "deck").glob("*.py")):
        if p.name in ("blocks.py", "autoplay.py", "guide.py", "figures.py", "say.py"):      # what they do is compared elsewhere
            continue
        h.update(p.read_bytes())
    return h.hexdigest()
