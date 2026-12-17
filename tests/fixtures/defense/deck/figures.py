"""Figure targets: the pictures and movies that are not drawn by the slides themselves, and the computed data.

Each sections/<s>/figures/__init__.py defines FIGURES, a dict target name -> one of

    ScriptTarget("gaps", ["figs/F_gap_sync.png", "figs/F_gap_dt.png"])
        figures/gaps.py with main(out): writes exactly these files through `out` (an Out)
    ScriptTarget("q1_pair", ["q1_pair.npz"], data=True)
        figures/q1_pair.py with main(out): writes these files of the section's data/ folder
    StaticTarget(["figs/F_logo.png"], "downloaded from ...")
        files with no script, with where they come from

Output names are relative to the section's assets/ folder; "shared/<name>" means shared/assets/<name>.
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass
from pathlib import Path

from deck.paths import BUILD, SECTIONS, SHARED, Section


class Out:
    """Where a figure script writes: the section's assets, or build/preview/<section>/ for a preview (low
    resolution) run. `root` redirects everything (used to verify a script without touching the assets)."""

    def __init__(self, section: Section | None, preview: bool = False, root: Path | None = None):
        name = section.folder if section else "shared"
        self.preview = preview
        self.root = Path(root) if root else BUILD / "preview" / name if preview else None
        self._assets = section.dir / "assets" if section else SHARED

    def _path(self, kind: str, name: str) -> Path:
        base = self.root if self.root else SHARED if kind == "shared" else self._assets
        p = base / name if kind == "shared" else base / kind / name
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def clip(self, name: str) -> Path:
        return self._path("clips", name)

    def fig(self, name: str) -> Path:
        return self._path("figs", name)

    def shared(self, name: str) -> Path:
        return self._path("shared", name)


@dataclass(frozen=True)
class ScriptTarget:
    module: str
    outputs: list[str]
    data: bool = False              # writes files of the section's data/ (slow); only made when named


@dataclass(frozen=True)
class StaticTarget:
    outputs: list[str]
    source: str


def registry(section: Section | None) -> dict:
    """The FIGURES of a section (None = shared assets); {} if it has none."""
    if section is None:
        return {"decorations": ScriptTarget("deck.decorations", [f"shared/{p}" for p in _decorations()]),
                "logo": StaticTarget(["shared/logo_mpipks_crop.png"], "MPI-PKS logo, cropped")}
    if not (section.dir / "figures" / "__init__.py").exists():
        return {}
    return importlib.import_module(f"{section.package}.figures").FIGURES


def _decorations() -> list[str]:
    return [f"{kind}_{s.topic}.png" for s in SECTIONS for kind in ("footer", "bar")]


def run(section: Section | None, names: list[str], preview: bool = False, root: Path | None = None) -> None:
    """Make targets again (all pictures and movies if `names` is empty; data only if named)."""
    figures = registry(section)
    if bad := [n for n in names if n not in figures]:
        raise SystemExit(f"no figure target {', '.join(bad)}; targets: {', '.join(figures)}")
    out = Out(section, preview, root)
    for name in names or [k for k, t in figures.items() if isinstance(t, ScriptTarget) and not t.data]:
        t = figures[name]
        print(f"── {name}")
        if isinstance(t, StaticTarget):
            print(f"no script: {t.source}")
        else:
            module = t.module if section is None else f"{section.package}.figures.{t.module}"
            importlib.import_module(module).main(out)
