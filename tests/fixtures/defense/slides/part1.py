"""Part 1: transients and reservoir topology."""

from deck.stage import *
from deck.statics import *
from slides.drawings.axis_label import axis_label, chaos_paper, source_line
from slides.drawings.cd_map import cd_map, cd_profile
from slides.drawings.cross_out import strike, strike_across, strike_through
from slides.drawings.cycle_activity import cycle_activity
from slides.drawings.cycle_network import cycle_network
from slides.drawings.dendrocycle import class_bars, dendrocycle_graph
from slides.drawings.distance_graph import distance_graph
from slides.drawings.exceedance import exceedance
from slides.drawings.place_line import centre_line, place_line
from slides.drawings.role_key import key_entry, place_key
from slides.drawings.saturation_cartoon import saturation_cartoon
from slides.drawings.share_bars import share_bars
from slides.drawings.synchronisation_graph import synchronisation_graph
from slides.drawings.synchronisation_table import place_heads, synchronisation_table
from slides.drawings.transient_ensemble import TEXT_COLORS, TICK, exceedance_graph, linear_estimates, spread_graph
from slides.drawings.two_networks import two_networks
from slides.drawings.verbs import (
    enlarge,
    grow_arrow,
    grow_from_centre,
    grow_from_left,
    recolor,
    recolor_one_by_one,
    show_one_by_one,
    shrink_away,
)
from slides.style import *

section("part1")


class Part1Divider(Divider):
    number = "01"
    title = "Transients & reservoir topology"
    question = "How long until a reservoir **synchronizes** with its input?"

    def speaker_notes(self):
        self.notes(
            """
                Part one: the synchronisation transient, and what the wiring of the reservoir has to do with it.
            """,
        )


class TwoCopies(Slide):
    title = "Same reservoir different initial states"

    def objects(self):
        self.t = value(0)
        COPY_1, COPY_2 = (390, 386), (390, 641)  # middle of the left side of each network
        self.INPUT = (180, 611)  # top left corner of the graph of u(t)
        self.copies = two_networks(at=(COPY_1, COPY_2), scale=0.375, input_at=self.INPUT, input_size=(150, 90))
        self.graph = distance_graph(at=(1215, 250), size=(545, 560))  # axes; also on the next slide, in the same place
        self.bar = self.graph.data_bar(y=915, height=26)

        self.x1 = formula(r"\mathbf{x}_1(t)")
        self.x2 = formula(r"\mathbf{x}_2(t)")
        self.x1_start = formula(r"\mathbf{x}_1(0)\sim\mathcal{U}(-1,1)^N")
        self.x2_start = formula(r"\mathbf{x}_2(0)=\mathbf{0}")
        self.u = formula(r"u(t)")

        self.distance = formula(r"\lVert \mathbf{x}_1(t)-\mathbf{x}_2(t)\rVert")
        self.t_label = formula(r"t")
        self.eps = formula(r"\varepsilon")
        self.T = formula("T")
        self.esp = text("ESP")
        self.esp_limit = formula(
            r"\forall\,\mathbf{x}_1(0),\,\mathbf{x}_2(0),\ \ \forall\,u(t):\quad "
            r"\lim_{t\to\infty}\,\lVert\mathbf{x}_1(t)-\mathbf{x}_2(t)\rVert=0"
        )
        self.forgetting = text("state forgetting")
        self.washout = formula(r"\text{washout}\ T_0 = T")
        self.training = formula(r"\text{training}")

        self.u_curve = redrawn(lambda: self.copies.input_curve(self.t.get_value()))
        self.d_curve = redrawn(lambda: self.graph.curve(self.t.get_value()))
        self.speeding_up = lambda x: x**1.5

    def layout(self):
        (right_1, y1), (right_2, y2) = self.copies.right_ends
        look(self.x1, size=34, at=(right_1 + 16, y1 - 22))
        look(self.x1_start, size=24, color=MUTED, at=(right_1 + 16, y1 + 22))
        look(self.x2, size=34, at=(right_2 + 16, y2 - 22))
        look(self.x2_start, size=24, color=MUTED, at=(right_2 + 16, y2 + 22))
        look(self.u, size=30, at=(self.INPUT[0], self.INPUT[1] - 12), anchor="bl")

        look(self.distance, size=26.4, color=TEXT, at=(self.graph.left - 14, self.graph.top - 10), anchor="bottom")
        look(self.t_label, size=26, color=TEXT, at=(self.graph.right + 16, self.graph.bottom))
        look(self.eps, size=30, color=TEXT, at=(self.graph.right + 14, self.graph.y(self.graph.eps)))

        x_T = self.graph.x(self.graph.T)
        look(self.T, size=30, color=GREEN_DARK, at=(x_T - 14, self.graph.y(self.graph.eps) + 36), anchor="right")
        look(self.washout, size=26, color=MUTED, at=((self.graph.x(0) + x_T) / 2, 940), anchor="top")
        look(
            self.training, size=26, color=GREEN_DARK, at=((x_T + self.graph.x(self.graph.t_end)) / 2, 940), anchor="top"
        )

        look(self.esp, size=40, weight="BOLD", color=GREEN_DARK, at=(370, 264))
        look(self.esp_limit, size=32, at=(370, 328))
        look(self.forgetting, size=27, color=GREEN_DARK)
        left_of(self.forgetting, self.esp_limit, 32, y_of=glyphs(self.esp_limit)[0])

    def script(self):
        # Two copies of one reservoir with the same input and different initial states; D(t) = |x1 - x2| is traced
        # until it reaches eps at T.
        self.start(seconds=2.3, autoplay=False)


        # already there before the press
        self.show_now(self.copies.networks, self.x1, self.x1_start, self.x2, self.x2_start)
        self.show_now(self.u, self.copies.input_frame, self.copies.fork)
        self.show_now(self.graph.axes, self.distance, self.t_label, self.graph.eps_line, self.eps)
        self.show_now(self.d_curve, self.u_curve)
        # the run: time goes to the end in 1.62 s, the curves are traced and the nodes are shaded along the way
        self.play(
            1.62,
            run(self.t, self.graph.t_end, rate=self.speeding_up),
            each_frame(
                self.copies.networks,
                lambda _, progress: self.copies.shade(self.graph.t_end * progress),
                rate=self.speeding_up,
            ),
        )
        self.play(0.45, show(self.graph.at_T.dot), draw(self.graph.at_T.drop), show(self.T))


        # The echo state property is shown with its limit, D(t) -> 0; the bar below splits the data into washout and
        # training.
        self.click("esp", seconds=0.7, autoplay=True)


        self.play(
            show(self.esp, self.esp_limit, self.bar.washout, self.bar.training, self.washout, self.training, self.forgetting, time=0.5)
        )

    def speaker_notes(self):
        self.notes(
            start="""
                [c1] The same reservoir is run twice with the same Ulam input; copy 1 starts from a random state, copy 2
                from zero. The plot shows D(t) = ||x1(t) - x2(t)|| on a log axis. It reaches eps = 1e-7 at T = 21 for this
                rho = 0.5 reservoir.
            """,
            esp="""
                [c2] This is the echo state property: for any two initial states and any input of the class considered, the
                distance goes to zero.
                [c3] The reservoir forgets its initial state.
                [c4] Those first T steps depend on the initial state, so they are discarded as washout, T_0 = T (grey),
                and training uses the rest (green).
            """,
        )
        self.not_spoken("""
            Real D(t): deck.synchronisation.reservoir(N=100, n_links=200, rho=0.5, seed=0), alpha=1,
            x1(0)=default_rng(1).uniform(-1,1,100), x2(0)=0, u=ulam(400, seed=3), eps=1e-7, T=21. Typicality: over seeds
            0..199 (same x1(0) and u), median T = 21, mean 20.5, range 15..24; thesis Table 2.1 gives mean T-bar = 21.02
            at rho 0.5. Seed 0 is the first seed whose T equals the median. The drawing is illustrative: the Motivation
            network E.WMAT rescaled to rho 0.5. Washout label written T_0 = T (thesis Ch. 2 calls the
            washout T_0, Ch. 3 the transient time T).
        """)


class LinearEstimate(Slide):
    title = "Linear estimate of the washout time"

    def objects(self):
        W, W_IN, X, STEP = r"\W\,", r"\W_{\mathrm{in}}\,", r"\vx", r"+\Delta t"

        # both copies: the update and its linear form
        self.update = formula(
            x=X + "_{1,2}",
            at="(t",
            dt=STEP,
            end=")",
            eq="=",
            tanh=r"\tanh\!\big(",
            Win=W_IN,
            u="u(t)",
            plus="+",
            W=W,
            xp=X + "_{1,2}",
            tp="(t)",
            rpar=r"\big)",
        )
        self.linear_update = formula(
            x=X + "_{1,2}",
            at="(t",
            dt=STEP,
            end=")",
            eq=r"\approx",
            Win=W_IN,
            u="u(t)",
            plus="+",
            W=W,
            xp=X + "_{1,2}",
            tp="(t)",
        )
        # their difference
        self.subtraction = formula(
            x1=X + "_1",
            at1="(t",
            dt1=STEP,
            end1=")",
            minus="-",
            x2=X + "_2",
            at2="(t",
            dt2=STEP,
            end2=")",
            eq="=",
            Win1=W_IN,
            u1="u(t)",
            plus1="+",
            W1=W,
            xp1=X + "_1",
            tp1="(t)",
            minus_u="-",
            Win2=W_IN,
            u2="u(t)",
            minus_x="-",
            W2=W,
            xp2=X + "_2",
            tp2="(t)",
        )
        DIFFERENCE = dict(lpar=r"\big(", xp1=X + "_1", tp1="(t)", minus_x="-", xp2=X + "_2", tp2="(t)", rpar=r"\big)")
        self.difference = formula(
            x1=X + "_1",
            at1="(t",
            dt1=STEP,
            end1=")",
            minus="-",
            x2=X + "_2",
            at2="(t",
            dt2=STEP,
            end2=")",
            eq="=",
            W=W,
            **DIFFERENCE,
        )
        START = DIFFERENCE | dict(tp1="(0)", tp2="(0)")
        self.iterated = formula(
            x1=X + "_1", at1="(t", end1=")", minus="-", x2=X + "_2", at2="(t", end2=")", eq="=", W=r"\W^{t}", **START
        )
        self.bound = formula(D="D(t)", eq=r"\lesssim", rt=r"\rho^{\,t}", D0=r"\,D(0)")

        # the worst case and its time
        self.initial = formula(
            D0="D(0)",
            eq="=",
            norm=r"\big\|" + X + r"_1(0)-" + X + r"_2(0)\big\|",
            le=r"\le",
            mid=r"\sqrt{N\cdot 2^2}",
            eq2="=",
            b=r"2\sqrt{N}",
        )
        self.crossing = formula(rt=r"\rho^{\,T_{\mathrm{lin}}}", b=r"\,2\sqrt{N}", eq="=", eps=r"\varepsilon")
        self.estimate = formula(
            T=r"T_{\mathrm{lin}}",
            eq="=",
            frac=parts(
                r"\frac{\ln\!\big(2\sqrt{N}/\varepsilon\big)}{\ln(1/\rho)}",
                "l n open two root roof N per eps close bar l2 n2 open2 one per2 rho close2",
            ),
        )
        self.strikes = [strike(GREEN, layer=5) for _ in range(2)]

        self.rho_is = group(formula(r"\rho ="), text("spectral radius of"), formula(r"\W"))

        self.graph = distance_graph(at=(1215, 250), size=(545, 560))  # as on the slide before
        self.d_curve = self.graph.curve()
        self.distance = formula(r"\lVert \mathbf{x}_1(t)-\mathbf{x}_2(t)\rVert")
        self.t_label, self.eps = formula("t"), formula(r"\varepsilon")
        self.T = formula("T")

        self.d0 = 2 * np.sqrt(self.graph.N)
        self.t_lin = np.log(self.graph.eps / self.d0) / np.log(self.graph.rho)
        self.envelope = self.graph.envelope(self.d0, SLATE)
        self.at_t_lin = self.graph.marker(self.t_lin, self.graph.eps, SLATE)
        self.envelope_start = formula(r"2\sqrt{N}")
        self.envelope_label = formula(r"\rho^{\,t}\, 2\sqrt{N}")
        self.T_lin = formula(r"T_{\mathrm{lin}}")

        self.rho_row, self.T_lin_row = formula(r"\rho"), formula(r"T_{\mathrm{lin}}")
        self.radii = [text(f"{x:g}") for x in linear_estimates()]
        self.estimates = [text(f"{x:.2f}") for x in linear_estimates().values()]
        self.TABLE_X, self.COLUMN, self.RHO_Y, self.T_LIN_Y = (
            1245,
            120,
            905,
            950,
        )  # middle of the first column, distance between columns, rows
        table_line = line(
            (self.TABLE_X - 30, self.RHO_Y + 22),
            (self.TABLE_X + 155 + 3 * self.COLUMN, self.RHO_Y + 22),
            color=LIGHT,
            width=1.4,
        )
        self.table = group(self.rho_row, self.T_lin_row, *self.radii, *self.estimates, table_line)

    def layout(self):
        look(self.update, self.linear_update, at=(120, 245))
        look(self.subtraction, at=(120, 345))
        look(self.difference, self.iterated, at=(120, 445))
        look(self.bound, at=(120, 555))
        look(self.initial, at=(120, 680))
        look(self.crossing, self.estimate, at=(120, 820))
        look(self.bound.rt, self.bound.D0, self.initial.D0, self.initial.b, color=SLATE)
        look(self.crossing.rt, self.crossing.b, self.estimate.T, color=SLATE)
        look(
            self.estimate.frac.two,
            self.estimate.frac.root,
            self.estimate.frac.roof,
            self.estimate.frac.N,
            self.estimate.frac.rho,
            color=SLATE,
        )
        look(self.crossing.eps, self.estimate.frac.eps, color=RED)
        strike_through(self.strikes[0], self.subtraction.Win1, self.subtraction.u1)
        strike_through(self.strikes[1], self.subtraction.Win2, self.subtraction.u2)

        look(*self.rho_is, color=MUTED)
        left, words, matrix = self.rho_is
        look(left, size=28, at=(400, 555))
        look(words, size=26, color=MUTED)
        right_of(words, left, 10, y_of=left)
        look(matrix, size=28)
        right_of(matrix, words, 8, y_of=left)

        look(self.distance, size=26.4, color=TEXT, at=(self.graph.left - 14, self.graph.top - 10), anchor="bottom")
        look(self.t_label, size=26, color=TEXT, at=(self.graph.right + 16, self.graph.bottom))
        look(self.eps, size=30, color=TEXT, at=(self.graph.right + 14, self.graph.y(self.graph.eps)))
        look(
            self.T,
            size=30,
            color=GREEN_DARK,
            at=(self.graph.x(self.graph.T) - 14, self.graph.y(self.graph.eps) + 36),
            anchor="right",
        )

        look(self.envelope_start, size=24, color=SLATE, at=(self.graph.x(0) + 18, self.graph.y(self.d0) - 4))
        t = 12  # the label is next to the envelope at this time
        look(
            self.envelope_label,
            size=28,
            color=SLATE,
            at=(self.graph.x(t) + 8, self.graph.y(self.d0 * self.graph.rho**t) - 12),
            anchor="bl",
        )
        look(self.T_lin, size=28, color=SLATE, at=(self.graph.x(self.t_lin) + 14, self.graph.y(self.graph.eps) - 34))

        look(self.rho_row, size=24, color=TEXT, at=(self.TABLE_X, self.RHO_Y), anchor="center")
        look(self.T_lin_row, size=24, color=SLATE, at=(self.TABLE_X, self.T_LIN_Y), anchor="center")
        for k in range(4):
            look(self.radii[k], size=22, at=(self.TABLE_X + 90 + self.COLUMN * k, self.RHO_Y), anchor="center")
            look(
                self.estimates[k],
                size=22,
                color=SLATE,
                at=(self.TABLE_X + 90 + self.COLUMN * k, self.T_LIN_Y),
                anchor="center",
            )

    def script(self):
        # The update of both copies: x_{1,2}(t+dt) = tanh(W_in u(t) + W x_{1,2}(t)).
        self.start(seconds=0.8, autoplay=False)


        self.show_now(
            self.graph.axes,
            self.distance,
            self.t_label,
            self.d_curve,
            self.graph.eps_line,
            self.eps,
            self.graph.at_T.dot,
            self.graph.at_T.drop,
            self.T,
        )
        self.play(0.45, show(self.update, rise=6))


        # Linearisation: tanh disappears, x_{1,2}(t+dt) ~ W_in u(t) + W x_{1,2}(t).
        self.click("linear", seconds=0.8, autoplay=True)


        self.play(morph(self.update, self.linear_update, time=0.8))


        # The linear equation is written twice and subtracted: x1(t+dt) - x2(t+dt) = W_in u + W x1 - W_in u - W x2.
        self.click("subtract", seconds=0.8, autoplay=True)


        # every piece flies from the first equation, once for each copy
        flights = [
            reshape(getattr(self.linear_update, a).copy().set_opacity(0), getattr(self.subtraction, b))
            for a, pieces in {
                "x": "x1 x2",
                "at": "at1 at2",
                "dt": "dt1 dt2",
                "end": "end1 end2",
                "eq": "eq",
                "Win": "Win1 Win2",
                "u": "u1 u2",
                "plus": "plus1",
                "W": "W1 W2",
                "xp": "xp1 xp2",
                "tp": "tp1 tp2",
            }.items()
            for b in pieces.split()
        ]
        self.play(
            1.0,
            *flights,
            show(self.subtraction.minus, self.subtraction.minus_u, self.subtraction.minus_x),
        )


        # The two W_in u(t) are struck out: same input for both copies.
        self.click("cancel", seconds=0.8, autoplay=True)


        self.play(
            # the input is the same for both copies
            *[draw(x, time=0.45) for x in self.strikes],
            recolor(
                self.subtraction.Win1,
                self.subtraction.u1,
                self.subtraction.Win2,
                self.subtraction.u2,
                color=MUTED,
                time=0.45,
            ),
        )


        # Both W merge in front of a bracket: x1(t+dt) - x2(t+dt) = W (x1(t) - x2(t)).
        self.click("factor", seconds=0.8, autoplay=True)


        other_W = self.subtraction.W2.copy().set_opacity(0)  # both W become the one in front of the bracket
        self.play(
            1,
            morph(self.subtraction, self.difference, pairs={"W1": "W"}, keep=True),
            custom(lambda t: [other_W.animate(run_time=t, rate_func=smooth).move_to(self.difference.W).set_opacity(1)]),
        )
        self.hide_now(other_W)


        # Iterated t times: x1(t) - x2(t) = W^t (x1(0) - x2(0)).
        self.click("iterate", seconds=0.8, autoplay=True)


        self.play(morph(self.difference, self.iterated, time=0.9))


        # The size of that difference, piece by piece: W^t becomes rho^t and the bracket becomes D(0), so D(t) <~
        # rho^t D(0).
        self.click("envelope", seconds=0.8, autoplay=True)


        lhs = group(
            self.iterated.x1,
            self.iterated.at1,
            self.iterated.end1,
            self.iterated.minus,
            self.iterated.x2,
            self.iterated.at2,
            self.iterated.end2,
        )
        rhs = group(
            self.iterated.lpar,
            self.iterated.xp1,
            self.iterated.tp1,
            self.iterated.minus_x,
            self.iterated.xp2,
            self.iterated.tp2,
            self.iterated.rpar,
        )
        self.play(
            1,
            reshape(lhs.copy().set_opacity(0), self.bound.D),
            reshape(self.iterated.eq.copy().set_opacity(0), self.bound.eq),
            reshape(self.iterated.W.copy().set_opacity(0), self.bound.rt),
            reshape(rhs.copy().set_opacity(0), self.bound.D0),
        )
        self.play(show(self.rho_is, time=0.4))


        # Worst case of D(0): every coordinate differs by at most 2, so D(0) <= sqrt(N 2^2) = 2 sqrt(N); the envelope
        # rho^t 2 sqrt(N) is drawn in the plot.
        self.click("worst_case", seconds=1.0, autoplay=True)


        self.play(hide(self.rho_is, time=0.3), morph(self.bound, self.initial, keep=True, time=0.8))
        self.play(
            show(self.envelope.dot, self.envelope_start, time=0.18),
            draw(self.envelope.curve, time=0.675),
            show(self.envelope_label, after=0.405, time=0.27),
        )


        # The envelope is set equal to the threshold: rho^T_lin 2 sqrt(N) = eps; eps turns red in the plot.
        self.click("threshold", seconds=0.8, autoplay=True)


        self.play(
            morph(self.bound, self.initial, self.crossing, keep=True, time=0.8),
            restyle(self.eps, color=RED, time=0.8),
            recolor(self.graph.eps_line, color=RED, time=0.8),
        )


        # Solved for T_lin = ln(2 sqrt(N)/eps) / ln(1/rho); T_lin is marked in the plot and the table of estimates
        # appears.
        self.click("estimate", seconds=0.8, autoplay=True)


        frac = self.estimate.frac
        root_N = group(frac.two, frac.root, frac.roof, frac.N)
        rest = group(*[x for x in frac.submobjects if x not in (*root_N, frac.eps, frac.rho)])
        self.play(
            reshape(group(*self.crossing.rt[1:]), self.estimate.T, time=0.9),
            reshape(self.crossing.rt[0], self.estimate.frac.rho, time=0.9),
            reshape(self.crossing.eq, self.estimate.eq, time=0.9),
            reshape(self.crossing.b, root_N, time=0.9),
            reshape(self.crossing.eps, self.estimate.frac.eps, time=0.9),
            show(rest, after=0.35, time=0.55),
            show(self.at_t_lin.dot, scale=0.5, after=0.5, time=0.4),
            draw(self.at_t_lin.drop, after=0.5, time=0.4),
            show(self.T_lin, after=0.5, time=0.4),
        )
        self.play(show(self.table, rise=6, time=0.45))

    def speaker_notes(self):
        self.notes(
            start="""
                [c1] The update with alpha = 1 is x(t + Δt) = tanh(W_in u(t) + W x(t)); on these pages t counts update
                steps (Δt = 1). Both copies follow it.
            """,
            linear="For small states we linearise it.",
            subtract="We subtract the two copies.",
            cancel="The input term cancels because both copies get the same u.",
            factor="The difference of the two copies evolves with W alone.",
            iterate="After t steps it is W^t times the initial difference.",
            envelope="""
                [c2] The size D(t) of the difference decays like rho^t D(0), with rho the spectral radius of W.
            """,
            worst_case="""
                Every state lies in [-1, 1], so each coordinate difference is at most 2 and D(0) <= 2 sqrt(N) = 20. The
                dashed envelope rho^t 2 sqrt(N) lies above the measured curve throughout.
            """,
            threshold="[c3] The time to reach the threshold eps follows from rho^T_lin 2 sqrt(N) = eps.",
            estimate="""
                This gives T_lin = ln(2 sqrt(N) / eps) / ln(1 / rho), which is 27.6 here against the measured T = 21. The
                table gives the estimate for the four tested spectral radii: 27.58, 66.44, 181.41 and 1901.81.
            """,
        )
        self.not_spoken("""
            Same reservoir and run as "Two copies of one reservoir" (rho=0.5, seed 0, T=21, measured D(0)=5.75).
            Envelope 2 sqrt(N) rho^t with 2 sqrt(N) = 20, N = 100 (bound: |δ_i(0)| <= 2 since
            states lie in [-1, 1]). Max of D(t)/envelope = 0.287, reached at t = 0, so the curve stays below the envelope
            at all t. T_lin values 27.58, 66.44, 181.41, 1901.81 are the thesis Table 2.1 linear-estimate column, thesis
            eq. upper_bound with D(0) bounded by 2 sqrt(N) (eps = 1e-7).
        """)


class Ensemble(Slide):
    title = "Synchronization (ρ < 1)"
    settings = "10⁴ reservoirs per ρ · N = 100 nodes"

    def objects(self):
        T_LIN = linear_estimates()  # by rho
        self.COLORS = [TEXT_COLORS[rho] for rho in T_LIN]

        self.graph = exceedance_graph(at=(250, 238), size=(780, 532))  # axes; one curve and one tick at T_lin per rho
        self.count = formula(r"\#\ \text{reservoirs with}\ \overline{T} \geq t")
        self.t_label = formula("t")
        self.curve_names = [formula(rf"\rho = {rho}") for rho in T_LIN]
        self.T_lin = formula(r"T_{\mathrm{lin}}")
        self.source = chaos_paper()

        # one row per rho, and the symbols of the key; first_row, axis_y: their y
        self.spread = spread_graph(left=1215, width=525, first_row=330, row_gap=110, axis_y=770, key_at=(1135, 258))
        self.key, self.bars = self.spread.key, self.spread.rows
        self.mean_T = formula(r"\overline{T}")
        self.row_names = [formula(rf"\rho = {rho}") for rho in T_LIN]
        self.row_values = [text(f"{x:.1f}") for x in T_LIN.values()]
        self.key_range, self.key_bulk, self.key_median = text("min – max"), text("1 – 99 %"), text("median")
        self.key_T_lin = formula(r"T_{\mathrm{lin}}")
        self.key_band, self.key_band_end = text("99 % –"), formula(r"T_{\mathrm{lin}}")

    def layout(self):
        look(
            self.count,
            size=26,
            color=TEXT,
            at=(self.graph.left - 110, (self.graph.top + self.graph.bottom) / 2),
            anchor="center",
        )
        self.count.rotate(np.pi / 2)
        look(
            self.t_label,
            size=26.4,
            color=TEXT,
            at=((self.graph.left + self.graph.right) / 2, self.graph.bottom + 52.4),
            anchor="top",
        )
        for name, color, x in zip(self.curve_names, self.COLORS, self.graph.tick_x):
            look(name, size=21, color=color, at=(x, self.graph.top - 14), anchor="bottom")
        look(self.T_lin, size=24, color=self.COLORS[-1], at=(self.graph.tick_x[-1] + 12, self.graph.y(40)))

        look(self.mean_T, size=26.4, color=TEXT, at=(self.spread.middle, self.spread.bottom + 52.4), anchor="top")
        for name, estimate, color, row in zip(self.row_names, self.row_values, self.COLORS, self.bars):
            look(name, size=22, color=color, at=(self.spread.left - 30, row.y), anchor="right")
            look(estimate, size=18, color=TICK, at=(row.tick_x, row.y - 26), anchor="bottom")

        look(self.key_range, self.key_bulk, self.key_median, self.key_band, size=19)
        look(self.key_T_lin, self.key_band_end, size=22, color=TEXT)
        right_of(self.key_range, self.key.thin, 10)
        right_of(self.key.thick, self.key_range, 28)
        right_of(self.key_bulk, self.key.thick, 10)
        right_of(self.key.median, self.key_bulk, 29)
        right_of(self.key_median, self.key.median, 9)
        right_of(self.key.tick, self.key_median, 32)
        right_of(self.key_T_lin, self.key.tick, 12)
        right_of(self.key.band, self.key_T_lin, 28)
        right_of(self.key_band, self.key.band, 10)
        right_of(self.key_band_end, self.key_band, 8)

    def script(self):
        self.start(seconds=1.0, autoplay=True)


        self.play(0.45, show(self.graph.axes, self.t_label, self.count, self.source))
        total = 1.215  # seconds, for all the curves
        curve = total / (3 * 0.45 + 1 + 0.5)  # each of the 4 starts 0.45 curve after the one before; its tick takes 0.5
        starts = [0.45 * curve * k for k in range(4)]
        self.play(
            *[draw(x, after=start, time=curve, steady=True) for x, start in zip(self.graph.curves, starts)],
            *[draw(x, after=start + curve, time=0.5 * curve) for x, start in zip(self.graph.ticks, starts)],
            *[show(x, after=start + curve, time=0.5 * curve) for x, start in zip(self.curve_names, starts)],
            show(self.T_lin, after=total - 0.18, time=0.18),
        )


        self.click("spread", seconds=0.8, autoplay=True)


        one_row = 1 / (1 + 3 * 0.15)  # each of the 4 starts 0.15 of this after the one before
        starts = [0.15 * one_row * k for k in range(4)]
        self.play(
            0.585,
            show(self.spread.axis, self.mean_T),
            show(
                self.key.thin,
                self.key_range,
                self.key.thick,
                self.key_bulk,
                self.key.median,
                self.key_median,
                self.key.tick,
                self.key_T_lin,
            ),
            show(self.key.band, self.key_band, self.key_band_end),
            *[
                show(name, row.median, row.tick, estimate, after=start, time=one_row)
                for name, row, estimate, start in zip(self.row_names, self.bars, self.row_values, starts)
            ],
            *[draw(row.thin, after=start, time=one_row) for row, start in zip(self.bars, starts)],
            *[draw(row.thick, after=start, time=one_row) for row, start in zip(self.bars, starts)],
            grow_from_left(*[row.band for row in self.bars], after=0.55),
        )

    def speaker_notes(self):
        self.notes(
            start="""
                [c1] Exceedance curves: for each rho, the number of the 10^4 reservoirs (N = 100, 200 links, logistic
                input) whose mean transient time T-bar, averaged over 100 initial conditions, is at least t. Dashed lines
                mark the linear estimate T_lin = ln(1e-7 / 2 sqrt(N)) / ln rho: 27.6, 66.4, 181.4 and 1901.8 steps for rho
                = 0.5, 0.75, 0.9, 0.99. Reservoirs above the line: 6, 4, 2 and 0 of 10^4, so the estimate covers at least
                99.94 % at every rho.
            """,
            spread="""
                [c2] Spread of T-bar per rho: thin line min to max, thick bar 1st to 99th percentile, dot median, grey
                tick T_lin. Medians are 20, 33, 46 and 55 steps; 99th percentiles are 25, 55, 120 and 251. Ensemble means
                (Table 2.1) are 21.0, 35.0, 49.6 and 64.9. At rho = 0.5 the estimate sits just below the slowest reservoir
                (29). At rho = 0.99 it sits above even the slowest reservoir (1630). The grey band runs from the 99th
                percentile to T_lin. It covers the extra steps the estimate prescribes beyond what 99 % of reservoirs
                need: about 3 steps at rho = 0.5, 11 at 0.75, 61 at 0.9 and about 1650 at 0.99, where the median reservoir
                needs 55.
            """,
        )
        self.not_spoken("""
            Curves: sections/part1_transients/data/ccdf_rho.csv (thesis Fig. 2.5 data, exceedance counts of the
            per-reservoir mean transient time over 10^4 reservoirs per rho). T_lin: thesis Table 2.1 linear-estimate
            column (sections/part1_transients/data/ccdf_rho_benchmarks.csv column table_value) = thesis eq. upper_bound
            with D(0) bounded by 2 sqrt(N) (|δ_i(0)| <= 2). The black markers drawn in thesis Fig. 2.5 use sqrt(2N/3)
            instead (26.28, 63.33, 172.91, 1812.67); the slides use the Table 2.1 values. Counts above T_lin are read from
            the CSV, where T-bar changes only at integer t (count with T-bar >= 28, 67, 182, 1902).
            Min/percentiles/median/max are reconstructed from the exceedance counts. The reconstructed means sit 1.00 below the Table 2.1
            means. Ensemble means are from thesis Table 2.1.
        """)


class Saturation(Slide):
    title = "Synchronization (ρ > 1)"

    def objects(self):
        # the linear estimate, and the full update of the two copies subtracted
        self.estimate = formula(D="D(t)", eq=r"\sim", rhs=r"\rho^{\,t}D(0)", diverges=r"\;\longrightarrow\;\infty")
        self.difference = formula(
            lhs=r"\vx_1(t)-\vx_2(t)",
            eq="=",
            tanh1=r"\tanh\!\big(",
            input1=r"\W_{\mathrm{in}}\,u(t)",
            past1=r"+\W\,\vx_1(t-\Delta t)\big)",
            minus="-",
            tanh2=r"\tanh\!\big(",
            input2=r"\W_{\mathrm{in}}\,u(t)",
            past2=r"+\W\,\vx_2(t-\Delta t)\big)",
        )

        # cartoon (illustrative)
        self.push = value(0)
        self.cartoon = saturation_cartoon(
            self.push, at=(1010, 830), scale=1, copies=(-0.45, 0.7)
        )  # corner of the axes; z of the dots
        self.tanh_z, self.z = formula(r"\tanh z"), formula("z")
        self.x1, self.x2 = formula("x_1"), formula("x_2")
        self.drive = formula(r"\W_{\mathrm{in}}\,u(t)")
        self.straight = text("linear")
        self.cartoon_labels = [self.tanh_z, self.z, self.x1, self.x2, self.drive]

        # one reservoir
        self.t = value(0)
        self.graph = synchronisation_graph(self.t, at=(1010, 215), size=(720, 380))  # axes
        self.distance = formula(r"\langle\lVert \vx_1(t)-\vx_2(t)\rVert\rangle")
        self.t_label, self.eps, self.rho = formula("t"), formula(r"\varepsilon"), formula(r"\rho = 1.1")
        self.linear_update, self.growth, self.zero = (
            text("linear update"),
            formula(r"\propto\rho^{\,t}"),
            formula("u = 0"),
        )
        self.scalings = [formula(v) for v in (r"\sigma_{\mathrm{in}} = 1", "0.75", "0.5", "0.25")]
        self.sigma_in = formula(r"\sigma_{\mathrm{in}}")
        self.T_measured, self.measured = formula("T"), text("measured")
        self.table = synchronisation_table(columns=(1250, 1500), heads_y=712, row_height=42, font_size=26)

        self.reference = source_line(
            "Manjunath & Jaeger, Echo state property linked to an input, Neural Comput. 25 (2013)"
        ).scale(0.84)

    def layout(self):
        look(self.estimate, size=48)
        look(self.difference, size=34)
        look(self.estimate.diverges, color=RED)
        place_line(self.estimate, 120, 540)
        place_line(self.difference, 120, 570)
        second_line = group(self.difference.minus, self.difference.tanh2, self.difference.input2, self.difference.past2)
        right_of(second_line, self.difference.eq, 14)
        second_line.shift(
            np.array([self.difference.tanh1.get_left()[0] - self.difference.tanh2.get_left()[0], -0.95, 0])
        )

        look(self.tanh_z, self.z, size=30, color=TEXT)
        look(self.tanh_z, at=(self.cartoon.left + 16, self.cartoon.top + 15))
        look(self.z, at=(self.cartoon.right + 10, self.cartoon.bottom))
        look(self.x1, self.x2, size=26, color=GREEN_DARK)
        look(self.drive, size=28)
        x, y = self.cartoon.arrow_middle
        look(self.drive, at=(x, y - 14), anchor="bottom")
        look(self.straight, size=24, color=SLATE, at=self.cartoon.line_end, anchor="left")
        self.cartoon.follow(self.x1, self.x2)

        look(self.distance, self.t_label, size=26, color=TEXT)
        look(self.distance, at=(self.graph.left - 60, self.graph.top - 12), anchor="bl")
        look(self.t_label, at=(self.graph.right + 16, self.graph.bottom))
        look(self.eps, size=30, color=MUTED, at=(self.graph.right + 12, self.graph.eps_y))
        look(self.rho, size=30, color=TEXT, at=(self.graph.right, self.graph.top - 6), anchor="br")
        look(self.linear_update, size=24, color=SLATE, at=(self.graph.linear_end.x + 16, self.graph.y(1.5e4)))
        look(self.growth, size=28, color=SLATE)
        right_of(self.growth, self.linear_update, 10)
        look(self.zero, size=28, color=ORANGE, at=(self.graph.right - 4, self.graph.zero_end.y - 14), anchor="br")
        for sigma, end, color in zip(self.scalings, self.graph.driven_ends, self.graph.colors):
            look(sigma, size=26, color=color, at=(end.x, self.graph.eps_y + 14), anchor="top")
        look(self.scalings[0], at=(self.graph.driven_ends[0].x + 8, self.graph.eps_y + 14), anchor="tr")

        look(self.sigma_in, self.T_measured, size=28, color=TEXT)
        look(self.measured, size=24)
        place_heads(self.table, self.sigma_in, (self.T_measured, self.measured))

        B.place(self.reference, 120, 962, "left")

    def script(self):
        # The linear estimate of the last slide; on the right tanh z with the two copies as dots, and the straight
        # line of the linear update.
        self.start(seconds=1.0, autoplay=True)


        self.play(
            0.8,
            show(self.estimate.D, self.estimate.eq, self.estimate.rhs),
            show(self.cartoon.axes, self.cartoon.levels, self.tanh_z, self.z, time=0.6),
            show(self.cartoon.tanh, self.cartoon.line, self.straight, after=0.2),
            show(self.cartoon.dots, self.x1, self.x2, self.cartoon.projections, after=0.4),
        )


        # Note beside the estimate: for rho > 1 it diverges.
        self.click("diverges", seconds=0.7, autoplay=True)


        self.play(show(self.estimate.diverges, time=0.5))


        # The estimate moves up, the straight line leaves, and the full difference is written, with both tanh.
        self.click("difference", seconds=1.0, autoplay=True)


        self.play(
            0.8,
            move(self.estimate, dy=-130, time=0.7),
            hide(self.cartoon.line, self.straight, time=0.5),
            show(self.difference, after=0.4),
        )


        # The input term W_in u(t) turns green in both tanh.
        self.click("input", seconds=1.2, autoplay=True)


        self.play(restyle(self.difference.input1, self.difference.input2, color=GREEN, time=0.6))


        # The input terms grow and push both dots into the flat part of tanh, where they come together.
        # self.click("push", seconds=1.0, autoplay=True)


        self.play(
            1.0,
            # the input terms grow and the rest of their line makes room; the dots move by 2.25 along z
            enlarge(self.difference.input1, 1.2, self.difference.past1),
            enlarge(self.difference.input2, 1.2, self.difference.past2),
            grow_arrow(self.cartoon.arrow, time=0.4),
            show(self.drive, time=0.4),
            run(self.push, 2.25),
        )


        # The cartoon is replaced by a real reservoir at rho > 1: distances for several input scalings are traced,
        # then labels and table of predicted and measured T.
        self.click("reservoir", seconds=1.0, autoplay=True)


        self.play(
            hide(*[m for m in self.cartoon.drawn if m is not self.cartoon.line], *self.cartoon_labels, time=0.4),
            show(self.graph.axes, self.distance, self.t_label, self.eps, self.rho, self.reference, after=0.4, time=0.3),
        )
        self.show_now(*self.graph.curves)
        self.play(run(self.t, 400, time=1.3, rate=linear))
        self.play(
            0.5,
            show(self.linear_update, self.growth, self.zero, *self.scalings),
            show(
                self.sigma_in,
                self.T_measured,
                self.measured,
                self.table.rule,
                self.table.rows,
            ),
        )

    def speaker_notes(self):
        self.notes(
            start="""
                The linear estimate of the last slide: the distance goes like ρ^t D(0). Right: tanh z with
                the two copies x_1 and x_2 as dots, and the line of the linear update.
            """,
            diverges="""
                Above ρ = 1 it diverges, so the linear estimate cannot explain the synchronisation.
            """,
            difference="""
                The full update of the two copies, subtracted; the input is inside both tanh. The line leaves.
            """,
            input="""
                The input term, the same in both.

                W_in u(t) pushes both copies into the flat part of tanh, where they come together. The
                synchronisation depends on the driving signal, because of the saturation of tanh.
            """,
            reservoir="""
                [c5] The cartoon leaves, the two formulas stay. On the right is one real reservoir at ρ = 1.1 (N = 100, 200 links, α = 1), driven by the Ulam map with input scaling σ_in (W_in = σ_in W̃_in, W̃_in
                ~ U(−1, 1)). The plot shows the mean over 20 initial states of ||x_1(t) - x_2(t)||, with the ε = 1e-7
                line. All curves are traced together, then the labels and the table appear: the dashed linear update grows
                like ρ^t, u = 0 stays flat at about 2.3 because tanh is bounded, and σ_in = 1, 0.75, 0.5 and 0.25 drop to
                ε, labelled where they cross it. Table columns σ_in, λ_cond, T predicted, T measured: σ_in = 1: -0.210,
                85, 76; σ_in = 0.75: -0.163, 110, 105; σ_in = 0.5: -0.103, 173, 172; σ_in = 0.25: -0.048, 369, 371.
                Footnote: T predicted = ln(ε/D_0)/λ_cond, D_0 = <D(0)> = 5.85, ε = 10^-7. Larger input scaling gives
                stronger saturation, a more negative λ_cond and a shorter T.
            """,
        )
        self.not_spoken("""
            Provenance:
            - From the thesis (transient chapter, 3_transient_analysis.tex): λ_cond = ln ρ for the linearised update;
            saturation can make λ_cond < 0 where the linear part would diverge; the input-scaling figure at ρ = 1.1
            (fig:distance_over_time_input_scaling: linear ∝ ρ^t, constant without input, faster convergence for larger
            input scaling, written a in Ch. 3).
            - Computed for the deck, not a thesis table: the λ_cond / predicted T / measured T table. λ_cond comes from
            tangent propagation d ← diag(1 - tanh^2 z(t)) W d along the driven orbit x_2 (x_2(0) = 0), renormalised every
            step and averaged over 400 steps, with a random unit d(0) (seed 0). The ε crossings 76/105/172/371 and the u =
            0 plateau of about 2.3 come from this page's own simulation: deck.synchronisation.reservoir(N=100,
            n_links=200, rho=1.1, seed=0); 20 initial states x_1(0) ~ U(-1,1)^N (seed 3) and x_2(0) = 0; ulam(400, seed=3)
            scaled by σ_in. This is the same simulation as transient_rho11_v2.simulate(). D_0 = <D(0)> = 5.85.
            - All curves and numbers: sections/part1_transients/data/p4_saturation.json.
            - Notation: thesis Ch. 3 writes the input scaling as a (input scaled into [-a, a]); the deck uses σ_in as in
            Ch. 6 and the Motivation slides; identical here because W̃_in ~ U(-1,1).
            - Notation: thesis Ch. 3 eq. leaky_update order (input term first) and t - Δt for one-step equations; Δt = 1
            (one update step) in Part 1.
        """)


class Tails(Slide):
    title = "Exceedance versus spectral radius"
    settings = "10⁴ reservoirs per ρ · N = 100 nodes"

    def objects(self):
        # by spectral radius, light to dark; the words of the light curves are a bit darker
        CURVE = {0.99: "#6CC5B4", 1.1: GREEN, 1.5: "#15675E", 2.5: "#062E29"}
        self.WORDS = {**CURVE, 0.99: "#3FA593", 1.1: "#22867A"}
        WIDTH = {0.99: 4.6, 1.1: 4.2, 1.5: 4.2, 2.5: 4.2}
        CONVERGED = {0.99: "100", 1.1: "99.85", 1.5: "93.65", 2.5: "68.41"}  # %, thesis Table 2.1

        self.chart = exceedance(CURVE, WIDTH, at=(330, 215), size=(820, 650))  # axes
        self.vertical = formula(r"\#\,\text{reservoirs with}\ \overline{T} \geq t")
        self.source = chaos_paper()
        self.labels = {rho: formula(rf"\rho = {rho}") for rho in CURVE}
        self.slowest = formula(r"\overline{T} = 1630")

        self.bars = share_bars(
            [float(x) for x in CONVERGED.values()], CURVE.values(), at=(1440, 450), row=80, w=250, h=30
        )
        self.bars_title = formula(r"\text{converged within}\ 10^{4}\ \text{steps}")
        self.names = [formula(rf"\rho = {rho}") for rho in CONVERGED]
        self.percents = [formula(rf"{x}\,\%") for x in CONVERGED.values()]

    def layout(self):
        x, y = self.chart.left_side
        look(self.vertical, size=24, color=TEXT, at=(x - 92, y), anchor="center")
        self.vertical.rotate(np.pi / 2)
        x, y = self.chart.crossing(0.99, count=12)
        look(self.labels[0.99], size=30, color=self.WORDS[0.99], at=(x - 26, y), anchor="right")
        for rho, count in ((1.1, 25), (1.5, 100), (2.5, 3000)):
            x, y = self.chart.crossing(rho, count)
            look(self.labels[rho], size=30, color=self.WORDS[rho], at=(x + 18, y - 12), anchor="bl")
        x, y = self.chart.slowest
        look(self.slowest, size=26, color=self.WORDS[0.99], at=(x - 42, y - 24), anchor="right")
        look(self.chart.ring, color=self.WORDS[0.99])

        look(self.bars_title, size=26, color=TEXT, at=(self.bars.left + 145, self.bars.ys[0] - 75), anchor="center")
        for name, percent, color, y in zip(self.names, self.percents, self.WORDS.values(), self.bars.ys):
            look(name, size=26, color=color, at=(self.bars.left - 18, y), anchor="right")
            look(percent, size=26, color=TEXT, at=(self.bars.right + 16, y))

    def script(self):
        self.start(seconds=1.0, autoplay=True)


        self.show_now(self.chart.axes, self.vertical, self.source, self.chart.cut_off, *self.chart.curves)
        # all curves are traced together, at the same t
        self.play(
            1.62,
            *[
                each_frame(c, f, rate=B.rate_functions.ease_in_out_sine)
                for c, f in zip(self.chart.curves, self.chart.sweeps)
            ],
        )
        self.play(0.45, show(*self.labels.values()), draw(self.chart.ring), show(self.slowest))


        self.click("converged", seconds=1.0, autoplay=True)


        self.play(
            1.08,
            show(self.bars_title, *self.names, time=0.45),
            show(self.bars.tracks, time=0.45),
            grow_from_left(*self.bars.fills, after=0.25),
            show(*self.percents, after=0.6),
        )

    def speaker_notes(self):
        self.notes(
            start="""
                [c1] Number of the 10^4 reservoirs (N = 100, 200 links, logistic input) whose mean transient time is at
                least t, for rho = 0.99, 1.1, 1.5 and 2.5; the dashed line is the 10^4-step cut-off. The ring marks the
                slowest reservoir at rho = 0.99: 1630 steps, while over 90 % of the same ensemble converge within 100
                steps.
            """,
            converged="""
                [c2] Share of the 10^4 reservoirs that converge within 10^4 steps (thesis Table 2.1): 100 % at rho = 0.99,
                99.85 % at 1.1, 93.65 % at 1.5 and 68.41 % at 2.5.
            """,
        )
        self.not_spoken("""
            Curves: sections/part1_transients/data/ccdf_rho.csv (thesis Fig. 2.5, fig:exceedances_sr), drawn as published
            for count >= 1, x from 10 to 1.6e4. Ring at the last point of the rho = 0.99 curve (t = 1630, count 1); 0.99
            curve count at t = 100 is 582 (94.2 % below 100 steps; thesis text says 90 %). Bars: thesis Table 2.1
            (tab:table1). The CSV start counts for rho = 1.5 and 2.5 (9678, 7607) do not match Table 2.1 (9365, 6841);
            this is inside the thesis.
        """)


class ZeroInput(Slide):
    title = "Zero input"

    def objects(self):
        X, TANH, W, X_BEFORE, CLOSE = r"\vx(t)", r"\tanh\!\big(", r"\W\,", r"\vx(t-\Delta t)", r"\big)"
        self.update = formula(
            x=X, eq="=", tanh=TANH, W_in=r"\W_{\mathrm{in}}\,", u="u(t)", plus="+", W=W, x_before=X_BEFORE, close=CLOSE
        )
        self.zero = formula(x=X, eq="=", tanh=TANH, W=W, x_before=X_BEFORE, close=CLOSE)
        self.header = formula(x=X, eq="=", tanh=TANH, W=W, x_before=X_BEFORE, close=CLOSE)
        self.rho, self.rho_zero, self.rho_header = [formula(rho=r"\rho", eq="=", value="1.5") for _ in range(3)]
        self.no_input = formula("u(t)=0")
        self.input_term = [self.update.W_in, self.update.u, self.update.plus]
        # illustrative; the axes of the crosses, and the two time series (left, middle); also on the next slide
        self.activity = cycle_activity(
            at=(240, 320), size=(760, 520), traces_at=((1180, 440), (1180, 742)), traces_width=600, traces_unit=92
        )

    def layout(self):
        look(self.update, self.zero, size=60)
        centre_line(self.update, 960, 520)
        centre_line(self.zero, 960, 520)
        look(self.header, size=38, at=(130, 212))
        look(self.rho, self.rho_zero, size=40, color=MUTED)
        look(self.rho_header, size=28, color=MUTED)
        right_of(self.rho, self.update, 56, y_of=self.update.eq, on=self.rho.eq)
        right_of(self.rho_zero, self.zero, 56, y_of=self.zero.eq, on=self.rho_zero.eq)
        right_of(self.rho_header, self.header, 36, y_of=self.header.eq, on=self.rho_header.eq)
        look(self.no_input, size=44, color=GREEN, at=(960, 640), anchor="center")

    def script(self):
        self.start(seconds=1.5, autoplay=False)


        self.show_now(self.update, self.rho)
        self.play(show(self.no_input, rise=10), restyle(self.update.u, color=GREEN))
        self.pause(0.6)
        self.play(
            1.0,
            shrink_away(*self.input_term, scale=0.6, time=0.4),
            *[reshape(getattr(self.update, piece), getattr(self.zero, piece)) for piece in self.zero.names],
            reshape(self.rho, self.rho_zero),
        )


        self.click("activity", seconds=1.8, autoplay=True)


        self.play(
            0.54,
            reshape(self.zero, self.header),
            reshape(self.rho_zero, self.rho_header),
            hide(self.no_input),
            show(self.activity.axes),
        )
        one_column = 0.3521  # the time one column takes to fade in, 1 / (1 + 0.08 * 23) for 24 columns
        self.play(
            0.9,
            show_one_by_one(self.activity.columns, lag=0.08),
            show(self.activity.examples, after=0.45, time=one_column),
        )

    def speaker_notes(self):
        self.notes(
            start="""
                [c1] The state update x(t) = tanh(W_in u(t) + W x(t - Δt)), at spectral radius ρ = 1.5 (the zero-input
                setting of the thesis). The input is set to zero, u(t) = 0, and the input term W_in u(t) drops out,
                leaving x(t) = tanh(W x(t - Δt)): the reservoir evolves on its own.
            """,
            activity="""
                [c2] The equation and ρ = 1.5 move to the header. The activity of the zero-input reservoir, drawn as in
                the thesis: node index i on the horizontal axis, and every value x_i(t) a node takes over a long window as
                a small cross in its column. Many columns spread between -1 and 1: those nodes keep oscillating. The
                others collapse to a single cross at 0: they are exactly zero. On the right, two example nodes i and j
                (their columns are marked) as time series: both oscillate quasi-periodically, with a beating envelope, and
                never settle.
            """,
        )
        self.not_spoken("""
            Illustrative, hand-made network (24 nodes: 7 core on one directed cycle, 10 driven, 7 quiescent) and synthetic
            activity, not data. Core node c_k: tanh(1.0 [sin(w1 (t-k)) + 0.9 sin(w2 (t-k) + 0.9)]) with w1 = 2 pi / 7.3
            and w2 = w1 (1 + 1/(4 phi)) (two incommensurate frequencies, beat about 47 steps); driven node: first-order
            low-pass of its parent's activity one step earlier, through tanh with a per-node gain; quiescent nodes exactly
            0. A deterministic tanh map with a single cycle would settle on a period equal to the cycle length, so the
            synthetic form was chosen to give the quasi-periodic look of the thesis figure. Example i is a core node, j
            the driven node just below the ring that is also fed by the quiescent chain. Cross plot: 60 integer-step
            samples per node. Definitions in slides/drawings/cycle_activity.py. The label ρ =
            1.5 names the thesis zero-input setting; the drawing itself is illustrative and not computed at ρ = 1.5.
        """)


class Cycles(Slide):
    title = "Topology of the reservoir"

    def objects(self):
        self.COLOR = {"core": CORE, "driven": DRIVEN, "quiescent": QUIESCENT}
        self.WORDS = {**self.COLOR, "quiescent": QUIESCENT_TEXT}

        self.network = cycle_network(at=(975, 628), scale=1.42)  # middle of the ring; illustrative
        # the one of the slide before, in the same place
        self.activity = cycle_activity(
            at=(240, 320), size=(760, 520), traces_at=((1180, 440), (1180, 742)), traces_width=600, traces_unit=92
        )
        self.names = {role: text(role) for role in self.COLOR}
        self.definitions = {
            "core": text("on a directed cycle"),
            "driven": text("downstream of a cycle"),
            "quiescent": text("no cycle upstream"),
        }
        self.key = {role: key_entry(self.names[role], self.definitions[role], self.COLOR[role]) for role in self.COLOR}

    def layout(self):
        for role in self.COLOR:
            look(self.names[role], size=30, color=self.WORDS[role])
            look(self.definitions[role], size=25, color=MUTED)
        place_key(*self.key.values(), at=(130, 212), gap=37)

    def script(self):
        self.start(seconds=0.8, autoplay=True)


        self.pause(0.135)
        self.play(0.45, show(self.network.all))


        self.click("roles", seconds=1.2, autoplay=True)


        self.play(
            0.405,
            restyle(self.network.nodes["core"], color=CORE),
            recolor(self.network.edges["core"], color=CORE),
            show(self.key["core"]),
        )
        self.pause(0.1125)
        self.play(
            0.405,
            restyle(self.network.nodes["driven"], color=DRIVEN),
            recolor(self.network.edges["driven"], color=DRIVEN),
            show(self.key["driven"]),
        )
        self.pause(0.1125)
        self.play(
            0.405,
            restyle(self.network.nodes["quiescent"], color=QUIESCENT),
            recolor(self.network.edges["quiescent"], color=QUIESCENT),
            show(self.key["quiescent"]),
        )


        self.click("activity", seconds=1.2, autoplay=True)


        self.play(0.45, hide(self.network.all), show(self.activity.all))
        self.pause(0.09)
        self.play(
            0.81,
            recolor_one_by_one([self.activity.by_role[role] for role in self.COLOR], self.COLOR.values(), lag=0.35),
        )

    def speaker_notes(self):
        self.notes(
            start="""
                [c1] The graph of W: an arrow from node j to node i whenever W_ij is nonzero, the direction the signal
                flows (said, not written on the slide). There is one directed cycle, drawn as the ring. Short chains leave
                the ring outwards. On the left, a small tree feeds into the ring, and a short chain feeds a node below it.
                No node is isolated.
            """,
            roles="""
                [c2] The roles, one class at a time. Core (green) are nodes on a directed cycle: the ring. Driven (blue)
                are nodes downstream of a cycle: the chains leaving the ring. Quiescent (grey) are nodes with no cycle
                upstream: the tree and the chain on the left. They are connected and even feed the ring, but nothing feeds
                back into them, so any activity they start with dies out after a few steps.
            """,
            activity="""
                [c3] The activity from the previous slide returns, in the same place, and is coloured by role. Every
                oscillating column is green or blue, every flat column is grey; example i is a core node, example j a
                driven node. In the thesis this correspondence between the active nodes and the core and driven nodes is
                exact.
            """,
        )
        self.not_spoken("""
            Same illustrative hand-made network as on "Zero input": 24 nodes, 24 links; 7 core (one cycle), 10 driven (chains of
            lengths 1-2 and one chain that forks into two tips), 7 quiescent (a tree of 5 feeding the ring and a chain of
            2 feeding a driven node). Roles checked with classify in sections/part1_transients/figures/graph.py; drawing
            checked for 0 crossings and clearance. The activity is synthetic (see "Zero input"), so the match between colours
            and oscillation holds by construction here; the thesis result is from the real networks.
        """)


class Dendrocycle(Slide):
    title = "Core or driven"

    def objects(self):
        # middles of the three layouts: scattered; the ring and the block of quiescent nodes; rewired
        self.graph = dendrocycle_graph(
            scattered_at=(960, 520),
            scattered_scale=1.4,
            ring_at=(735, 515),
            block_at=(1500, 525),
            rewired_at=(960, 515),
        )
        self.bar, self.bar_after = class_bars(at=(560, 900), width=800, height=28)
        self.c, self.d, self.rest = formula("c"), formula("d"), formula("1-c-d")
        self.limit = formula(r"c+d\to 1")

    def layout(self):
        for symbol, color, x in zip((self.c, self.d, self.rest), (CORE, DRIVEN, QUIESCENT_TEXT), self.bar.middles):
            look(symbol, size=34, color=color, at=(x, self.bar.y + 48), anchor="bottom")
        look(self.limit, size=36, color=TEXT, at=(self.bar.right + 34, self.bar.y))

    def script(self):
        self.start(seconds=1.5, autoplay=False)


        self.show_now(self.graph.blob, self.graph.edges, self.graph.nodes)
        self.pause(0.18)
        # the nodes go to their places in the dendrocycle and the edges follow them
        self.play(
            0.9,
            hide(self.graph.blob),
            *[into(node, place) for node, place in self.graph.to_dendrocycle],
            each_frame(self.graph.edges, self.graph.follow),
        )
        self.play(
            0.585,
            grow_from_left(self.bar.segments),
            show(self.c, self.d, self.rest),
            draw(self.graph.block),
        )


        self.click("rewired", seconds=1.5, autoplay=True)


        self.play(
            0.72,
            hide(self.graph.block, self.graph.gone),
            *[into(node, place) for node, place in self.graph.to_rewired],
            each_frame(self.graph.stay, self.graph.follow),
        )
        # the quiescent nodes shrink out of the block and grow in at their new places
        self.play(
            0.675,
            shrink_away(*self.graph.leave, scale=0.4),
            grow_from_centre(*self.graph.arrive),
            *[into(before, after) for before, after in zip(self.bar.segments, self.bar_after.segments)],
            move(self.c, dx=self.bar_after.middles[0] - self.bar.middles[0]),
            move(self.d, dx=self.bar_after.middles[1] - self.bar.middles[1]),
            hide(self.rest),
        )
        # the ring edges that were cut end at the inserted nodes, and the new edges appear
        self.play(
            0.495,
            *[reshape(whole, shorter) for whole, shorter in self.graph.cut],
            show(self.graph.new_edges),
            show(self.limit),
        )

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] The clip opens on a generic-looking 39-node reservoir graph inside the Motivation blob. Each node is
                coloured by its graph class: core is green, driven is blue, quiescent is grey. Each edge takes the colour
                of its tail node. The same graph, with the same edges, is then rearranged into the dendrocycle layout. The
                10 core nodes form a directed ring. Eight dendrites of lengths 3, 1, 4, 2, 3, 1, 5 and 2 nodes leave the
                ring radially, each with a small angular offset, and their arrows point away from the ring. The 8
                quiescent nodes are boxed as a small DAG on the right. A segmented bar fills in below with c (core
                fraction) = 10/39, d (driven fraction) = 21/39 and 1-c-d (quiescent fraction) = 8/39; the slide shows only
                the symbols c, d and 1-c-d, no numbers. Classes are the ones from classify in
                sections/part1_transients/figures/graph.py on the drawn edge list. Convention: arrow j -> i iff W_ij != 0.
            """,
            rewired="""
                [c1] The quiescent block is rewired into the cycle structure. First the ring and dendrites spread to their
                final places, and the box outline and the DAG edges fade. Then the grey nodes leave the block and reappear
                at their new places. Three are inserted into ring gaps and become core, so the ring now has 13 nodes. Four
                extend dendrite tips and one starts a new one-node dendrite; these become driven. The grey segment of the
                bar shrinks to zero. Finally the broken ring edges shorten onto the inserted nodes, the new edges appear,
                and the label c + d -> 1 appears next to the bar. The final state has c = 13/39, d = 26/39 and 1 - c - d =
                0. No numbers are shown on the slide.
            """,
        )
        self.not_spoken("""
            Everything shown is an illustrative schematic and does not come from any experiment; there are no data. The
            node classes are computed with classify in sections/part1_transients/figures/graph.py on the drawn edge list,
            and the edge convention is arrow j -> i iff W_ij != 0. The bar fractions are exact counts on this drawing:
            10/21/8 of 39 before the rewiring and 13/26/0 of 39 after it. They do not appear on the slide.
        """)


class CdPlane(Slide):
    title = "Forecast window and (c, d)"
    settings = "Lorenz · dendrocycle N = 400, ρ = 0.9, leak rate α = 1 · 20 reservoirs × 20 trajectories per cell"

    def objects(self):
        LEFT, self.TO_THE_LEFT = 610, -395  # where the heat map is at first, and how far it moves
        self.plane = cd_map(left=LEFT)
        self.c = axis_label("core fraction", "c")
        self.d = axis_label("dendritic fraction", "d", upright=True)
        self.vpt = axis_label("forercast horizon", r"(\lambda t)", symbol_size=26.4, upright=True)
        self.diagonal = formula("c+d=1")
        self.best_vpt = formula(rf"{self.plane.best_vpt:.1f}\,\lambda t")
        self.best_at = formula(rf"c={self.plane.best_c:.2f},\ d={self.plane.best_d:.2f}")
        self.best_label = group(self.best_vpt, self.best_at)
        self.heat_map = group(
            self.plane.ticks,
            self.c,
            self.d,
            self.plane.color_bar,
            self.vpt,
            self.plane.cells,
            self.plane.diagonal,
            self.diagonal,
            self.plane.best_box,
            self.plane.lead,
            self.best_label,
        )
        self.references = source_line(
            "A. Rodan & P. Tiňo, IEEE Trans. Neural Netw. 22, 131 (2011)  ·  F. Martinuzzi, Chaos 35, 091108 (2025)"
        )

        self.moving_cells = cd_map(left=LEFT + self.TO_THE_LEFT).cells.set_z_index(
            1.5
        )  # they become the dots of the profile
        self.profile = cd_profile()
        self.c_plus_d = formula("c+d")
        self.profile_vpt = axis_label("mean VPT", r"(\lambda t)", symbol_size=26.4)
        self.at_corner = formula(rf"c=d=0:\ {self.profile.vpt_corner:.1f}\,\lambda t")
        self.at_diagonal = formula(rf"c+d=1:\ {self.profile.vpt_diagonal:.1f}\,\lambda t")

    def layout(self):
        look(self.c, at=self.plane.label_at.c, anchor="top")
        look(self.d, at=self.plane.label_at.d, anchor="right")
        look(self.vpt, at=self.plane.label_at.vpt)
        look(self.diagonal, size=28)
        self.diagonal.rotate(-np.pi / 4)
        look(self.diagonal, at=self.plane.label_at.diagonal, anchor="center")
        look(self.best_vpt, size=32)
        look(self.best_at, size=24, color=TEXT)
        stack(self.best_vpt, self.best_at, gap=10)
        look(self.best_label, at=self.plane.label_at.best, anchor="tl")

        look(self.c_plus_d, size=27.5, color=TEXT, at=(1470, 904.2), anchor="top")
        look(self.profile_vpt, at=(1156, 203), anchor="bottom")
        look(self.at_corner, size=26, color=TEXT, at=self.profile.px(0.05, self.profile.vpt_corner))
        look(self.at_diagonal, size=26, color=TEXT, at=self.profile.px(0.97, 6.56), anchor="right")

    def script(self):
        self.start(seconds=1.6, autoplay=False)


        self.play(0.405, show(self.plane.ticks, self.c, self.d), show(self.plane.color_bar, self.vpt))
        self.play(0.81, show_one_by_one(self.plane.cells, lag=0.012, scale=0.5, rate=smooth))
        self.play(
            0.54,
            draw(self.plane.diagonal),
            show(self.diagonal),
            draw(self.plane.best_box),
            draw(self.plane.lead),
            show(self.best_label),
        )


        self.click("sum", seconds=2.0, autoplay=True)


        self.play(0.72, move(self.heat_map, dx=self.TO_THE_LEFT))
        self.play(0.315, show(self.profile.axes, self.c_plus_d, self.profile_vpt), show(self.profile.band))
        self.play(
            0.72,
            *[reshape(cell, dot) for cell, dot in zip(self.moving_cells, self.profile.dots)],
            show(self.references),
        )
        self.play(
            0.495,
            draw(self.profile.mean),
            show_one_by_one(self.profile.mean_dots, lag=0.05, scale=0.5, rate=smooth),
            show(self.at_corner),
            show(self.at_diagonal),
        )

    def speaker_notes(self):
        self.notes(
            start="""
                [c1] Thesis Fig. 2.12: mean valid prediction time on Lorenz for dendrocycle reservoirs (N = 400, rho =
                0.9, alpha = 1) over the 20 x 20 grid of core fraction c and dendritic fraction d with c + d <= 1, 20
                reservoirs x 20 trajectories per cell. Worst cell is the corner c = d = 0 (3.3 lambda t), best cell c =
                0.37, d = 0.63 (6.4 lambda t), on the diagonal c + d = 1.
            """,
            sum="""
                [c2] The same 210 cells plotted against c + d: the mean VPT rises from 3.3 lambda t at c = d = 0 to 6.1
                lambda t on the diagonal c + d = 1 (no quiescent nodes); cells with c + d < 0.5 average 4.5 lambda t.
            """,
        )
        self.not_spoken("""
            Values read back from the thesis figure Document/fig/Transient/ring_degradation.pdf (thesis Fig. 2.12,
            fig:forecast_heatmap), stored in sections/part1_transients/data/cd_heatmap.csv (210 cells) and
            sections/part1_transients/data/cd_thesis_numbers.json (best 6.372 at c = 0.368, d = 0.632; corner 3.254;
            diagonal mean 6.099; c + d < 0.5 mean 4.525). Colour scale viridis with the thesis colour-bar limits
            3.2425..6.3745. Profile: one dot per cell at (c + d, VPT) with seeded x jitter +-0.012, band = min..max per c
            + d, line = mean per anti-diagonal. References: A. Rodan and P. Tiňo, Minimum complexity echo state
            network, doi 10.1109/TNN.2010.2089641; F. Martinuzzi, Minimal deterministic echo state networks outperform
            random reservoirs in learning chaotic dynamics, doi 10.1063/5.0288751 (checked against Crossref).
        """)


class Part1Results(Slide):
    title = "Part 1: results"

    def objects(self):
        self.washout_card = card(
            "1 · Washout below ρ = 1",
            "The linear estimate ln(ε / 2√N) / ln ρ covers the transient of ≥ 99.9 % of 10⁴ reservoirs per ρ.",
        )
        self.above_card = card(
            "2 · Near and above ρ = 1",
            "Identical hyperparameters, heavy-tailed transients; above 1 only saturation under the input synchronizes. The draw of W decides: check each reservoir by D(t).",
        )
        self.zero_input_card = card(
            "3 · Zero input: the cycles of W",
            "Nodes on cycles keep oscillating, nodes they feed inherit it, nodes with no cycle upstream reach exactly 0. Hypothesis: every neuron on a cycle or fed by one, c + d → 1.",
        )
        self.published = label("Published as")
        self.paper = label(
            "D. Estevez-Moya, M. Chai, E. A. Madrigal Solis, E. Estevez-Rams, H. Kantz, "
            "Transient times and cycle-rich topology in reservoir computing, Chaos 36, 043104 (2026)"
        )
        self.profile = image("F_summary_cd_profile.png")  # the (c, d) plane of the thesis, collapsed onto c + d

    def layout(self):
        look(self.washout_card, at=(100, 250))
        look(self.above_card, at=(690, 250))
        look(self.zero_input_card, at=(1280, 250))
        look(self.published, at=(100, 905), w=1720, size=20, color=CAPTION)
        look(self.paper, at=(100, 935), w=1720, size=21)
        width = 365 * 1470 / 1530  # for a height of 365 px: the picture has 1470 x 1530
        look(self.profile, at=((1920 - width) / 2, 520), w=width)

    def script(self):
        self.start()


        self.add(self.washout_card, self.published, self.paper)


        self.click("above")


        self.add(self.above_card)


        self.click("zero_input")


        self.add(self.zero_input_card, self.profile)

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] Three results. Below ρ = 1 the linearised dynamics give a washout estimate, T_lin = ln(ε/2√N)/ln ρ,
                that covers the transient of at least 99.94 % of the 10⁴ reservoirs at every ρ; it is tight at small ρ and
                conservative near 1, so the washout can be fixed before training. Near and above ρ = 1, reservoirs with
                identical hyperparameters have heavy-tailed transients and above 1 only saturation under the input
                synchronises them, so the particular draw of W decides and each reservoir has to be checked. Under zero
                input the cycle structure of W decides which neurons stay active: nodes on cycles keep oscillating, nodes
                they feed inherit it, nodes with no cycle upstream reach exactly zero. The hypothesis I take forward:
                every neuron should sit on a cycle or be fed by one, c + d → 1. The (c, d) profile under result 3 is the
                one I come back to in the last part. These results are published in Chaos.
            """,
        )
        self.bridge("Part two: the sampling step.", on="start")
        self.not_spoken(
            """
            Citation: D. Estevez-Moya, M. Chai, E. A. Madrigal Solis, E. Estevez-Rams, H. Kantz, Transient times and
            cycle-rich topology in reservoir computing, Chaos 36, 043104 (2026). doi 10.1063/5.0302415 (checked against
            Crossref).
        """,
            on="start",
        )
