"""Part 2: geometric time discretisation (thesis Ch. 4 notation)."""

from deck.stage import *
from deck.statics import *
from slides.drawings.sagitta_arc import (
    beside_point,
    construction,
    from_step,
    one_step,
    pen,
    ring,
    steps,
    straight,
    triangle,
)
from slides.drawings.sagitta_step import (
    BENT,
    FLAT,
    M_STAR,
    MIDDLE,
    OPEN,
    away,
    axes,
    bound_mark,
    chord,
    chosen,
    coarse,
    fine_samples,
    fine_step,
    grown_stems,
    largest,
    one_by_one,
    sample_labels,
    stems,
    triplet_drawing,
    triplet_labels,
    whole_arc,
)
from slides.drawings.verbs import draw_one_by_one, grow_arrow_shape, show_one_by_one
from slides.style import *

section("part2")


GONE = "#B9C1CE"  # what the projection removes
POINT_SIZE, S_SIZE = 30.5, 33.3  # labels A, B, C and s(t;h) on the arc, the same on the three slides that share it


def sagitta_start():
    """s = : ends one slide and starts the next."""
    m = formula(s="s", eq="=")
    look(m, size=37, at=(1010, 310))
    look(m.s, color=ORANGE)
    return m


class Part2Divider(Divider):
    number = "02"
    title = "Geometric time discretization"
    question = "How to discretize a trajectory to compare forecast **across systems**?"

    def speaker_notes(self):
        self.notes(
            "Part two: the sampling step.",
        )


class Regimes(Slide):
    title = "Discretization time"
    settings = "Lorenz · x-z projection"

    def objects(self):
        self.extremes = plot("figures/dt_regimes.py", panels=("too fine", "too coarse"))
        self.all = plot("figures/dt_regimes.py", panels=("too fine", "sagitta", "too coarse"))

    def layout(self):
        look(self.extremes, self.all, at=(100, 300), w=1720)

    def script(self):
        # Too fine on the left and too coarse on the right.
        self.start()


        self.add(self.extremes)


        # The sagitta panel appears between them (the picture with all three replaces the one with two).
        self.click("sagitta")


        self.remove(self.extremes)
        self.add(self.all)

    def speaker_notes(self): 
        self.notes(
            start="""
                [c0] A Lorenz segment sampled at Δt = 0.008: consecutive points almost on a straight line.
                At Δt = 0.12 the straight segments cut across the loops.
            """,
            sagitta="[c1] The same segment at Δt* = 0.022, the step the sagitta rule selects.",
        )


class LinearStep(Slide):
    title = "Error of a linear step"

    def objects(self):
        self.zoom, self.back, self.drawn, self.straightened = value(0), value(0), value(0), value(0)
        self.view = {"at": (500, 600), "width": 640}  # the zoomed step: middle and length of its chord, px
        self.arc = steps(0, self.view)  # illustrative
        self.traced = redrawn(lambda: pen(self.drawn.get_value()))
        self.chords = redrawn(lambda: straight(self.straightened.get_value()))
        self.zoomed = redrawn(lambda: steps(self.zoom.get_value(), self.view))
        self.step = one_step(self.view, v_length=270, a_scale=0.42)  # lengths of the arrows: v in px, a as a factor
        self.widened = redrawn(lambda: from_step(self.back.get_value(), self.view))
        self.drawing = construction(font_size=POINT_SIZE, s_size=S_SIZE)
        self.tip = self.step.tips

        self.v_mark, self.a_mark = formula("v"), formula("a")
        self.along_mark, self.across_mark = formula(along=r"a_{\parallel}"), formula(across=r"a_{\perp}")
        self.along_fly, self.across_fly = formula(along=r"a_{\parallel}"), formula(across=r"a_{\perp}")
        self.s_mark = formula(s="s")
        self.times = group(formula(y="y(t-h)"), formula(y="y(t)"), formula(y="y(t+h)"))

        self.velocity = formula(v="v", eq="=", dy=r"\dot y")
        self.acceleration = formula(a="a", eq="=", ddy=r"\ddot y")
        self.split = formula(
            a="a", eq="=", ddy=r"\ddot y", eq2="=", along=r"a_{\parallel}", plus="+", across=r"a_{\perp}"
        )
        self.bending = formula(bar="|", across=r"a_{\perp}", bar2="|")
        self.sagitta = formula(
            s="s", approx=r"\approx", half=r"\tfrac12\,", bar="|", across=r"a_{\perp}", bar2="|", h=r"\,h^{2}"
        )

        self.word = text("sagitta")
        self.defined = sagitta_start()

    def layout(self):
        look(self.word, size=64, color=ORANGE, at=(1280, 540), anchor="center")
        for glyph in glyphs(self.word):
            glyph.reverse_points()  # drawn in the direction of the formulas: the shapes deform without collapsing
        look(self.velocity, self.acceleration, self.split, self.bending, self.sagitta, size=42)
        look(self.velocity, at=(1040, 400))
        look(self.acceleration, self.split, at=(1040, 490))
        look(self.bending, at=(1040, 490))
        look(self.sagitta, at=(1040, 630))
        look(
            self.v_mark,
            self.a_mark,
            self.along_mark,
            self.across_mark,
            self.along_fly,
            self.across_fly,
            self.s_mark,
            size=38,
        )
        look(self.v_mark, color=BLUE, at=(self.tip.v[0] + 28, self.tip.v[1] - 12), anchor="center")
        look(self.a_mark, at=(self.tip.a[0] - 4, self.tip.a[1] + 30), anchor="center")
        look(
            self.along_mark,
            self.along_fly,
            color=MUTED,
            at=(self.tip.along[0] - 22, self.tip.along[1] - 30),
            anchor="center",
        )
        look(
            self.across_mark,
            self.across_fly,
            color=ORANGE,
            at=(self.tip.across[0] + 42, self.tip.across[1] + 4),
            anchor="center",
        )
        look(*self.times, size=POINT_SIZE)
        look(self.s_mark, color=ORANGE, at=(self.step.half[0] - 34, self.step.half[1] + 2), anchor="center")
        for mark, at, dx, dy in zip(self.times, self.step.ends, (-12, -24, 10), (-18, -34, -34)):
            look(mark, at=(at[0] + dx, at[1] + dy), anchor="right" if dx < 0 else "left")
        look(self.velocity.v, self.velocity.dy, color=BLUE)
        look(self.split.along, color=MUTED)
        look(
            self.split.across,
            self.bending.bar,
            self.bending.across,
            self.bending.bar2,
            self.sagitta.bar,
            self.sagitta.across,
            self.sagitta.bar2,
            self.sagitta.s,
            color=ORANGE,
        )

    def script(self):
        # The trajectory is traced, its samples appear, and straight steps replace it; the gaps are filled.
        self.start(seconds=2.0, autoplay=False)


        self.show_now(self.traced)
        self.play(run(self.drawn, 1, time=0.8))
        self.play(show_one_by_one(self.arc.points_, lag=0.5, scale=0.4, time=0.6))
        self.show_now(self.chords)
        self.play(run(self.straightened, 1, time=1.1), show(self.arc.areas, after=0.5, time=0.6))


        # The view moves in on one of the steps.
        self.click("zoom", seconds=1.0, autoplay=True)


        self.hide_now(self.traced, self.chords, *self.arc.get_family())  # the same picture, now redrawn from zoom
        self.show_now(self.zoomed)
        self.play(run(self.zoom, 1, time=0.8))


        # At the middle point: the velocity v = y' and then the acceleration a = y''.
        self.click("vectors", seconds=1.2, autoplay=True)


        self.play(show(self.step.middle, scale=0.4, time=0.3))
        self.play(
            grow_arrow_shape(self.step.v, time=0.6),
            show(self.v_mark, after=0.35, time=0.35),
            write(self.velocity, after=0.35, time=0.3),
        )
        self.play(
            grow_arrow_shape(self.step.a, time=0.6),
            show(self.a_mark, after=0.35, time=0.35),
            write(self.acceleration, after=0.35, time=0.3),
        )


        # The arrow a splits in two, along v and across it: a = y'' = a_par + a_perp.
        self.click("split", seconds=1.8, autoplay=True)


        along_copy, across_copy = self.step.a.copy(), self.step.a.copy()
        self.play(
            restyle(self.step.a, color="#B9C1CE", time=0.9),
            reshape(along_copy, self.step.along, start=0.04, time=0.86),
            reshape(across_copy, self.step.across, start=0.04, time=0.86),
            show(self.step.sides, after=0.4, time=0.5),
            show(self.along_mark, self.across_mark, after=0.6, time=0.4),
        )
        self.show_now(self.along_fly, self.across_fly)
        self.play(morph(self.acceleration, self.along_fly, self.across_fly, self.split, time=0.9))


        # Rings around a_perp, in the formula and in the drawing.
        self.click("across", seconds=0.8, autoplay=True)


        self.rings = group(*[ring(m, radius=31) for m in (self.split.across, self.across_mark)])
        self.play(draw_one_by_one(self.rings, lag=0, time=0.7))


        # Only a_perp stays, in the drawing and in the formula: |a_perp|.
        self.click("normal", seconds=0.8, autoplay=True)


        self.play(
            hide(self.rings, time=0.4),
            hide(self.step.a, self.step.along, self.step.sides, self.a_mark, self.along_mark, time=0.5),
            morph(self.split, self.bending, time=0.9),
        )


        # The arrow a_perp becomes the length s (gap from chord to trajectory): s ~ 1/2 |a_perp| h^2.
        self.click("sagitta", seconds=1.4, autoplay=True)


        self.play(
            reshape(self.step.across, self.step.sagitta_shape, time=0.9),
            reshape(self.across_mark, self.s_mark, time=0.9),
            hide(self.step.v, self.v_mark, time=0.4),
            show(self.times, after=0.5, time=0.4),
            morph(self.bending, self.sagitta, keep=True, after=0.4, time=0.9),
        )


        # The s of the formula grows into the word 'sagitta'; the other formulas leave.
        self.click("word", seconds=0.8, autoplay=True)


        self.first, *self.letters = glyphs(self.word)
        self.play(
            reshape(self.sagitta.s[0], self.first, time=1.0),
            show_one_by_one(group(*self.letters), lag=0.5, scale=0.4, time=0.5, after=0.5),
            hide(self.velocity, self.bending, *self.sagitta.submobjects[1:], time=0.5),
        )


        # The view moves out to the drawing with three samples A, B, C of the next slide; the word becomes the start
        # of 's ='.
        self.click("plot", seconds=1.2, autoplay=True)


        self.hide_now(self.zoomed, self.step.across, self.step.sagitta_shape, self.step.middle)
        self.show_now(self.widened)  # the zoomed step, now redrawn from back: the view moves out while it widens
        self.play(
            reshape(self.first, self.defined.s[0], time=1.8),
            reshape(group(*self.letters), group(*self.defined.eq), time=1.8),
            run(self.back, 1, time=1.8),
            hide(self.s_mark, time=0.5),
            *[
                each_frame(m, beside_point(m, label.y, k, self.view), time=1.8)
                for k, (m, label) in enumerate(zip(self.times, self.drawing.labels))
            ],
            *[show(label.point, label.eq, after=1.5, time=0.4) for label in self.drawing.labels[:3]],
            show(self.drawing.labels[3], self.drawing.corner, after=1.5, time=0.4),
        )

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] Sampling replaces the trajectory by straight steps. We want to measure the error this makes.
            """,
            zoom="""
                [c1] One of the steps: the gap between the trajectory and the straight line.
            """,
            vectors="""
                [c2] The velocity and the acceleration at a point of the trajectory.
            """,
            split="""
                [c3] The acceleration has a part along the velocity and a part across it. Only the part across bends the
                trajectory.
            """,
            across="""
                [c4] This is the part that matters.
            """,
            normal="""
                [c5] Estimating that part from derivatives of the data is not easy or reliable.
            """,
            sagitta="""
                [c6] So we take another way: a length that we can measure and that is proportional to |a⊥|.
            """,
            word="""
                [c7] This length is the sagitta.
            """,
            plot="""
                [c8] The same drawing for three samples.
            """,
        )
        self.not_spoken("""
            Thesis Ch. 4 eqs. accel_decomp and sagitta_aperp. Drawing:
            slides/drawings/sagitta_arc.py (illustrative arc, no data).
        """)


class SagittaDefinition(Slide):
    title = "The sagitta"

    def objects(self):
        self.drawing = construction(font_size=POINT_SIZE, s_size=S_SIZE)  # illustrative
        self.arrows = triangle(u_length=170)
        self.whole_mark, self.u_mark = formula(BA="B-A"), formula(u="u")
        self.whole_fly, self.onto_fly = formula(BA="B-A"), formula(BA2="B-A")

        # derivation
        self.first_drawing = sagitta_start()
        self.direction = formula(u="u", eq="=", chord=r"\frac{C-A}{|C-A|}")
        self.direction_word, self.along_word = text("direction of the chord"), text("part along the chord")
        self.along = formula(u="u", uT=r"\,u^{\top}", open2="(", BA2="B-A", close2=")")
        self.length = formula(r"\underbrace{\phantom{u^{\top}(B-A)}}_{\text{length}}")
        self.rest = formula(
            s="s",
            eq="=",
            left=r"\big|",
            open="(",
            BA="B-A",
            close=")",
            minus="-",
            u="u",
            uT=r"\,u^{\top}",
            open2="(",
            BA2="B-A",
            close2=")",
            right=r"\big|",
        )
        self.sagitta = formula(
            s="s",
            eq="=",
            left=r"\big|",
            I="(I-",
            u="u",
            uT=r"\,u^{\top}",
            end=")",
            open="(",
            BA="B-A",
            close=")",
            right=r"\big|",
        )

        # expansion
        self.direction_v = formula(u="u", eq="=", v=r"\frac{v}{|v|}", order=r"+\mathcal{O}(h^{2})")
        self.taylor = formula(
            A="A",
            eq="=",
            at=r"y(t-h)",
            eq2="=",
            B="y(t)",
            minus="-",
            vh=r"v\,h",
            plus="+",
            half=r"\tfrac12\,",
            a="a",
            h=r"\,h^{2}",
            order=r"+\mathcal{O}(h^{3})",
        )
        self.difference = formula(
            BA="B-A",
            eq="=",
            vh=r"v\,h",
            minus="-",
            half=r"\tfrac12\,",
            a="a",
            h=r"\,h^{2}",
            order=r"+\mathcal{O}(h^{3})",
        )
        self.expanded = formula(
            s="s",
            eq="=",
            left=r"\big|",
            I="(I-",
            u="u",
            uT=r"\,u^{\top}",
            end=")",
            open=r"\big(",
            vh=r"v\,h",
            minus="-",
            half=r"\tfrac12\,",
            a="a",
            h=r"\,h^{2}",
            close=r"\big)",
            right=r"\big|",
            order=r"+\mathcal{O}(h^{3})",
        )
        self.split = formula(
            s="s",
            eq="=",
            left=r"\big|",
            I="(I-",
            u="u",
            uT=r"\,u^{\top}",
            end=")",
            open=r"\big(",
            vh=r"v\,h",
            minus="-",
            half=r"\tfrac12\,",
            open3="(",
            along=r"a_{\parallel}",
            plus="+",
            across=r"a_{\perp}",
            close3=")",
            h=r"\,h^{2}",
            close=r"\big)",
            right=r"\big|",
            order=r"+\mathcal{O}(h^{3})",
        )
        self.across_fly = formula(across="a")
        self.result = formula(
            s="s",
            eq="=",
            half=r"\tfrac12\,",
            left="|",
            across=r"a_{\perp}",
            right="|",
            h=r"\,h^{2}",
            order=r"+\mathcal{O}(h^{3})",
        )

    def layout(self):
        look(
            self.whole_mark,
            self.whole_fly,
            self.onto_fly,
            size=32,
            at=(self.arrows.whole_at[0] + 45, self.arrows.whole_at[1] + 48),
            anchor="center",
        )
        look(self.u_mark, size=34, color=BLUE, at=self.arrows.u_at, anchor="center")
        look(self.direction, self.along, self.rest, self.sagitta, size=37)
        look(self.direction, at=(1010, 440))
        look(self.along, at=(1010, 590), color=BLUE)
        look(self.length, size=37, color=BLUE)
        below(self.length, self.along.uT, 14)
        self.length.shift(np.array([self.along.get_right()[0] - self.length.get_right()[0], 0, 0]))
        look(self.direction_word, self.along_word, size=26, color=MUTED)
        look(self.direction_word, at=(1310, 440))
        look(self.along_word, at=(1310, 590))
        look(self.rest, self.sagitta, self.expanded, at=(1010, 310))
        look(self.rest.u, self.rest.uT, self.rest.open2, self.rest.BA2, self.rest.close2, color=BLUE)

        look(
            self.expanded,
            self.result,
            self.direction_v,
            self.taylor,
            self.difference,
            self.split,
            self.across_fly,
            size=37,
        )
        look(self.split, at=(1010, 310))
        look(self.direction_v, at=(1010, 440))
        look(self.taylor, at=(1010, 590))
        look(self.difference, at=(1010, 690))
        look(self.result, size=44, at=(1010, 310))
        self.across_fly.move_to(self.expanded.a)
        for copy in (self.whole_fly, self.onto_fly, self.across_fly):
            copy.set_opacity(0)  # it appears on the way
        look(
            self.direction.u,
            self.direction_v.u,
            self.direction_v.v,
            self.taylor.vh,
            self.difference.vh,
            self.expanded.vh,
            self.split.along,
            color=BLUE,
        )
        look(*[m for x in (self.sagitta, self.expanded, self.split) for m in (x.u, x.uT)], color=BLUE)
        look(self.split.vh, color=GONE)
        look(self.result.left, self.result.across, self.result.right, self.split.across, color=ORANGE)
        look(*[x.s for x in (self.rest, self.sagitta, self.expanded, self.split, self.result)], color=ORANGE)

    def script(self):
        # Three samples A, B, C; the vector B - A, its label and its part along the chord fade in together, then s =
        # becomes s = |(I - u u^T)(B - A)|.
        self.start(seconds=1.4, autoplay=True)


        self.show_now(self.drawing, self.first_drawing, self.whole_fly)
        self.play(show(self.arrows.whole, self.whole_mark, self.arrows.along, time=0.6))
        self.play(morph(self.first_drawing, self.whole_fly, self.sagitta, time=0.8))

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] Three samples A, B, C at t − h, t and t + h. The vector from A to B.

                What is left when this part is removed is the sagitta.
            """,
        )
        self.not_spoken("""
            Thesis Ch. 4 eqs. sagitta_def, chord_direction, taylor_A, BA_vector (jerk term in O(h³)), u_approx, proj_BA,
            sagitta_aperp. Drawing: slides/drawings/sagitta_arc.py, clip: figures/construction.py (illustrative arc, no data).
        """)


class BoundToStep(Slide):
    title = "From error to step"

    def objects(self):
        self.h, self.x, self.drawn, self.named, self.marked = value(OPEN), value(MIDDLE), value(0), value(1), value(0)
        self.epsilon = 55  # length of the bound, px
        self.small = 125  # h at which the bound appears, px along the arc
        drawing_at = triplet_drawing(self.epsilon, font_size=34)
        labels_at = triplet_labels(font_size=POINT_SIZE)
        bound_at = bound_mark(self.epsilon, font_size=38)
        self.arc = whole_arc()
        self.drawing = redrawn(lambda: drawing_at(self.x.get_value(), self.h.get_value(), self.marked.get_value()))
        self.labels = redrawn(lambda: labels_at(self.h.get_value()).fade(1 - self.named.get_value()))
        self.bar = redrawn(lambda: bound_at(self.x.get_value(), self.h.get_value(), self.drawn.get_value()))
        self.h_bent = largest(BENT, self.epsilon)
        self.first = redrawn(
            lambda: drawing_at(BENT, self.h_bent, 1, away(self.x.get_value(), BENT, self.h_bent))
        )  # stays behind
        self.s_mark = formula(s="s", of="(t;h)")
        self.last_slide = construction(font_size=POINT_SIZE, s_size=S_SIZE)
        self.corner = self.last_slide.corner

        self.result = formula(
            s="s",
            eq="=",
            half=parts(r"\tfrac12\,", "one bar two"),
            a=parts(r"|a_{\perp}|", "left a perp right"),
            h=parts(r"\,h^{2}", "h square"),
            order=r"+\mathcal{O}(h^{3})",
        )
        self.bound = formula(s="s", le=r"\le", e=r"\varepsilon")
        self.bounded = formula(
            half=parts(r"\tfrac12\,", "one bar two"),
            a=parts(r"|a_{\perp}|", "left a perp right"),
            h=parts(r"\,h^{2}", "h square"),
            eq=r"\;\lesssim\;",
            e=r"\varepsilon",
        )
        ROOT = r"\sqrt{\frac{2\,\varepsilon}{|a_{\perp}%s|}}"
        self.step = formula(h="h", eq=r"\;\lesssim\;", root=parts(ROOT % "", "sign rule two e bar left a perp right"))
        self.normal = formula(
            a=parts(r"|a_{\perp}|", "left a perp right"),
            eq="=",
            frac=parts(r"\frac{2\,s}{h^{2}}", "two s bar h square"),
            order=r"+\mathcal{O}(h)",
        )
        self.step_t = formula(
            h="h", eq=r"\;\lesssim\;", root=parts(ROOT % "(t)", "sign rule two e bar left a perp open t close right")
        )

    def layout(self):
        look(self.s_mark, size=S_SIZE, color=ORANGE)
        self.s_mark.move_to(self.last_slide.labels[3])
        look(self.result, self.bound, size=42)
        look(self.bounded, size=44)
        look(self.step, self.step_t, size=48)
        look(self.result, at=(1010, 310))
        look(self.bound, at=(1010, 430))
        look(self.bounded, at=(1010, 370))
        look(self.step, self.step_t, at=(1010, 370))
        look(self.normal, size=44, at=(1010, 540))
        look(self.result.s, self.result.a, self.bound.s, self.bounded.a, color=ORANGE)
        for f in (self.step, self.step_t):
            look(f.root.left, f.root.a, f.root.perp, f.root.right, color=ORANGE)
            look(f.root.e, color=RED)
            look(f.h, color=BLUE)
        look(self.step_t.root.open, self.step_t.root.t, self.step_t.root.close, color=ORANGE)
        look(self.normal.a, self.normal.frac.s, color=ORANGE)
        look(self.normal.frac.h, color=BLUE)
        look(self.bound.e, self.bounded.e, color=RED)
        look(self.result.h.h, self.bounded.h.h, color=BLUE)

    def script(self):
        # h shrinks, the bound eps is drawn beside the sagitta and s <= eps is written.
        self.start(seconds=1.5, autoplay=False)


        self.show_now(self.arc, self.drawing, self.corner, self.labels, self.s_mark, self.result)
        self.play(hide(self.s_mark, self.corner, time=0.4))
        self.play(run(self.h, self.small, time=1.4))
        self.show_now(self.bar)
        self.play(run(self.drawn, 1, time=0.7), write(self.bound, after=0.3, time=0.6))


        # h grows until the sagitta reaches eps: the largest h that is allowed.
        self.click("largest", seconds=1.0, autoplay=True)


        self.play(run(self.h, largest(MIDDLE, self.epsilon), time=1.8))


        # s = 1/2 |a_perp| h^2 goes into s <= eps: 1/2 |a_perp| h^2 <~ eps.
        self.click("insert", seconds=0.8, autoplay=True)


        self.play(morph(self.result, self.bound, self.bounded, pairs={"le": "eq"}, new=("s",), time=1.2))


        # Solved for h, every piece travelling to its place: h <~ sqrt(2 eps / |a_perp|).
        self.click("solve", seconds=0.8, autoplay=False)


        self.root = self.step.root
        solved = [(self.bounded.e, self.root.e), (self.bounded.h.h, self.step.h), (self.bounded.eq, self.step.eq)]
        over = [(self.bounded.half.two, self.root.two)]
        under = [
            (self.bounded.half.bar, self.root.bar),
            (self.bounded.a, group(self.root.left, self.root.a, self.root.perp, self.root.right)),
        ]
        self.play(
            hide(self.bounded.half.one, self.bounded.h.square, time=0.4),
            *[reshape(a, b, time=1.2) for a, b in solved],
            *[reshape(a, b, arc=-1.6, time=1.2) for a, b in over],
            *[reshape(a, b, arc=1.6, time=1.2) for a, b in under],
            show(self.root.sign, self.root.rule, after=0.6, time=0.6),
        )


        # A copy of |a_perp| drops out of the root: |a_perp| = 2 s/h^2 + O(h), with s known from the samples.
        self.click("normal", seconds=0.8, autoplay=True)


        lifted = group(self.root.left, self.root.a, self.root.perp, self.root.right).copy()
        self.play(
            reshape(lifted, self.normal.a, time=1.0),
            show(self.normal.eq, self.normal.frac, self.normal.order, after=0.6, time=0.6),
        )


        # |a_perp| becomes |a_perp(t)|. The triplet moves to the bent part, passes eps and h shrinks; a copy stays,
        # the other goes to the flat part and h grows.
        self.click("places", seconds=4.0, autoplay=False)


        along = [
            (getattr(self.step.root, n), getattr(self.step_t.root, n))
            for n in ["sign", "rule", "two", "e", "bar", "left", "a", "perp", "right"]
        ]
        # 1. The formula: |a_perp| becomes |a_perp(t)|. The drawing: y(t-h), y(t), y(t+h) fade out, h appears on the arc.
        self.play(
            *[
                reshape(a, b, time=0.4)
                for a, b in [(self.step.h, self.step_t.h), (self.step.eq, self.step_t.eq), *along]
            ],
            show(self.step_t.root.open, self.step_t.root.t, self.step_t.root.close, after=0.2, time=0.2),  # (t) appears in the root
            hide(self.normal, time=0.3),  # the line |a_perp| = 2s/h^2 leaves
            run(self.named, 0, time=0.3),  # y(t-h), y(t), y(t+h) fade out
            run(self.marked, 1, time=0.6),  # h appears on both sides, the triplet takes its colours
        )
        self.pause(0.4)  # pause before the triplet moves
        
        # 2. With the same h, the triplet moves to where the trajectory bends more: s passes epsilon (it turns red).
        self.play(run(self.x, BENT, time=0.8))
        self.pause(0.4)  # pause with s above epsilon, before h shrinks
        
        # 3. There h shrinks until s = epsilon.
        self.play(run(self.h, self.h_bent, time=0.8))
        self.pause(0.4)  # pause with the small h, before the triplet moves on
        
        # 4. A copy of this triplet stays there, and the triplet moves on to where the trajectory is flatter: s is below epsilon.
        self.show_now(self.first)
        self.play(run(self.x, FLAT, time=1.0))
        self.pause(0.4)  # pause with s below epsilon, before h grows
        
        # 5. There h grows until s = epsilon.
        self.play(run(self.h, largest(FLAT, self.epsilon), time=0.8))

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] The sagitta measures the error of a straight step, and it grows with h². Now we fix the error that we
                accept: the sagitta has to stay below ε.
            """,
            largest="[c1] The largest h is the one whose sagitta is ε.",
            insert="[c2] The sagitta equation goes into the bound.",
            solve="[c3] Solved for h, to leading order: the bound gives the step.",
            normal="""
                [c4] The normal acceleration follows from the sagitta, and the sagitta is computed from the samples.
            """,
            places="""
                [c5] With the same h the sagitta passes ε where the trajectory bends more, so h has to be smaller there.
                Where it is flatter the sagitta is far below ε, and h can be larger.
            """,
        )
        self.not_spoken("""
            Thesis Ch. 4 eqs. error_bound and dt_bound, with the half-width h of eq. sagitta_aperp. The step of the rule is
            Δt* = m*Δt₀ = h, half of what the chord spans. Drawing: slides/drawings/sagitta_step.py (illustrative, no data).
        """)


class StepFromSamples(Slide):
    title = "From samples to step"

    def objects(self):
        self.m, self.grown = value(1), value(0)
        self.arc, self.dots = whole_arc(), fine_samples()
        self.dt0, self.dt0_at = fine_step()
        self.dt0_mark = formula(r"\Delta t_0")
        labels_at = sample_labels(font_size=27)
        self.triple = redrawn(lambda: chord(self.m.get_value()))
        self.names = redrawn(lambda: labels_at(self.m.get_value()))
        graph = {"at": (1110, 800), "spacing": 46, "scale": 2.1}  # origin, px between two m, stretch of the heights
        self.plot, self.bars = axes(**graph, height=430, font_size=32), stems(**graph, font_size=25)
        self.ring_, self.star = chosen(self.bars[M_STAR - 1], font_size=34, radius=19)
        self.line_, self.points, self.dt_at = coarse()
        self.dt_mark = formula(r"\Delta t^{*}")
        self.growing = redrawn(lambda: grown_stems(self.bars, self.grown.get_value()))

        self.samples = formula(y="y_i", eq="=", r=r"y(i\,\Delta t_0)")
        self.span = formula(h="h", eq="=", m="m", dt0=r"\,\Delta t_0")
        self.rule_ = formula(
            ms="m^{*}", eq="=", open=r"\max\{\,m:\ ", s="s(m)", le=r"\le", e=r"\varepsilon", close=r"\,\}"
        )
        self.best = formula(dt=r"\Delta t^{*}", eq="=", m="m^{*}", dt0=r"\,\Delta t_0")

    def layout(self):
        look(self.samples, self.span, self.rule_, self.best, size=40)
        look(self.samples, self.span, at=(1110, 320))
        look(self.rule_, at=(1110, 240))
        look(self.best, at=(1110, 320))
        look(self.dt0_mark, self.dt_mark, size=34, color=BLUE)
        look(self.dt0_mark, at=(self.dt0_at[0], self.dt0_at[1] - 50), anchor="center")
        look(self.dt_mark, at=(self.dt_at[0] + 70, self.dt_at[1] + 34), anchor="center")
        look(self.span.h, self.best.dt, color=BLUE)
        look(self.rule_.s, color=ORANGE)
        look(self.rule_.e, color=RED)

    def script(self):
        # Samples at a fine step dt0: y_i = y(i dt0).
        self.start(seconds=1.5, autoplay=False)


        self.show_now(self.arc)
        self.play(show_one_by_one(self.dots, lag=0.3, scale=0.4, time=1.4))
        self.play(draw(self.dt0, time=0.4), show(self.dt0_mark, time=0.4), write(self.samples, time=0.7))


        # The triplet with m = 1 (h = m dt0), and the axes of s against m with the first stem.
        self.click("one", seconds=0.8, autoplay=True)


        self.play(
            hide(self.dt0, self.dt0_mark, self.samples, time=0.4),
            show(self.triple, self.names, after=0.2, time=0.6),
            write(self.span, after=0.4, time=0.6),
            show(
                self.plot.axes,
                self.plot.bound,
                self.plot.names.m,
                self.plot.names.s,
                self.plot.names.e,
                after=0.4,
                time=0.6,
            ),
        )
        self.show_now(self.growing)
        self.play(run(self.grown, 1, time=0.6))


        # m grows one by one, with a stem for each, until the sagitta passes eps.
        self.click("until", seconds=2.2, autoplay=True)


        spans = one_by_one(M_STAR)  # m = 2 .. m* + 1
        self.play(run(self.m, M_STAR + 1, time=2.4, rate=spans), run(self.grown, M_STAR + 1, time=2.4, rate=spans))
        self.hold_end(0.1)


        # Back one: m* = max{m: s(m) <= eps} is ringed; then dt* = m* dt0, with the coarse samples on the trajectory.
        self.click("step", seconds=2.5, autoplay=True)


        self.hide_now(self.growing)  # the same stems, as separate items
        self.show_now(*[x for b in self.bars for x in (b.line, b.point, b.number)])
        # 1. The choice of m*: the triplet goes back one step, from m* + 1 (s above epsilon) to m*.
        self.play(
            run(self.m, M_STAR, time=0.6),  # the triplet on the arc shrinks to m*
            show(self.ring_, time=0.4),  # ring around the point of m*
            reshape(self.bars[M_STAR - 1].number, self.star, time=0.5),  # its number on the axis becomes m*
            write(self.rule_, after=0.4, time=0.6),  # the formula m* = max{m: s(m) <= epsilon}
        )
        # 2. The step: the drawing keeps only the samples m* apart.
        self.play(
            morph(self.span, self.best, time=0.6),  # h = m dt0 becomes dt* = m* dt0
            hide(self.names, self.triple, time=0.3),  # the triplet and its labels leave
            restyle(*self.dots, color=LIGHT, time=0.5),  # the fine samples turn light grey
            draw(self.line_, after=0.3, time=1.0),  # the straight steps between the kept samples are traced
            show(self.points, after=0.3, time=0.4),  # the kept samples appear
            show(self.dt_mark, after=0.9, time=0.4),  # the label dt*
        )

    def speaker_notes(self):
        self.notes(
            start="[c0] The data: samples at a very fine step Δt₀.",
            one="[c1] We take a sample, one step to the left and one to the right, and compare the sagitta with ε.",
            until="[c2] It is below ε, so we take two steps, then three, and go on until the sagitta passes ε.",
            step="[c3] m* is the largest m below ε, and Δt* = m*Δt₀.",
        )
        self.not_spoken("""
            Thesis Ch. 4 eqs. discrete_sagitta and rule_absolute, at one sample. Drawing: slides/drawings/sagitta_step.py
            (illustrative arc, no data).
        """)


class Sampled(Slide):
    title = "Global criterion"
    settings = "Lorenz · m = 3 · Δt₀ = 0.01"

    def objects(self):
        self.samples = equation("p2_ti", r"$y_i=y(t_i),\qquad t_i=i\,\Delta t_0$")
        self.sagitta = equation("p2_si2", r"$s_i(m)=s(t_i;\,h),\qquad h=m\,\Delta t_0$")

    def layout(self):
        look(self.samples, at=(1000, 0), y_mid=250, scale=3.0)
        look(self.sagitta, at=(1000, 0), y_mid=345, scale=3.0)

    def script(self):
        self.start(seconds=48, autoplay=False)


        self.play_movie("figures/lorenz_p95.py", at=(70, 176), w=1780)
        self.add(self.samples, self.sagitta)

    def speaker_notes(self):
        self.notes(
            """
                [c0] On data sampled at Δt₀ the sagitta of the previous slide is taken at every sample i, with h = mΔt₀.
                Here Lorenz coloured by s_i(m): largest on the fast outer rims of the lobes, small inside. After 1.5 s the
                95 % below the percentile turn grey and the histogram appears: S(m), the 95th percentile, is set by the 5
                % of the trajectory that bends most per step.
            """,
        )
        self.not_spoken("""
            One clip (A_lorenz_p95.mp4): raw coordinates, m = 3, Δt₀ = 0.01, thesis Fig. 6 setting; P95 = 1.46.
        """)


class Rule(Slide):
    title = "Specifying ε"

    def objects(self):
        self.largest_step = equation(
            "p2_rule",
            r"$S(m)=P_{95}\big\{s_i(m)\big\},\qquad m^{*}=\max\big\{m:\;S(m)\le\varepsilon\big\},\qquad \Delta t^{*}=m^{*}\Delta t_0$",
        )

    def layout(self):
        look(self.largest_step, at=(100, 186), scale=3.0)

    def script(self):
        self.start(seconds=3, autoplay=False)


        self.play_movie("figures/dt_sweep.py", at=(100, 250), w=1720)
        self.add(self.largest_step)

    def speaker_notes(self):
        self.notes(
            """
                [c0] Sweep the step Δt = mΔt₀ on Lorenz: S grows with the step; below ε the step is admissible, above it
                is rejected. The largest admissible span is m* = 11, Δt* = 0.022.
            """,
        )
        self.not_spoken("""
            figures/dt_sweep.py: Lorenz, Δt₀ = 0.002, 95th percentile, standardised coordinates; m* = 11, S(11) = 0.089.
        """)


class ThreeSystems(Slide):
    title = "Common ε, different steps"
    settings = "ε = 0.1 · 95th percentile · Δt₀ = 0.002 · canonical parameters"

    def objects(self):
        self.curves = plot("figures/three_curves.py")
        self.attractors = plot("figures/three_systems.py")

    def layout(self):
        look(self.curves, at=(100, 230), w=1720)
        look(self.attractors, at=(100, 220), w=1720)

    def script(self):
        self.start()


        self.add(self.curves)


        self.click("attractors", transition="dissolve")


        self.remove(self.curves)
        self.add(self.attractors)

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] The same rule on Rössler, Lorenz and Chen: one tolerance ε = 0.1, three different crossings, 0.146,
                0.022 and 0.012.
            """,
            attractors="""
                [c1] Each attractor sampled at its own Δt*: the same geometric bending per step. Every forecast in the
                rest of the talk uses ε = 0.1 and the 95th percentile.
            """,
        )
        self.not_spoken("""
            Thesis Fig. 5 protocol; printed values are the thesis values (Rössler recomputes to 0.148, m* = 74).
        """)


class Part2Results(Slide):
    title = "Part 2: results"

    def objects(self):
        self.step = equation("p2_res_dt", r"$\Delta t\vphantom{\Big\{S_{95}^{*}(m)}$")
        self.rule = equation(
            "p2_res_eq",
            r"$\phantom{\Delta t}\;=\;\Delta t_0\cdot\max\big\{\,m:\;S(m)\le\textcolor{sag}{\varepsilon}\,\big\}\vphantom{\Big\{S_{95}^{*}(m)}$",
        )
        self.criterion = card(
            "1 · A geometric criterion for Δt",
            "Δt* is the largest step at which the sampled trajectory bends by at most ε from a straight line. It is read from three samples at a time, with no derivatives and no model.",
        )
        self.one_tolerance = card(
            "2 · One ε across systems",
            "The same tolerance gives each attractor its own step through its geometry. Every system then bends equally per step, so differences in forecasting reflect the model, not the sampling.",
        )
        self.interpretable = card(
            "3 · An interpretable tolerance",
            "ε bounds the error of treating the trajectory as straight between samples: with ε = 0.1, about ten percent of the standardized variability.",
        )
        self.attractors = plot("figures/three_systems.py", steps=False)

    def layout(self):
        look(
            self.step, self.rule, at=((1920 - self.rule.width(5.0)) / 2, 190), scale=5.0
        )  # step is the first symbol of rule
        look(self.criterion, at=(100, 350))
        look(self.one_tolerance, at=(690, 350))
        look(self.interpretable, at=(1280, 350))
        width = 330 * 3440 / 1290
        look(self.attractors, at=((1920 - width) / 2, 640), w=width)

    def script(self):
        self.start()


        self.add(self.step)


        self.click("criterion")


        self.add(self.rule, self.criterion)


        self.click("one_tolerance")


        self.add(self.one_tolerance, self.attractors)


        self.click("interpretable")


        self.add(self.interpretable)

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] The quantity we started from: Δt.
                [c1] It follows from one tolerance ε on the sagitta.
                [c2] The same ε gives each system its own step.
                [c3] ε reads as a bound on the error of linear interpolation between samples.
            """,
        )
        self.bridge("Part three: how we score a forecast.", on="start")
