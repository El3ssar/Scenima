"""Record a slide script as ordered, independently timed steps."""
from .objects import FORMULAS
from .verbs import Move, _number, _where
from .layout import tail

SETTLE = 0.225


class Click:
    """What happens between two presses of the space bar."""

    def __init__(self, name, transition=None, duration=0.6):
        self.name, self.transition, self.duration = name, transition, duration
        self.moments = []
        self.text, self.bridge, self.extra = None, None, None
        self.loop, self.settle = False, SETTLE
        self.autoplay, self.lasts, self.natural = False, None, None

    @property
    def animated(self):
        return any(not callable(x) for x in self.moments)

    def length(self):
        """Seconds that the animation lasts, without the still time at its end."""
        return sum(max(t + a + w for _, t, a, w in x) if isinstance(x, list) else 0 if callable(x) else x
                   for x in self.moments)

    def stretch(self):
        """Every time of the animation by the same factor, so that the whole video lasts `lasts` seconds."""
        if not self.lasts or not self.animated:
            return
        free, now = self.lasts - self.settle, self.length()
        self.natural = now + self.settle
        if abs(free - now) < 0.006:                 # (seconds is written with two decimals)
            return
        if free <= 0 or not now:
            raise ValueError(f"click {self.name!r}: seconds={self.lasts} must be longer than its still end "
                             f"({self.settle:.3g} s), and the click must have something to play")
        k = free / now
        self.moments = [[(m, t * k, a * k, w * k) for m, t, a, w in x] if isinstance(x, list) else
                        x if callable(x) else x * k for x in self.moments]


def _prose(s):
    """Notes are written over several lines: these are one paragraph. A blank line starts another, and so does a line
    that starts with "[c1]", or with "- " after the end of a sentence."""
    out = ""
    for x in (x.strip(" \t") for x in s.strip().split("\n")):
        new = (not x or not out or out.endswith("\n") or x.startswith("[c")
               or x.startswith("- ") and out.endswith((".", ":", ";")))
        out += ("\n" if new else " ") * bool(out) + x
    return out



class Slide:
    title, settings = "", None

    def objects(self):
        pass

    def layout(self):
        pass

    def script(self):
        pass

    def speaker_notes(self):
        pass

    def __setattr__(self, name, x):
        if callable(getattr(Slide, name, None)):
            raise ValueError(f"{type(self).__name__}: self.{name} is a command of the slides; give that object another name")
        object.__setattr__(self, name, x)

    def __init__(self):
        f = type(self)
        FORMULAS.clear()
        self._clicks, self._said, self._repeat = [Click("start")], [], False
        self.objects()
        self.layout()
        self.script()
        self.speaker_notes()
        for c in self._clicks:
            c.stretch()
        for on, kind, words in self._said:
            hit = [c for c in self._clicks if c.name == on] or (self._clicks[-1:] if on is None else [])
            if not hit:
                raise ValueError(f"{f.__name__}: no click called {on!r}; clicks: {', '.join(c.name for c in self._clicks)}")
            setattr(hit[0], kind, words)

    @property
    def _now(self):
        return self._clicks[-1]

    def play(self, *moves):
        """One moment of the video: everything on the line starts together. self.play(show(a, time=0.5), ...): times in
        seconds, the line lasts until its last verb ends. self.play(2, show(a, time=0.5), ...): the line lasts 2 s and the
        times are fractions of it."""
        total = None
        if moves and not isinstance(moves[0], Move):
            total, *moves = moves
            if not _number(total) or total <= 0:
                raise ValueError(f"self.play: the duration must be a number of seconds, more than 0, not {total!r}{_where()}")
        if not moves or not all(isinstance(m, Move) for m in moves):
            raise ValueError(f"self.play: nothing to play, or something that is not a verb{_where()}"
                             " (to stay still: self.pause)")
        timed = [(m, *m.timed(total)) for m in moves]
        if total is not None and abs(max(sum(x[1:]) for x in timed) / total - 1) > 1e-6:
            end = max(sum(x[1:]) for x in timed) / total
            raise ValueError(f"self.play: with a total duration, the times are fractions of it and the last one must end "
                             f"at 1; here it ends at {end:.4g}{_where()}")
        self._now.moments.append(timed)

    def pause(self, t):
        if not _number(t) or t <= 0:
            raise ValueError(f"self.pause: {t!r} must be a number of seconds, more than 0{_where()}")
        self._now.moments.append(t)

    def show_now(self, *items):
        """Show at once, without animation."""
        self.run_code(lambda scene: scene.add(*items))

    def hide_now(self, *items):
        """Remove at once, without animation."""
        self.run_code(lambda scene: scene.remove(*items))

    def run_code(self, f):
        """Call f(scene) at this point of the video (anything without duration)."""
        self._now.moments.append(f)

    def hold_end(self, t):
        """The last frame of this click stays still for t seconds (0.225 s unless said)."""
        self._now.settle = t

    add = show_now
    remove = hide_now

    def start(self, seconds=None, autoplay=False, loop=False, transition=None, transition_seconds=0.6):
        if transition not in (None, "dissolve"):
            raise ValueError(f"Unknown transition {transition!r}")
        if seconds is not None and (not _number(seconds) or seconds <= 0):
            raise ValueError("seconds must be positive")
        if not _number(transition_seconds) or transition_seconds < 0:
            raise ValueError("transition_seconds must be nonnegative")
        self._now.transition, self._now.duration = transition, transition_seconds
        self._now.lasts, self._now.autoplay, self._now.loop = seconds, autoplay, loop

    def click(self, name, seconds=None, autoplay=False, loop=False, transition=None, transition_seconds=0.6):
        if any(c.name == name for c in self._clicks):
            raise ValueError(f"Duplicate click {name!r}")
        self._clicks.append(Click(name))
        self.start(seconds, autoplay, loop, transition, transition_seconds)

    def notes(self, start=None, /, repeat=False, **clicks):
        """self.notes("...") or self.notes(start="...", indicator="..."): what is said at each click, by click name.
        repeat=True: clicks without a note show the first one again (otherwise nothing)."""
        self._repeat = repeat
        for n, words in ({"start": start} if start else clicks).items():
            self._said.append((n, "text", _prose(words)))

    def bridge(self, words, on=None):
        """Sentence that leads to the next slide (on: click name; the last one by default)."""
        self._said.append((on, "bridge", _prose(words)))

    def not_spoken(self, words, on=None):
        self._said.append((on, "extra", _prose(words)))


    def describe(self):
        steps, notes = [], {}
        for c in self._clicks:
            seconds = c.lasts or (c.length() + c.settle if c.animated else 0)
            steps.append(dict(name=c.name, seconds=seconds, autoplay=c.autoplay, loop=c.loop,
                              transition=c.transition, transition_seconds=c.duration, animated=c.animated))
            fallback = self._clicks[0].text if self._repeat else ""
            notes[c.name] = tail(c.text or fallback or "", c.bridge, c.extra)
        return dict(title=self.title, steps=steps, notes=notes)
