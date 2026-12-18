"""The presenting rules of README.md ("Presenting") as a reference model the checks compare against."""


class Presenter:
    """slides: [{"id", "steps": [{"name", "autoplay", "animated", ...}], "back_to_opening"?}] in manifest order;
    a slide without back_to_opening counts as false."""

    def __init__(self, slides):
        self.slides = [s for s in slides if s["steps"]]
        self.s, self.k = 0, 0
        self.phase = self._entry()

    def _step(self):
        return self.slides[self.s]["steps"][self.k]

    def _entry(self):
        step = self._step()
        return "playing" if step.get("autoplay") or not step.get("animated", True) else "first"

    def _enter(self, s, k):
        self.s, self.k = s, k
        self.phase = self._entry()

    def state(self):
        return {"slide": self.slides[self.s]["id"], "step": self._step()["name"], "state": self.phase}

    def press(self, key):
        if key == "wait":
            if self.phase == "playing":
                self.phase = "held"
        elif key == "next":
            if self.phase == "first":
                self.phase = "playing"
            elif self.phase == "playing":
                self.phase = "held"
            elif self.k + 1 < len(self.slides[self.s]["steps"]):
                self._enter(self.s, self.k + 1)
            elif self.s + 1 < len(self.slides):
                self._enter(self.s + 1, 0)
        elif key == "back":
            if self.k > 0:
                self.s, self.k, self.phase = self.s, self.k - 1, "held"
            elif self.phase != "first" and self.slides[self.s].get("back_to_opening"):
                self.phase = "first"             # the slide's opening picture differs from what surrounds it
            elif self.s > 0:
                self.s = self.s - 1
                self.k, self.phase = len(self.slides[self.s]["steps"]) - 1, "held"
        else:
            raise ValueError(key)
        return self.state()


def expected(slides, keys):
    """The events a correct player gives for these keys: the opening state, then one per key."""
    p = Presenter(slides)
    events = [dict(key="open", **p.state())]
    for key in keys:
        events.append(dict(key=key, **p.press(key)))
    return events
