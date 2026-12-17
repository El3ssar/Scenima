# Hand-labelled S1 fixture (deck language). Each statement's first line ends with "# expect: TIER", and for tier 3 also the expected construct.
from deck.stage import *

ORANGE = "#f80"


class Labelled(Slide):
    title = "Not a scope: class attributes are not counted"

    def objects(self):
        self.a = formula(lhs="x", eq="=", rhs="1")  # expect: 1
        self.b = text("plain words")  # expect: 1
        self.c = text(f"value {self.a}")  # expect: 2
        self.d = box(width=400, height=2 * 100)  # expect: 1
        self.e = forecast_pair(RED, at=(960, 238))  # expect: 3 forecast_pair
        self.f, self.g = text("one"), text("two")  # expect: 3 tuple-assign
        self.LAG = 0.05  # expect: 3 assign
        self.h = formula(*["a", "b"])  # expect: 2
        self.i = text(  # expect: 1
            "spans",
            size=40,
        )

    def layout(self):
        look(self.a, at=(120, 230))  # expect: 1
        look(self.a, self.b, color=ORANGE, size=42)  # expect: 1
        look(self.b, at=(self.a.right + 12, 300))  # expect: 2
        look(self.c, at=self.graph.time_at)  # expect: 1
        right_of(self.c, self.a, 60, y_of=self.a.eq)  # expect: 1
        look(self.d, at=(-120, 40), anchor="center")  # expect: 1
        self.d.move_to(self.a)  # expect: 3 move_to
        for item in (self.a, self.b):  # expect: 3 for
            look(item, size=30)

    def script(self):
        self.start(seconds=2.9, autoplay=False)  # expect: 1
        self.play(show(self.a, time=0.5), write(self.b, after=0.1))  # expect: 1
        self.play(2, move(self.a, dx=-40, dy=20))  # expect: 1
        self.click("largest", seconds=1.8)  # expect: 1
        self.play(*[draw(c, time=1.0) for c in self.curves])  # expect: 2
        self.play(show(self.a, time=self.LAG * 2))  # expect: 2
        self.play(custom(lambda s: None))  # expect: 2
        custom(lambda s: None)  # expect: 3 custom
        self.run_code(print)  # expect: 3 run_code
        self.pause(0.5)  # expect: 1
        if self.d:  # expect: 3 if
            self.pause(1)

    def speaker_notes(self):
        self.notes(start="Hello.", largest="The largest step.")  # expect: 1
        self.notes(start=not_spoken("aside"))  # expect: 2

    def helper(self):
        look(self.a)
