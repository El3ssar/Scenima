"""Paths relative to the extracted deck."""
from pathlib import Path

root = Path.cwd()


def asset(path):
    return root / "assets" / path
