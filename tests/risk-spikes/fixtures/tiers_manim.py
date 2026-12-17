# Hand-labelled S1 fixture (raw Manim). Each statement's first line ends with "# expect: TIER", and for tier 3 also the expected construct.
from manim import *


class Labelled(Scene):
    def construct(self):
        c = Circle(radius=1.5, color=RED)  # expect: 1
        t = Text("Hi").scale(2).to_edge(UP)  # expect: 1
        s = Square().next_to(c, RIGHT * 2, buff=0.5)  # expect: 1
        g = VGroup(c, s)  # expect: 1
        self.play(Create(c), Write(t))  # expect: 1
        self.play(c.animate.shift(LEFT * 3).set_color(BLUE), run_time=2)  # expect: 1
        self.wait(0.5)  # expect: 1
        self.play(Transform(c, s))  # expect: 1
        dots = [Dot(point=[i, 0, 0]) for i in range(3)]  # expect: 3 assign
        ax = Axes(x_range=[0, 5])  # expect: 3 Axes
        self.play(FadeIn(Dot(ax.c2p(1, 2))))  # expect: 2
        c.add_updater(lambda m: m.shift(UP))  # expect: 3 add_updater
        self.add(g)  # expect: 1
        self.next_step()  # expect: 1
        t.move_to(np.array([1, 2, 0]))  # expect: 2
        x = 3  # expect: 3 assign
