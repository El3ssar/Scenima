"""Scenima's Python runtime."""

__version__ = "0.1.0"

# Keep ping and worker startup independent of the cost of importing Manim.
from importlib import import_module as _module
from . import theme

_exports = {
    name: module
    for module, names in {
        "stage": "Slide",
        "objects": "text formula parts",
        "layout": "look right_of",
        "verbs": "show hide restyle reshape shrink_away show_one_by_one custom",
        "assets": "asset",
        "plots": "plot",
    }.items()
    for name in names.split()
}


def __getattr__(name):
    if name == "__all__":
        return [*_exports, *theme.__all__]
    if name in _exports:
        return getattr(_module(f".{_exports[name]}", __name__), name)
    if name in theme.__all__:
        return getattr(theme, name)
    raise AttributeError(name)
