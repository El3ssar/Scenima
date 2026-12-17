"""Moves of the recurrent network slide: copies of a part spread out or come together, the error travels back."""

from deck.stage import draw, reshape, show
from slides.drawings.verbs import grow_from_bottom


def _ghost(m):
    return m.copy().set_opacity(0)


def _order(n, first):
    return sorted(range(n), key=lambda k: k != first)


def spread(part, copies, keep, keep_at_back=True, **times):
    """part becomes copies[keep]; the other copies come out of it, at first transparent. keep_at_back: they are drawn
    over it while they overlap (otherwise each copy over the one before)."""
    order = _order(len(copies), first=keep if keep_at_back else 0)
    return [reshape(part if k == keep else _ghost(part), copies[k], **times) for k in order]


def gather(copies, part, keep, **times):
    """copies[keep] becomes part; the other copies vanish into it, drawn over it."""
    order = _order(len(copies), first=keep)
    return [reshape(copies[k], part if k == keep else _ghost(part), **times) for k in order]


ARROW_TIMES = (0.144, 0.144, 0.189, 0.144, 0.144)  # the arrow over the dots takes longer
BAR_TIME = 0.2475


def travel_back(signal, speed=1):
    """Arrow after arrow, each with the bar it arrives at (seconds); speed=2 is twice as fast."""
    moves, start = [], 0
    for (line, tip), bar, t in zip(signal.arcs, signal.bars, ARROW_TIMES):
        t /= speed
        moves += [
            draw(line, after=start, time=t, steady=True),
            show(tip, after=start + 0.75 * t, time=0.25 * t),
            grow_from_bottom(bar, after=start + 0.6 * t, time=BAR_TIME / speed),
        ]
        start += t
    return moves
