"""Part 3: forecast evaluation."""

from deck.stage import *
from deck.statics import *
from slides.drawings.efh_running import cruise
from slides.drawings.error_gradient import error_gradient
from slides.drawings.error_profiles import error_profiles
from slides.drawings.forecast_pair import forecast_pair
from slides.drawings.fraction import around_bar, fraction_bar
from slides.drawings.gate_graph import gate_graph
from slides.drawings.gate_limit import GateLimit
from slides.drawings.pill import pill
from slides.drawings.placing import same_bottom_left, stand_on, start_under
from slides.drawings.reference_panels import ReferencePanels
from slides.drawings.ridge_sweep import ridge_sweep
from slides.drawings.verbs import grow_from_centre, grow_from_left
from slides.style import *

section("part3")


class Part3Divider(Divider):
    number = "03"
    title = "Evaluating chaotic forecasts"
    question = "How long does a forecast stay **useful**?"

    def speaker_notes(self):
        self.notes(
            "Part three: how we score a forecast.",
        )


class Scoring(Slide):
    title = "Measuring a forecast"

    def objects(self):
        self.ROWS = 906, 954  # heights of the VPT brackets
        # at: top left corner of the x panel; gap: from it to the error panel; label_time: where e^(1), e^(2) are written
        self.graph = forecast_pair(
            RED,
            RED_LIGHT,
            curve_color2=RED_PALE,
            rows=self.ROWS,
            at=(960, 238),
            width=820,
            x_height=160,
            gap=64,
            error_height=320,
            label_time=8.6,
        )
        self.first, self.second = self.graph.first, self.graph.second

        self.error = formula(
            e="e_t", eq="=", norm=r"\big\|", forecast=r"\hat{\vy}_t", minus="-", truth=r"\vy_t", norm_end=r"\big\|"
        )
        self.standardised = text("standardized coordinates")
        self.rmse = formula(
            lhs=r"\mathrm{RMSE}_T",
            eq="=",
            open=r"\Bigg(",
            mean=r"\frac{1}{T}",
            sum=r"\sum_{t=1}^{T}",
            e="e_t^{2}",
            close=r"\Bigg)^{1/2}",
        )
        self.rmse1 = formula(lhs=r"\mathrm{RMSE}_1", eq="=", number=f"{self.first.rmse:.3f}")
        self.rmse2 = formula(lhs=r"\mathrm{RMSE}_2", eq="=", number=f"{self.second.rmse:.3f}")

        self.vpt = formula(
            lhs=r"\mathrm{VPT}", eq=r"\;=", min=r"\min\{\,t:\,", e="e_t", cmp=">", tau=r"\tau", end=r"\,\}"
        )
        self.vpt_pill = pill(self.vpt.lhs, SLATE)
        self.whole = formula(lhs=r"\mathrm{VPT}", elem=r"\in", numbers=r"\{\,1,\ 2,\ 3,\ \dots\}")
        self.not_smooth = text("not smooth")
        self.num = formula(d=r"\partial\,", vpt=r"\mathrm{VPT}")
        self.den = formula(r"\partial\theta")
        self.bar = fraction_bar(self.num, self.den, SLATE)
        self.is_zero = formula(eq="=", zero="0")
        self.LAG = 0.05625  # seconds between the pieces of the fraction
        self.almost_everywhere, self.not_derivable = text("almost everywhere"), text("not derivable")

        # on the graph
        self.time_axis, self.e_axis, self.x_axis = formula(r"\lambda_{\max} t"), formula("e_t"), formula("x")
        self.e1, self.e2, self.tau = formula(r"e^{(1)}_t"), formula(r"e^{(2)}_t"), formula(r"\tau")
        self.name1, self.name2 = formula(r"\mathrm{VPT}_1"), formula(r"\mathrm{VPT}_2")
        self.vpt1, self.vpt2 = formula(f"{self.first.vpt:.2f}"), formula(f"{self.second.vpt:.2f}")

    def layout(self):
        look(self.error, at=(120, 230))
        look(self.rmse, at=(120, 380))
        look(self.rmse1, at=(120, 520))
        look(self.rmse1.lhs, color=RED)
        look(self.rmse2.lhs, color=RED_LIGHT)
        right_of(self.rmse2, self.rmse1, 68.949566, y_of=self.rmse1.eq, on=self.rmse2.eq)
        look(self.standardised, color=MUTED)
        right_of(self.standardised, self.error, 60, y_of=self.error.eq)

        look(self.vpt, at=(120, 650))
        look(self.whole, at=(120, 778))
        look(self.vpt.lhs, self.whole.lhs, self.num, self.den, color=SLATE)
        self.vpt_pill.move_to(self.vpt.lhs)
        look(self.bar, at=(120, 905))
        around_bar(self.num, self.den, self.bar)
        right_of(self.is_zero, self.bar, 14, on=self.is_zero.eq)
        look(self.almost_everywhere, color=MUTED)
        right_of(self.almost_everywhere, self.is_zero, 40, y_of=self.bar)
        look(self.not_smooth, self.not_derivable, color=RED)
        right_of(self.not_smooth, self.almost_everywhere, 60, y_of=self.whole)
        right_of(self.not_derivable, self.almost_everywhere, 60, y_of=self.bar)

        look(self.time_axis, size=26, color=TEXT, at=self.graph.time_at, anchor="top")
        look(self.e_axis, size=28, color=TEXT, at=self.graph.error_at, anchor="bottom")
        look(self.x_axis, size=28, color=TEXT, at=self.graph.x_at, anchor="bottom")
        look(self.e1, size=28, color=RED, at=self.first.label_at, anchor="top")
        look(self.e2, size=28, color=RED_LIGHT, at=self.second.label_at, anchor="bottom")
        look(self.tau, size=30, color=TEXT, at=(self.graph.right + 12, self.graph.tau_y))
        look(self.name1, size=28, color=SLATE, at=(self.graph.left - 22, self.ROWS[0]), anchor="right")
        look(self.name2, size=28, color=SLATE, at=(self.graph.left - 22, self.ROWS[1]), anchor="right")
        look(self.vpt1, self.vpt2, size=28, color=TEXT)
        right_of(self.vpt1, self.first.bracket, 16)
        right_of(self.vpt2, self.second.bracket, 16)

        # VPT travels down from line to line: these copies move, the originals stay
        self.vpt_copy, self.whole_copy = (f.lhs.copy().set_opacity(0) for f in (self.vpt, self.whole))

    def script(self):
        # Truth, forecast and error e_t are traced; the RMSE is defined and its value for forecast 1 is written.
        self.start(seconds=3.0, autoplay=False)


        # 1. The empty graph and the formula of the error.
        self.play(
            show(self.graph.axes, self.time_axis, self.e_axis, self.x_axis, self.graph.key, time=0.45),  # axes, their names and the key
            show(self.error, rise=6, time=0.45),  # the formula of e_t
            show(self.standardised, after=0.1, time=0.3),  # 'standardised coordinates'
        )
        # 2. The curves are traced.
        self.play(
            *[
                draw(curve, time=1.0, steady=True)  # truth and forecast (top panel) and error (bottom panel)
                for curve in (self.graph.truth, self.graph.forecast, self.first.error)
            ],
            show(self.e1, rise=5, after=0.8, time=0.3),  # the label e^(1) on the error curve
        )
        # 3. The RMSE.
        self.play(0.5, morph(self.error, self.rmse, keep=True))  # from e_t comes the definition of the RMSE (lasts the number in front)
        self.play(0.5, morph(self.rmse, self.rmse1, keep=True))  # from it, the value RMSE_1 (lasts the number in front)


        # The error of a second forecast, with almost the same RMSE.
        self.click("second_forecast", seconds=0.8, autoplay=True)


        self.play(
            morph(self.rmse, self.rmse2, keep=True, time=0.585),  # the value RMSE_2
            show(self.second.error, time=0.45),  # the error curve of forecast 2
            show(self.e2, rise=-5, time=0.45),  # the label e^(2) on it
        )


        # VPT = first t with e_t > tau: the tau line, then for each forecast the crossing, its drop line, bracket and
        # value.
        self.click("vpt", seconds=2.6, autoplay=True)


        # 1. The definition and the tau line.
        self.play(0.585, morph(self.error, self.vpt, keep=True), show(self.vpt_pill))  # from e_t comes the definition of the VPT (lasts the number in front)
        self.play(draw(self.graph.tau_line, time=0.45), show(self.tau, time=0.315))  # the line tau and its label

        # 2. Once for forecast 2 and once for forecast 1, so every time below is spent twice.
        for forecast, name, number in ((self.second, self.name2, self.vpt2), (self.first, self.name1, self.vpt1)):
            self.play(
                show(forecast.dot, scale=0.4, time=0.135),  # dot where e_t crosses tau
                draw(forecast.drop, after=0.135, time=0.18),  # dashed line down from it
                grow_from_left(forecast.bracket, after=0.315, time=0.405),  # bracket from 0 to the VPT
                show(name, after=0.315, time=0.405),  # VPT_1 or VPT_2, left of the bracket
                show(number, after=0.72, time=0.135),  # its value, right of the bracket
            )


        # VPT is a whole number, so it is not smooth; its derivative with respect to the parameters is zero almost
        # everywhere and not defined at the jumps.
        self.click("derivative", seconds=1.6, autoplay=True)


        # 1. VPT is a whole number. The first number is the length of this line, the times inside are fractions of it.
        self.play(
            0.72,
            reshape(self.vpt_copy, self.whole.lhs, time=0.45),  # VPT travels down from its definition
            show(self.whole.elem, shift=(8, 0), after=0.45, time=0.44),  # 'in' (element of)
            show(self.whole.numbers, shift=(8, 0), after=0.56),  # the set {1, 2, 3, ...}
            show(self.not_smooth, after=0.6875),  # 'not smooth'
        )
        self.pause(0.135)  # pause between the two lines
        # 2. Its derivative (these times are in seconds; LAG, in objects, is the delay from one piece to the next).
        self.play(
            reshape(self.whole_copy, self.num.vpt, time=0.315),  # VPT travels down into the derivative
            show(self.num.d, shift=(8, 0), after=0.315, time=0.225),  # the d of the numerator
            grow_from_centre(self.bar, after=0.315 + self.LAG, time=0.225),  # the fraction bar
            show(self.den, rise=6, after=0.315 + 2 * self.LAG, time=0.225),  # the denominator
            show(self.is_zero, shift=(8, 0), after=0.315 + 3 * self.LAG, time=0.225),  # = 0
            show(self.almost_everywhere, shift=(8, 0), after=0.315 + 4 * self.LAG, time=0.225),  # 'almost everywhere'
            show(self.not_derivable, after=0.315 + 4 * self.LAG, time=0.27),  # 'not derivable'
        )

    def speaker_notes(self):
        self.notes(
            start="""
                The forecast error e_t is the distance between forecast and truth at each step; fixing a window of T
                steps, the RMSE over it is 0.664 for this forecast.
            """,
            second_forecast="""
                The error of a second forecast of the same stretch, from another reservoir: its RMSE is 0.693.
            """,
            vpt="""
                VPT counts the steps before the error first exceeds tau: 10.44 for forecast 1 and 7.05 for forecast 2,
                although their RMSEs agree.
            """,
            derivative="""
                VPT is a whole number of time steps, so a small change of the model parameters leaves it unchanged or
                makes it jump: its derivative with respect to the parameters is zero almost everywhere, and not defined at
                the jumps.
            """,
        )
        self.not_spoken("""
            Data: sections/part3_efh/data/q1_pair.npz (make_pair in figures/q1_pair.py): two reservoirs of the intro ESN
            family (deck.lorenz_esn.train_esn, N = 500, dt = 0.02, same Lorenz training data), test start 37800, 670
            closed-loop steps; x panel = standardised x channel, e_t = RMSE over the 3 standardised Lorenz channels, time
            in lambda_max t (0.01812 per step). Forecast 1 = seed 12, ridge 9.5 beta0; forecast 2 = seed 3, ridge 10.5
            beta0 (beta0 = 1e-6). Found by a scan of 187 test starts (21000..58200, every 200) x seeds 0..16 x ridge
            0.3/1/3/10 beta0, then refined in ridge: RMSE within 5 %, VPTs at least 3 apart, short error above tau after
            its crossing, no near miss before the long one's final rise. RMSE over all 670 steps: 0.6637 vs 0.6930 (+4.4
            %). VPT (first index with e > tau, x 0.01812; the slide writes min{t : e_t > tau} without the - Delta t and
            the set as {1, 2, 3, ...}, presentation licence): 576 steps = 10.437 vs 389 steps = 7.049. Forecast 1 stays
            below 0.045 until 0.8 before its crossing; forecast 2 peaks at 2.30 and stays above 0.238. Dots are drawn at
            the log-interpolated first crossing. Not in the thesis: this pair is a new illustration; the concepts (RMSE,
            VPT as a hard hitting time in whole steps, eq. efh_tstar, discontinuous, zero gradient almost everywhere) are
            thesis chapter 5.
        """)


class VptToEfh(Slide):
    title = "EFH"

    def objects(self):
        SUM, PROD, PROD_K = r"\sum_{t=1}^{T}", r"\prod_{k=1}^{t}\,", r"\prod_{k=1}^{t}"
        ONE = parts(r"\mathbb{1}\{", "one open")
        SIGMA = parts(r"\sigma\!\left(\frac{\tau-e_k}{\delta}\right)", "sigma open tau minus e k bar delta close")

        self.vpt = formula(lhs=r"\mathrm{VPT}", eq="=", min=r"\min\{t:", err="e_t", cmp=">", tau=r"\tau", end=r"\}")
        self.hard = formula(
            lhs=r"\mathrm{VPT}",
            eq="=",
            sum=SUM,
            prod=PROD,
            ind=ONE,
            err=parts("e_k", "e k"),
            cmp="<",
            tau=r"\tau",
            end=r"\}",
        )
        self.soft = formula(lhs=parts(r"\mathrm{EFH}", "E F H"), eq="=", sum=SUM, prod=PROD, gate=SIGMA)

        self.gate = formula(g="g_k", eq="=", gate=SIGMA)
        self.surv = formula(s="s_t", eq="=", prod=PROD_K, g="g_k")
        self.efh = formula(lhs=r"\mathrm{EFH}", eq="=", sum=SUM, s="s_t")

        self.logistic = formula(fn=r"\sigma(z)", eq="=", rhs=r"\frac{1}{1+e^{-z}}")
        self.logistic_small = formula(fn=r"\sigma(z)", eq="=", rhs=r"\frac{1}{1+e^{-z}}")

        self.expected, self.forecast, self.horizon = (
            formula(r"\mathrm{Expected}"),
            formula(r"\mathrm{Forecast}"),
            formula(r"\mathrm{Horizon}"),
        )
        (self.E, *self.xpected), (self.F, *self.orecast), (self.H, *self.orizon) = (
            glyphs(self.expected),
            glyphs(self.forecast),
            glyphs(self.horizon),
        )
        self.survivability = text("survivability")

        self.indicator = [self.hard.ind, self.hard.err, self.hard.cmp, self.hard.tau, self.hard.end]
        self.frame = highlight(*self.indicator)
        self.frame_soft = highlight(self.soft.gate)
        self.graph = gate_graph(at=(1090, 425), width=520, height=290)  # its labels follow
        self.e_axis, self.tau_axis = formula("e"), formula(r"\tau")
        self.step_label, self.sigmoid_label = (
            formula(r"\mathbb{1}\{e<\tau\}"),
            formula(r"\sigma\!\left(\frac{\tau-e}{\delta}\right)"),
        )

    def layout(self):
        look(self.vpt, self.hard, self.soft, size=60, at=(308, 570))
        look(self.vpt.lhs, self.hard.lhs, *self.indicator, color=SLATE)
        look(self.soft.lhs, self.soft.gate, color=PLUM)
        look(self.frame, self.frame_soft, color=PLUM, fill=PLUM_PALE)

        look(self.gate, self.surv, self.efh, size=60)
        look(self.gate.g, self.gate.gate, self.surv.s, self.surv.g, self.efh.lhs, self.efh.s, color=PLUM)
        rows(self.gate, self.surv, self.efh, gap=64, equals=self.soft)

        look(self.logistic, size=48, color=TEXT)
        look(self.logistic_small, size=34, color=MUTED)
        below(self.logistic, self.soft.gate, 72)
        right_of(self.logistic_small, self.gate, 60, y_of=self.gate.eq, on=self.logistic_small.eq)

        look(self.expected, self.forecast, self.horizon, size=44, color=PLUM)
        self.name = left_of(stack(self.expected, self.forecast, self.horizon, gap=14), self.soft.eq, 24)
        look(self.survivability, size=36, color=PLUM)
        left_of(self.survivability, self.surv.s, 36, y_of=self.surv.eq)
        self.s_copy = self.surv.s.copy()  # it becomes the s_t of the EFH, the original stays

        look(self.e_axis, size=35, color=TEXT, at=self.graph.e_at)
        look(self.tau_axis, size=35, color=TEXT, at=self.graph.tau_at, anchor="top")
        look(self.step_label, size=37, color=SLATE, at=self.graph.label_at)
        look(self.sigmoid_label, size=37, color=PLUM)
        same_bottom_left(self.sigmoid_label, self.step_label)

    def script(self):
        # The VPT as a first crossing time.
        self.start(seconds=0.8, autoplay=False)


        self.play(write(self.vpt))  # the formula VPT = min{t : e_t > tau} is written


        # VPT rewritten as a sum of products of indicators 1{e_k < tau}; the indicator is drawn as a step.
        self.click("indicator", seconds=2.0, autoplay=True)


        # 1. The VPT as a sum (times inside: fractions of the number in front).
        self.play(
            1.0,
            morph(self.vpt, self.hard),  # VPT = min{...} becomes the sum of products
            show(self.graph.axes, self.e_axis, self.tau_axis, time=0.75),  # axes of the small graph
            show(self.step_label, rise=5, time=0.75),  # its label 1{e < tau}
        )
        self.pause(0.2)
        self.play(1.0, draw(self.graph.step))  # 2. the step of the indicator is traced


        # A frame marks the indicator, the only piece that will change.
        self.click("box", seconds=0.5, autoplay=True)


        self.play(0.585, show(self.frame, scale=1.04))  # frame around the indicator


        # The indicator becomes the sigmoid sigma((tau - e_k)/delta) and the step becomes a smooth gate; the left-hand
        # side stays empty; sigma is defined.
        self.click("sigmoid", seconds=1.5, autoplay=True)


        # 1. Indicator -> sigmoid. All of it lasts the number in front; time and after are fractions of it.
        self.play(
            1.0,
            # the indicator becomes the sigmoid
            swap(self.hard.ind.one, self.soft.gate.sigma, after=0.25),
            swap(self.hard.ind.open, self.soft.gate.open, after=0.25),
            reshape(self.hard.tau, self.soft.gate.tau, arc=1.6),
            swap(self.hard.cmp, self.soft.gate.minus, after=0.25),
            reshape(self.hard.err.e, self.soft.gate.e, arc=1.3),
            reshape(self.hard.err.k, self.soft.gate.k, arc=1.3),
            show(self.soft.gate.bar, self.soft.gate.delta, after=0.4),
            swap(self.hard.end, self.soft.gate.close, after=0.25),
            into(self.frame, self.frame_soft),  # the frame takes the size of the sigmoid
            # the rest of the formula
            hide(self.hard.lhs),  # VPT, on the left, leaves
            reshape(self.hard.eq, self.soft.eq),
            reshape(self.hard.sum, self.soft.sum),
            reshape(self.hard.prod, self.soft.prod),
            # the graph
            reshape(self.graph.step, self.graph.sigmoid),  # the step becomes the smooth gate
            show(self.graph.ghost),  # the old step stays, pale
            hide(self.step_label, time=0.4),  # its label leaves
            show(self.sigmoid_label, after=0.5),  # the label of the sigmoid
        )
        self.play(0.585, show(self.logistic, rise=5))  # 2. the definition of sigma


        # The name Expected Forecast Horizon is written and shrinks to EFH, which becomes the left-hand side.
        self.click("name", seconds=2.2, autoplay=True)


        self.play(0.6, write(self.name))  # 1. 'Expected Forecast Horizon' is written
        self.pause(0.8)  # pause to read it
        # 2. Only the initials stay, larger.
        self.play(
            0.3,
            hide(group(*self.xpected, *self.orecast, *self.orizon)),
            restyle(self.E, self.F, self.H, color=PLUM_DARK, scale=1.2),
        )
        # 3. E, F and H fly to the left-hand side, one after the other.
        self.play(
            0.6,
            reshape(self.E, self.soft.lhs.E, after=0.2),
            reshape(self.F, self.soft.lhs.F, after=0.1),
            reshape(self.H, self.soft.lhs.H),
        )


        # The formula comes apart: the gate g_k = sigma(...), the survival s_t = prod g_k, and EFH = sum of s_t.
        self.click("pieces", seconds=2.0, autoplay=True)


        # 1. The gate g_k comes out of the formula.
        self.play(
            0.7,
            morph(self.soft, self.gate, new=("eq",), keep=True),
            hide(self.frame, time=0.625),  # the frame leaves
            reshape(self.logistic, self.logistic_small, time=0.625),  # the definition of sigma moves aside
        )
        # 2. The survival s_t = product of the gates.
        self.play(
            0.7,
            morph(self.soft, self.gate, self.surv, new=("eq",), keep=True),
            move(self.soft, to=self.efh.eq, of=self.soft.eq, time=0.625),  # the long formula moves to the height of the EFH formula
        )
        # 3. What is left becomes EFH = sum of s_t.
        self.play(
            0.7,
            reshape(self.soft.lhs, self.efh.lhs),
            reshape(self.soft.eq, self.efh.eq),
            reshape(self.soft.sum, self.efh.sum),
            hide(self.soft.prod, self.soft.gate),  # the product and the sigmoid leave
            reshape(self.s_copy, self.efh.s, start=0.225),  # s_t travels from its own formula
        )


        # The label 'survivability' at s_t.
        self.click("survivability", seconds=0.6, autoplay=True)


        self.play(show(self.survivability, shift=(5, 0)))  # the label 'survivability'

    def speaker_notes(self):
        self.notes(
            start="The valid prediction time: the first time the error exceeds tau.",
            indicator="""
                The same number written as a sum over t of the product of the indicators 1{e_k < tau}. On
                the right, the indicator 1{e < tau} as a step at tau.
            """,
            box="The box marks the only piece that will change: the hard indicator.",
            sigmoid="""
                The indicator becomes the sigmoid sigma((tau - e_k)/delta); the step becomes the smooth
                gate; sigma is the logistic function 1/(1 + e^{-z}). The left-hand side is left empty.
            """,
            name="The new quantity gets its name: the Expected Forecast Horizon, and its initials: EFH.",
            pieces="The pieces get their names: the gate g_k, s_t = prod g_k, and EFH = the sum of s_t.",
            survivability="s_t is the survivability.",
        )
        self.not_spoken(
            """
                No data on this page. The graph on the right is illustrative: e from 0 to 2 tau, sigmoid
                drawn with delta = 0.1 tau (thesis default; the ratio R = delta/tau is not shown in Part 3),
                no numbers shown. Definitions as in thesis Ch. 5 (gate eq. efh_gate, survival, EFH as Delta
                t times the sum t = 1..T; the hard limit delta -> 0 gives back VPT, Lemma efh_hardlimit).
                Writing VPT itself as a sum of products of indicators is the thesis remark after the EFH
                definition, displayed here as a formula. On screen time is counted in steps (Delta t = 1):
                no Delta t, and VPT = min{t : e_t > tau} without the thesis's '- Delta t' (a presentation
                licence; the thesis counts the last valid step).
            """,
        )


class Reference(Slide):
    title = "EFH behavior"

    def objects(self):
        self.error = formula(e="e_t", eq="=", sigma=r"\sigma\big(", arg=r"a(t-t_0)", close=r"\big)")
        self.logistic = formula(fn=r"\sigma(z)", eq="=", rhs=r"1/\big(1+e^{-z}\big)")
        self.shape = text("grows exponentially, then saturates")
        # sigma, e and close are pieces of their own because they come from `error`
        self.gate = formula(
            g="g_t",
            eq="=",
            sigma=r"\sigma\!\Big(",
            frac=r"\frac{",
            tau=r"\tau",
            minus="-",
            e="e_t",
            bar="}{",
            delta=r"\delta",
            end="}",
            close=r"\Big)",
        )
        self.acceptable = formula(eq="=", rhs=r"\Pr(\text{step } t \text{ acceptable})")
        self.survival = formula(s="s_t", eq="=", prod=r"\textstyle\prod_{k=1}^{t}", g="g_k")
        self.survived = formula(eq="=", rhs=r"\Pr(\text{survived to } t)")
        self.efh = formula(lhs=r"\mathrm{EFH}", eq="=", sum=r"\textstyle\sum_{t=1}^{T}", s="s_t")
        self.expected = formula(eq="=", rhs=r"\mathbb{E}[\text{horizon}]")

        self.e_axis, self.g_axis, self.s_axis = formula("e_t"), formula("g_t"), formula("s_t")
        self.sum_axis, self.t_axis = formula(r"\textstyle\sum_{k=1}^{t} s_k"), formula("t")
        self.panels = ReferencePanels(
            tau_path=(0.2, 0.8, 0.1, 0.2),  # values the sliders go through
            delta_path=(0.02, 0.06, 0.004, 0.02),
            left=330,
            width=790,
            error=(195, 210),  # (top, height) of each panel
            gate=(455, 110),
            survival=(615, 110),
            horizon=(775, 150),
            sliders_at=(1520, 471),
            sliders_step=54,  # from the tau slider down to the delta one
        )

    def layout(self):
        look(self.error, size=36, at=(1250, 282))
        look(self.logistic, size=28, color=MUTED, at=(1250, 342))
        look(self.shape, size=28, color=MUTED, at=(1250, 392))
        look(self.gate, size=36, at=(1250, 498))
        look(self.survival, size=36, at=(1250, 662))
        look(self.efh, size=36, at=(1250, 834))
        look(self.error.e, self.gate.e, color=RED)
        look(self.gate.g, self.survival.s, self.survival.g, self.efh.lhs, self.efh.s, color=PLUM)

        look(self.acceptable, self.survived, self.expected, size=32)
        start_under(self.acceptable, self.gate.eq, 576)
        start_under(self.survived, self.survival.eq, 724)
        start_under(self.expected, self.efh.eq, 896)

        look(self.e_axis, size=34, color=RED, at=(self.panels.left - 92, self.panels.error_y), anchor="right")
        look(self.g_axis, size=34, color=PLUM, at=(self.panels.left - 92, self.panels.gate_y), anchor="right")
        look(self.s_axis, size=34, color=PLUM, at=(self.panels.left - 92, self.panels.survival_y), anchor="right")
        look(self.sum_axis, size=34, color=PLUM, at=(self.panels.left - 92, self.panels.horizon_y), anchor="right")
        look(self.t_axis, size=30, color=TEXT, at=(self.panels.right + 18, self.panels.bottom))

    def script(self):
        # The reference error e_t is traced and the tolerance tau is drawn.
        self.start(seconds=1.5, autoplay=False)


        # run(panels.gate, 1) = the gate curve is traced; labels, band, readouts, sliders fade in; *_lit colours a slider
        self.play(0.5, show(self.panels.error_axes, self.e_axis), show(self.error, rise=6), show(self.logistic, rise=6))  # axes and formulas of e_t and sigma
        self.play(0.8, draw(self.panels.error, steady=True))  # the error is traced
        self.play(0.45, show(self.shape, rise=4), draw(self.panels.tau_line), show(self.panels.tau_label))  # 'grows exponentially, then saturates' and the tau line


        # Second panel: the gate g_t (and the hard indicator) from e_t; the band around tau is the uncertain
        # tolerance.
        # self.click("gate", seconds=1.5, autoplay=True)
        self.click("all_panels", seconds=3.6, autoplay=True)


        # from here on the tau line and everything else is redrawn live, following the values that run
        self.hide_now(self.panels.tau_line, self.panels.tau_label)
        self.show_now(self.panels.live)
        self.play(
            0.6,
            morph(self.error, self.gate, new=("eq",), keep=True),  # the formula of g_t comes out of e_t
            hide(self.logistic),  # the definition of sigma leaves
            hide(self.shape),  # 'grows exponentially, then saturates' leaves
            show(self.panels.gate_axes, self.g_axis),  # axes of the gate panel
            run(self.panels.gate_label, 1),  # label of the hard indicator
            run(self.panels.hard_gate, 1, rate=linear),  # the hard indicator is traced
        )
        self.play(0.7, run(self.panels.gate, 1, rate=linear))  # the smooth gate is traced
        self.play(0.45, show(self.acceptable, rise=6), run(self.panels.band, 1))  # '= Pr(step t acceptable)' and the band around tau


        # # Third panel: the survival s_t, the product of the gates.
        # self.click("survival", seconds=1.5, autoplay=True)


        self.play(
            0.6,
            morph(self.gate, self.survival, new=("eq",), keep=True),  # the formula of s_t comes out of g_t
            show(self.panels.survival_axes, self.s_axis),  # axes of the survival panel
            run(self.panels.survival_label, 1),  # its label
        )
        self.play(0.8, run(self.panels.survival, 1, rate=linear))  # the survival is traced
        self.play(0.35, show(self.survived, rise=6))  # '= Pr(survived to t)'


        # # Fourth panel: the sum of the survival up to t, which ends at the EFH; the readouts of EFH and VPT appear.
        # self.click("horizon", seconds=1.98, autoplay=False)


        self.play(
            0.6,
            morph(self.survival, self.efh, new=("eq",), keep=True),  # the formula of the EFH comes out of s_t
            show(self.panels.horizon_axes, self.sum_axis, self.t_axis),  # axes of the last panel
        )
        self.play(0.8, run(self.panels.horizon, 1, rate=linear))  # the sum is traced up to the EFH
        self.play(0.35, show(self.expected, rise=6), run(self.panels.readouts, 1))  # '= E[horizon]' and the readouts of EFH and VPT


        self.click("sliders", seconds=0.8, autoplay=True)

        self.play(run(self.panels.sliders, 1))  # the sliders appear

        # The slider of tau moves: the EFH changes continuously, the VPT in whole steps.
        self.click("tau", seconds=3.0, autoplay=True)


        self.play(0.3, run(self.panels.tau_lit, 1))  # the tau slider lights up
        self.play(3.75, run(self.panels.tau_sweep, 1, rate=cruise))  # tau moves (its values: tau_path, in objects)
        self.play(0.3, run(self.panels.tau_lit, 0))  # the tau slider goes back to grey


        # The slider of delta moves: the EFH changes, the VPT does not see it.
        self.click("delta", seconds=3.0, autoplay=True)


        self.play(0.3, run(self.panels.delta_lit, 1))  # the delta slider lights up
        self.play(3.75, run(self.panels.delta_sweep, 1, rate=cruise))  # delta moves (its values: delta_path, in objects)
        self.play(0.3, run(self.panels.delta_lit, 0))  # the delta slider goes back to grey


        # The error comes back below tau for a while: the gate reopens, the survival stays at 0.
        self.click("dip", seconds=2.83, autoplay=True)


        self.play(1.3, run(self.panels.dip, 1))  # the error dips below tau again
        self.pause(1.3)  # pause to look at it

    def speaker_notes(self):
        self.notes(
            start="""
                The thesis reference error e_t = sigma(a(t - t0)): it grows exponentially (a straight line on the log
                axis), then saturates; tau is the tolerance.
            """,
            all_panels="""
                The hard indicator 1{e_t < tau} becomes the gate g_t = sigma((tau - e_t)/delta), the probability that step
                t is acceptable when the tolerance itself is uncertain (the band tau + delta xi).

                The survival s_t is the product of the gates: the probability that the forecast has stayed acceptable up
                to t.

                Summing the survival gives the EFH, the expected horizon; the hard ramp ends at the VPT. Here they agree:
                EFH 43.1, VPT 44.

                The two parameters of the gate, tau and delta, as sliders beside it. Moving tau with delta fixed: the EFH
                moves continuously, the VPT in whole steps (tau = 0.1: EFH 32.9, VPT 40).

                Moving delta with tau fixed: a wider delta softens the gate, the survival decays earlier, the EFH drops
                (20.8 at delta = 0.06); the VPT does not see delta.

                Why the survival and not the gate alone: if the error comes back below tau after crossing it, the gate
                reopens to 1, but the survival stays at 0 and the horizon does not grow. Once lost, the forecast is not
                counted again.
            """,
        )
        self.not_spoken("""
            Thesis reference signal (Eq. efh_synthetic_error): e_t = sigma(0.2 (t - 50)), thesis samples t = 0..99 shown
            as steps 1..100, tau = 0.2, delta = 0.02; EFH and VPT computed exactly as the thesis code (compute_efh,
            hard_hitting_time): EFH 43.06, VPT = t* - 1 = 44. Readouts are those real values along the animated paths
            (3.75 s each, one click each): tau 0.2 -> 0.8 -> 0.1 -> 0.2 at delta = 0.02, then delta 0.02 -> 0.06 -> 0.004
            -> 0.02 at tau = 0.2 (log-linear, constant speed). Not in the thesis: the dip (the error multiplied by
            10^-1.1 over t ~ 66..82, smooth edges) is an illustration of the survival's monotonicity, not a thesis signal;
            the EFH / VPT readouts do not change during it. Not in the thesis: the band drawing of the uncertain tolerance
            tau + delta xi (xi standard logistic; the slab spans +-3 delta), the slider glyphs, and the readings g_t =
            Pr(step t acceptable), s_t = Pr(survived to t), EFH = E[horizon] (the thesis calls EFH a restricted mean
            survival time). Survival drawn with a monotone (PCHIP) interpolation of log s_t between samples.
        """)


class Limit(Slide):
    title = "From EFH to VPT"

    def objects(self):
        self.gate = formula(
            g="g",
            eq="=",
            gate=parts(r"\sigma\!\Big(\frac{\tau-e}{\delta}\Big)", "sigma open tau minus e bar delta close"),
        )
        self.gate_limit = formula(
            delta=r"\delta",
            to=r"\to",
            zero="0^+",
            implies=r"\;\Rightarrow\;",
            g="g",
            to_step=r"\to",
            step=r"\mathbb{1}\{e<\tau\}",
        )
        self.efh_limit = formula(implies=r"\Rightarrow\;", efh=r"\mathrm{EFH}", to=r"\to", vpt=r"\mathrm{VPT}")
        self.plot = GateLimit(delta_end=0.0005, at=(330, 250), width=750, height=610, slider_at=(1250, 592))
        self.g_axis, self.e_axis = formula("g"), formula("e")

    def layout(self):
        look(self.gate, size=36, at=(1250, 498))
        look(self.gate_limit, size=36, at=(1250, 690))
        look(self.efh_limit, size=36)
        start_under(self.efh_limit, self.gate_limit.implies, 770)
        look(self.gate.g, self.gate_limit.delta, self.gate_limit.g, self.efh_limit.efh, color=PLUM)
        look(self.gate.gate.e, color=RED)
        look(self.gate_limit.step, self.efh_limit.vpt, color=SLATE)
        look(self.g_axis, size=36, color=PLUM, at=self.plot.g_at, anchor="bottom")
        look(self.e_axis, size=34, color=TEXT, at=self.plot.e_at)

    def script(self):
        # The gate against the error e, with the indicator step in grey; the limits for delta -> 0 are written.
        self.start(seconds=1.4, autoplay=True)


        self.show_now(
            self.plot.live
        )  # curve, readouts and slider: invisible until `shown` runs to 1, they follow delta
        self.play(0.8, show(self.plot.axes, self.g_axis, self.e_axis), show(self.gate), run(self.plot.shown, 1))  # axes, formula of g, its curve, the readouts and the slider
        self.play(0.6, show(self.gate_limit, self.efh_limit))  # the two limits


        # delta goes to 0: the sigmoid sharpens onto the step and the EFH goes to the VPT.
        self.click("sharpen", seconds=1.5, autoplay=True)


        self.play(0.25, run(self.plot.lit, 1))  # the delta slider lights up
        self.play(2, run(self.plot.sharpen, 1, rate=cruise))  # delta goes to 0

    def speaker_notes(self):
        self.notes(
            start="""
                The gate against the error itself: the grey indicator 1{e < tau} and the plum sigmoid sigma((tau -
                e)/delta) at delta = 0.02.
            """,
            sharpen="""
                delta to zero: the sigmoid sharpens onto the indicator step, and the EFH goes to the VPT (43.1 -> 44.0,
                VPT 44). The EFH generalises the VPT.
            """,
        )
        self.not_spoken("""
            Same thesis reference signal as on "The EFH on a reference error" (Eq. efh_synthetic_error): e_t = sigma(0.2 (t - 50)), t = 0..99 (T =
            100), tau = 0.2, delta = 0.02; EFH / VPT exactly as the thesis code (compute_efh, hard_hitting_time): EFH
            43.06, VPT 44. The gate plot is drawn against e from 0 to 2 tau (no numbers on the e axis); its readouts are
            real values of this signal along delta 0.02 -> 0.0005 at tau = 0.2 (log-linear, constant speed): EFH(delta) =
            {'delta=0.02': 43.057, 'delta=0.004': 43.633, 'delta=0.002': 43.749, 'delta=0.001': 43.899, 'delta=0.0005':
            43.987}. Thesis: Lemma hard limit (delta -> 0+: EFH -> t* - 1 = VPT). The thesis also writes the gate through
            the ratio R = delta/tau (Remark ratio R); deliberately not shown on the slides. Not in the thesis: the slider
            glyph.
        """)


class Gradient(Slide):
    title = "Continuity"

    def objects(self):
        self.readout = formula(
            w=r"\W_{\mathrm{out}}",
            eq="=",
            data=r"\mathbf{D}^{\!\top}\mathbf{Z}\,\big(\mathbf{Z}^{\!\top}\mathbf{Z}+",
            beta=r"\beta",
            end=r"\mathbf{I}\big)^{-1}",
        )
        self.SLIDER_Y = 560
        self.beta = formula(r"\beta")
        self.track = line((180, self.SLIDER_Y), (540, self.SLIDER_Y), color=PLUM_LIGHT, width=3)
        self.sweep = ridge_sweep(self.track, at=(900, 250), width=860, height=520)
        self.vpt, self.efh = formula(r"\mathrm{VPT}"), formula(r"\mathrm{EFH}")
        self.beta_axis, self.sweep_time = formula(r"\beta/\beta_0"), formula(r"\lambda_{\max} t")

        self.vpt_beta = formula(d=r"\frac{\partial\,\mathrm{VPT}}{\partial\beta}", eq="=", zero="0")
        self.almost_everywhere = text("almost everywhere")
        self.efh_beta = formula(
            d=r"\frac{\partial\,\mathrm{EFH}}{\partial\beta}",
            eq="=",
            sum=r"\sum_t",
            ds=r"\frac{\partial s_t}{\partial\beta}",
        )
        self.continuous = text("continuous")

        self.graph = error_gradient(at=(900, 230), width=860, error_height=260, gap=100, gradient_height=250)
        self.TRACE = 1.2015  # seconds to trace one of its curves
        self.error = formula(e="e_t", eq="=", sigma=r"\sigma\big(a\,(t-t_0)\big)")
        self.vpt_e = formula(d=r"\frac{\partial\,\mathrm{VPT}}{\partial e_m}", eq="=", zero="0")
        self.efh_e = formula(
            d=r"\frac{\partial\,\mathrm{EFH}}{\partial e_m}",
            eq="=",
            minus="-",
            gate=r"\frac{1-g_m}{\delta}",
            sum=r"\sum_{t=m}^{T}",
            s="s_t",
        )
        self.where = text("gradient where the threshold is crossed")
        self.vpt_curve, self.efh_curve = (
            formula(r"\partial\,\mathrm{VPT}/\partial e_t = 0"),
            formula(r"-\partial\,\mathrm{EFH}/\partial e_t"),
        )
        self.e_axis, self.t_axis, self.tau = formula("e_t"), formula("t"), formula(r"\tau")

        self.sweep_page = [
            self.sweep.axes,
            self.beta_axis,
            self.sweep_time,
            self.sweep.vpt,
            self.sweep.efh,
            self.vpt,
            self.efh,
            self.readout,
            self.beta,
            self.track,
            self.sweep.handle,
        ]

    def layout(self):
        look(self.readout, at=(120, 430))
        look(self.beta, at=(120, self.SLIDER_Y))
        look(self.readout.beta, self.beta, color=PLUM)
        look(self.vpt, size=28, color=SLATE, at=self.sweep.vpt_at, anchor="bottom")
        look(self.efh, size=28, color=PLUM, at=self.sweep.efh_at, anchor="top")
        look(self.beta_axis, size=28, color=TEXT, at=self.sweep.beta_at, anchor="top")
        look(self.sweep_time, size=26, color=TEXT, at=self.sweep.time_at, anchor="bottom")

        look(self.vpt_beta, at=(120, 550))
        look(self.vpt_beta.d, color=SLATE)
        look(self.almost_everywhere, color=MUTED)
        right_of(self.almost_everywhere, self.vpt_beta, 60, y_of=self.vpt_beta.eq)
        look(self.efh_beta, at=(120, 750))
        look(self.efh_beta.d, color=PLUM)
        look(self.continuous, color=PLUM, at=(120, 832))

        look(self.error, at=(120, 360))
        look(self.error.e, color=RED)
        look(self.vpt_e, at=(120, 600))
        look(self.vpt_e.d, color=SLATE)
        look(self.efh_e, at=(120, 740))
        look(self.efh_e.d, self.efh_e.s, color=PLUM)
        look(self.where, color=PLUM, at=(120, 860))
        look(self.vpt_curve, size=28, color=SLATE, at=self.graph.zero_label_at, anchor="br")
        look(self.efh_curve, size=28, color=PLUM, at=self.graph.bump_label_at)
        look(self.e_axis, size=28, color=RED, at=self.graph.error_at, anchor="bottom")
        look(self.t_axis, size=28, color=TEXT, at=self.graph.time_at)
        look(self.tau, size=30, color=TEXT, at=self.graph.tau_at)

    def script(self):
        # The ridge beta is swept: the VPT jumps, the EFH moves smoothly.
        self.start(seconds=2.5, autoplay=False)


        # 1. The graph, the slider of beta and the readout formula.
        self.play(
            0.585,
            show(
                self.sweep.axes,
                self.beta_axis,
                self.sweep_time,
                self.beta,
                self.track,
                self.sweep.handle,
                self.sweep.cursor,
            ),
            show(self.readout, rise=6),
        )
        self.show_now(self.sweep.vpt, self.sweep.efh)
        # u = log10(beta): the curves are traced up to it, the cursor and the slider follow
        self.play(
            run(self.sweep.u, self.sweep.u_end, time=4.005, rate=linear),  # beta moves, the curves are traced
            show(self.vpt, self.efh, after=0.405, time=0.45),  # names of the two curves
        )


        # The readout and slider move up; dVPT/dbeta = 0 almost everywhere becomes dEFH/dbeta, which is continuous.
        self.click("ridge", seconds=1.4, autoplay=True)


        # 1. The cursor leaves; formula and slider move up by dy px.
        self.play(
            0.45, hide(self.sweep.cursor), move(group(self.readout, self.beta, self.track, self.sweep.handle), dy=-150)
        )
        self.play(show(self.vpt_beta, rise=6, time=0.54), show(self.almost_everywhere, after=0.225, time=0.315))  # 2. dVPT/dbeta = 0, 'almost everywhere'
        # 3. It gives dEFH/dbeta, 'continuous'.
        self.play(
            morph(self.vpt_beta, self.efh_beta, keep=True, time=0.585), show(self.continuous, after=0.27, time=0.315)
        )


        # New graph, the reference error; the derivative of the VPT with respect to each error e is a flat zero line.
        self.click("errors", seconds=1.4, autoplay=True)


        # 1. The old page leaves and the new graph comes: axes, tau and the formula of e_t.
        self.play(
            0.585,
            hide(*self.sweep_page, self.vpt_beta, self.almost_everywhere, self.efh_beta, self.continuous),
            show(self.graph.axes, self.e_axis, self.t_axis, self.tau, self.graph.tau_line),
            show(self.error, rise=6),
        )
        self.play(self.TRACE, draw(self.graph.error, steady=True))  # 2. the error is traced (TRACE, in objects: its seconds)
        # 3. dVPT/de = 0, its flat line and its label.
        self.play(
            show(self.vpt_e, rise=6, time=0.585),  # the formula
            draw(self.graph.zero, time=0.585),  # the flat line
            show(self.vpt_curve, after=0.225, time=0.36),  # its label
        )


        # It becomes the derivative of the EFH: a bump, non-zero only around the crossing of tau.
        self.click("crossing", seconds=2.0, autoplay=True)


        self.play(morph(self.vpt_e, self.efh_e, keep=True, time=0.585), draw(self.graph.crossing, time=0.4))  # 1. dEFH/de; the dashed line where e crosses tau
        # 2. The bump is traced, with its area, and its label at the end.
        self.play(
            self.TRACE, draw(self.graph.bump, steady=True), show(self.graph.area), show(self.efh_curve, after=0.6)
        )
        self.play(0.6, show(self.where, rise=6))  # 3. 'gradient where the threshold is crossed'

    def speaker_notes(self):
        self.notes(
            start="""
                Only the readout ridge beta changes, over about three decades: the VPT jumps several times, the EFH moves
                smoothly.
            """,
            ridge="""
                The VPT derivative is zero almost everywhere (it only jumps). The EFH derivative is continuous.
            """,
            errors="On the reference error, the VPT derivative with respect to each error is zero.",
            crossing="The EFH gradient is non-zero only around the threshold crossing.",
        )
        self.not_spoken("""
            Data (A): sections/part3_efh/data/q5_sweep.npz (make_sweep in figures/q5_gradient.py): intro ESN
            deck.lorenz_esn.train_esn(seed 0, N 500, dt 0.02), start 29050, 1100 closed-loop steps, beta = beta0 10^u,
            beta0 = 1e-6, u = linspace(-3.6, -0.7, 1451); one forecast per u; tau = 0.2, delta = 0.02; VPT = first step
            with e > tau (H if none) x 0.01812; EFH = sum cumprod sigma((tau - e)/delta) x 0.01812. VPT 13.26 at
            beta/beta0 = 0.000 ... 11.29 at 0.20; EFH 12.95 ... 11.05, max step between grid points 0.0096. Visible jumps
            (>= 0.3): beta/beta0 = 0.001: VPT 13.19 -> 12.67 (EFH 11.96); beta/beta0 = 0.001: VPT 12.58 -> 11.38 (EFH
            11.20); beta/beta0 = 0.039: VPT 11.22 -> 10.60 (EFH 10.24); beta/beta0 = 0.075: VPT 10.60 -> 11.22 (EFH
            10.24). Between jumps the VPT also moves by single steps (0.018). Every beta crosses tau inside the 1100-step
            window (latest crossing at step 732), so no point sits at the window cap. dVPT/dbeta = 0 between the jumps;
            the jumps themselves are not drawn as a derivative. The cursor moves at constant speed in log beta; the slider
            knob is linear in log beta.
            Data (B): reference error e_t = sigma(0.2 (t - 50)), T = 100, tau = 0.2, delta = 0.02; -dEFH/de_m =
            ((1-g_m)/delta) sum_{t>=m} s_t (thesis Eq. efh_grad_em with g_m cancelled), peak 11.2 at step index 43,
            crossing of tau at t = 43.57 on the drawn axis (VPT = 44); drawn as a PCHIP interpolation of the step values
            on a 801-point grid, only where it exceeds 1 % of the peak; without numbers on its axis (illustrative signal).
            dVPT/de_m = 0 for every e_m != tau.
        """)


class Profiles(Slide):
    title = "Other errors"

    def objects(self):
        self.parameters = formula(r"T = 100\qquad \tau = 0.20\qquad \delta = 0.02")
        # width, height: of each panel; column_step, row_step: from one panel to the next
        self.chart = error_profiles(at=(200, 290), width=500, height=250, column_step=820, row_step=370)
        self.panels = self.chart.panels
        self.names = [text(name) for name in ("exponential", "linear", "sigmoidal", "step-like")]
        self.efh = [formula(rf"\mathrm{{EFH}} = {p.efh:.1f}") for p in self.panels]
        self.vpt = [formula(rf"\mathrm{{VPT}} = {p.vpt}") for p in self.panels]
        self.error, self.survival = formula("e_t"), formula("s_t")

    def layout(self):
        look(self.parameters, size=26, color=MUTED, at=(150, 205))
        look(*self.names, size=28)
        look(*self.efh, size=29, color=PLUM)
        look(*self.vpt, size=29, color=SLATE)
        for p, name, f, v in zip(self.panels, self.names, self.efh, self.vpt):
            look(name, at=(p.text_x, p.top))
            stand_on(name, p.top + 26)
            look(f, at=(p.text_x, p.bottom - 112))
            look(v, at=(p.text_x, p.bottom - 64))
        look(self.error, size=28, color=RED, at=self.panels[0].px(82, 0.8), anchor="center")
        look(self.survival, size=28, color=PLUM, at=self.panels[0].px(18, 0.7), anchor="center")

    def script(self):
        # The four error profiles: their survival, VPT and EFH.
        self.start(seconds=1.6, autoplay=True)


        self.play(0.405, show(self.parameters, *self.names, *[p.axes for p in self.panels]))  # 1. parameters, names and axes of the four panels
        self.show_now(*[p.area for p in self.panels])
        # the survival areas fill up to t while the error curves are traced in step with it
        # 2. Errors and survival are traced together; their names appear half-way.
        self.play(
            1.08,
            run(self.chart.t, self.chart.t_end, rate=linear),
            *[draw(piece, after=start, time=time, steady=True) for piece, start, time in self.chart.error_pieces],
            show(self.error, self.survival, after=0.55),
        )
        # 3. VPT and EFH of each panel.
        self.play(
            0.45,
            *[draw(p.drop) for p in self.panels],  # dashed line down from the VPT crossing
            *[show(m, scale=0.5) for p in self.panels for m in (p.ring, p.dot)],  # ring at the VPT crossing, dot at the EFH
            show(*self.efh, *self.vpt),  # their values
        )

    def speaker_notes(self):
        self.notes(
            """
                Four reference error shapes from the thesis: EFH sits just left of the VPT on each (44.6/47, 14.6/17,
                43.1/44, 38.8/39).
            """,
        )
        self.not_spoken("""
            Data: computed in slides/drawings/error_profiles.py: thesis signals and compute_efh /
            hard_hitting_time verbatim from Document/fig/efh_validation_plots.py; T = 100, tau = 0.2, delta = 0.02 (the
            thesis ratio R = delta/tau = 0.1 is deliberately not shown in Part 3). VPT here = thesis hard hitting time t*
            - 1. Noise: max(e + N(0, sigma^2), 0), 12 levels linspace(0, 0.08), 500 trials each, numpy default_rng(42)
            (noise study not shown on this slide).
        """)


class Part3Results(Slide):
    title = "Part 3: results"

    def objects(self):
        # three layers with the same frame: each one shows its piece of the formula and leaves room for the others
        ROOM_EFH, ROOM_SUM, ROOM_GATE = (
            r"\hspace{2.25em}",
            r"\hspace{4.75em}",
            r"\hspace{5.0em}",
        )  # = widths in \makebox
        HEIGHT = r"\vphantom{\displaystyle\sum_{t=1}^{T}\prod_{k=1}^{t}\sigma\!\Big(\dfrac{\tau-e_k}{\delta}\Big)}"
        EFH = r"\text{\makebox[2.25em][r]{$\displaystyle \textcolor{efh}{\mathrm{EFH}}$}}"
        SUM = r"\text{\makebox[4.75em][l]{$\displaystyle \;{=}\;\sum_{t=1}^{T}\,\prod_{k=1}^{t}$}}"
        GATE = r"\text{\makebox[5.0em][l]{$\displaystyle \textcolor{efh}{\sigma\!\Big(\dfrac{\tau-e_k}{\delta}\Big)}$}}"
        self.body = equation("p3m_body", "$" + ROOM_EFH + SUM + ROOM_GATE + HEIGHT + "$")
        self.efh = equation("p3m_efh", "$" + EFH + ROOM_SUM + ROOM_GATE + HEIGHT + "$")
        self.gate = equation("p3m_sig", "$" + ROOM_EFH + ROOM_SUM + GATE + HEIGHT + "$")
        self.efh_lambda = equation(
            "p3x_efhl",
            r"$\textcolor{efh}{\mathrm{EFH}}_\lambda=\mathrm{EFH}\cdot\Delta t^{*}\cdot\lambda_{\max},\qquad \tau=0.1$",
        )
        self.smooth_vpt = card(
            "1 · A continuous, smooth VPT",
            "The hard threshold becomes a soft gate: the EFH moves continuously where the VPT jumps, and tends to the VPT as δ → 0.",
        )
        self.gradient_friendly = card(
            "2 · Gradient-friendly",
            "Its derivative is non-zero only where the error crosses the threshold, exactly where a forecast is about to fail.",
        )

    def layout(self):
        look(self.body, self.efh, self.gate, at=(0, 190), center=True, scale=5.0)
        look(self.efh_lambda, at=(0, 375), center=True, scale=3.0)
        look(self.smooth_vpt, at=(370, 600))
        look(self.gradient_friendly, at=(1010, 600))

    def script(self):
        # The EFH formula, in its three layers, and the EFH in Lyapunov times.
        self.start()


        self.add(self.body, self.efh, self.gate, self.efh_lambda)


        # Card 1: a continuous, smooth VPT.
        self.click("smooth", transition="dissolve", transition_seconds=0.5)


        self.add(self.smooth_vpt)


        # Card 2: gradient-friendly.
        self.click("gradient", transition="dissolve", transition_seconds=0.5)


        self.add(self.gradient_friendly)

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] The Expected Forecast Horizon.
                [c1] A continuous, smooth VPT.
                [c2] Gradient-friendly where the threshold is crossed.
            """,
            repeat=True,
        )
        self.bridge(
            "All three choices are now fixed, and the remaining hyperparameters go to an optimiser.", on="start"
        )
