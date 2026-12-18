"""Current worker theme. A worker handles one request at a time."""
import tomllib

_DEFAULTS = dict(BG="#FFFFFF", INK="#14213D", TEXT="#2B2D42", MUTED="#8D99AE",
                 CAPTION="#5C677D", BODY="Avenir Next")
__all__ = []


def configure(path=None):
    raw = tomllib.loads(path.read_text(encoding="utf-8")) if path else {}
    tokens = _DEFAULTS | raw.get("colors", {}) | raw.get("fonts", {})
    for name in __all__:
        globals().pop(name)
    __all__[:] = tokens
    globals().update(tokens)


configure()
