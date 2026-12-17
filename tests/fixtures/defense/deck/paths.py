"""Where everything lives. Every other module takes its paths from here (nothing is hardcoded)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"                  # generated, git-ignored: clips, rings, deltas
SHARED = ROOT / "shared" / "assets"     # footers, accent bars, logo, the title movie
GUIDE = ROOT / "guide"                  # static texts of the presenter guide


@dataclass(frozen=True)
class Section:
    id: str         # name on the command line
    folder: str     # folder (and package) under sections/
    topic: str      # key of the section in theme.SEC / theme.TAG and in the bar_/footer_ file names

    @property
    def dir(self) -> Path:
        return ROOT / "sections" / self.folder

    @property
    def package(self) -> str:
        return f"sections.{self.folder}"

    @property
    def clips(self) -> Path:
        return self.dir / "assets" / "clips"

    @property
    def figs(self) -> Path:
        return self.dir / "assets" / "figs"

    @property
    def eq(self) -> Path:
        return self.dir / "assets" / "eq"

    @property
    def data(self) -> Path:
        return self.dir / "data"


SECTIONS = [                            # deck order
    Section("motivation", "motivation", "intro"),
    Section("part1", "part1_transients", "transient"),
    Section("part2", "part2_sagitta", "sagitta"),
    Section("part3", "part3_efh", "efh"),
    Section("part4", "part4_hpo", "hpo"),
    Section("conclusions", "conclusions", "outro"),
]


def section(id: str) -> Section:
    return next(s for s in SECTIONS if s.id == id)
