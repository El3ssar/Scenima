"""Motivation: chaos, reservoir computing, the echo state network, the open problems and the software."""

from deck.manim.base import SEMIBOLD, UP, there_and_back
from deck.stage import *
from deck.statics import *
from slides.drawings.black_box_reservoir import black_box_reservoir
from slides.drawings.driven_esn import driven_esn
from slides.drawings.esn_network import accent_label, esn_network, paint, small, to_small
from slides.drawings.esn_panel import esn_panel
from slides.drawings.esn_training import esn_training
from slides.drawings.ripple_tank import ripple_tank
from slides.drawings.rnn import rnn
from slides.drawings.rnn_gradient import rnn_gradient
from slides.drawings.rnn_moves import gather, spread, travel_back
from slides.drawings.soft_arm import soft_arm
from slides.drawings.verbs import (
    draw_one_by_one,
    fade_up,
    grow_from_centre,
    grow_one_by_one,
    grow_row_by_row,
    recolor_lines,
    write_together,
)
from slides.style import *

section("motivation")


class Title(Slide):
    title = "title"
    bare = True
    transition_seconds = 1.0

    def objects(self):
        self.bar = accent()
        self.occasion = label("DOCTORAL DEFENSE")
        self.thesis = label("On the Principled Design of Echo State Networks for Chaotic Forecasting")
        self.author = label("Daniel Estevez-Moya")
        self.supervisors = label("Supervisors: Prof. Holger Kantz · Prof. Ernesto Estevez-Rams")
        self.referees = label("Referees: Prof. Holger Kantz · Prof. Ernesto Estevez-Rams · Prof. Francesco Sorrentino")
        self.committee = label("Committee: Prof. Arno Straessner · Prof. Holger Kantz · Prof. Marc Timme · Prof. Eduard Lavrov")
        self.institutions = label(
            "Faculty of Physics, TU Dresden · Max Planck Institute for the Physics of Complex Systems"
        )
        self.place_date = label("Dresden, 4 December 2026")
        self.logo = image("shared/logo_mpipks_crop.png")

    def layout(self):
        look(self.bar, at=(104, 196), w=120)
        look(self.occasion, at=(100, 150), w=900, size=20, color=BLUE, font="demi")
        look(self.thesis, at=(96, 228), w=860, size=58, color=INK, font="demi")
        look(self.author, at=(100, 560), w=860, size=36, color=BLUE, font="demi")
        look(self.supervisors, at=(100, 622), w=860, size=21)
        look(self.referees, at=(100, 656), w=860, size=21)
        look(self.committee, at=(100, 690), w=860, size=21)
        look(self.institutions, at=(100, 752), w=860, size=21, color=CAPTION)
        look(self.place_date, at=(100, 786), w=860, size=21, color=CAPTION)
        look(self.logo, at=(100, 880), w=300)

    def script(self):
        self.start(seconds=50, autoplay=True, loop=True)


        self.play_movie("figures/title_lorenz.py", at=(960, 70), w=900)
        self.add(
            self.bar,
            self.occasion,
            self.thesis,
            self.author,
            self.supervisors,
            self.referees,
            self.committee,
            self.institutions,
            self.place_date,
            self.logo,
        )

    def speaker_notes(self):
        self.notes(
            """
                Good afternoon. Thank you to the members of the doctoral committee — Professor Straessner, Professor
                Timme, Professor Lavrov and Professor Kantz — to my supervisors, Holger Kantz and Ernesto Estevez-Rams,
                and to the referees of this thesis, Holger Kantz, Ernesto Estevez-Rams and Francesco Sorrentino.

                My thesis is about forecasting chaotic systems with echo state networks: which choices in their design and
                evaluation decide how far ahead they forecast, how to make those choices on principled grounds, and how to
                combine them into one optimisation pipeline that maximises the forecast horizon.

                We start with what limits any forecast of a chaotic system.

                Check the committee line and titles against the official invitation.
            """,
        )


class ResearchAreas(Slide):
    title = "Research areas"

    def objects(self):
        in_process = "**Publication in process**"
        areas = {  # area: (title of the paper, journal)
            "Reservoir computing for chaotic time series": [
                ("Echo State Networks for the Prediction of Chaotic Systems", "Lecture Notes in Computer Science, 119–128 (2023)"),
                ("Transient times and cycle-rich topology in reservoir computing", "Chaos 36, 043104 (2026)"),
                (
                    "Understanding the superiority of multi-model ensemble forecasts through reservoir computing",
                    f"arXiv:2608.20017 (2026) · {in_process}",
                ),
            ],
            "Information theory of symbolic sequences": [
                (
                    "Trajectory classification through Freeman’s curve encoding and entropic analysis",
                    "PLOS One 20, e0334694 (2025)",
                ),
                (
                    "Revisiting entropy and entropy-related magnitudes of a symbolic sequence and their estimation",
                    "Chaos 36, 113125 (2026)",
                ),
                ("Information distance reveals when and by whom literary texts were written", in_process),
                (
                    "Content and style in the time drift of written text, traced through a newspaper’s editorial prose",
                    in_process,
                ),
            ],
            "Complex systems analysis": [
                ("Damage spreading and information distance in cellular automata", "Revista Cubana de Física 39, 90 (2022)"),
                ("Complexity and transition to chaos in coupled Adler-type oscillators", "Physical Review E 107, 044212 (2023)"),
                (
                    "Emergent Behavior and Computational Capabilities in Nonlinear Systems: Advancing Applications in "
                    "Time Series Forecasting and Predictive Modeling",
                    "ITISE 2025, Computer Sciences & Mathematics Forum 11, 17 (2025)",
                ),
                (
                    "Pattern production and community emergence in the minority game",
                    "Chaos, Solitons & Fractals 202, 117465 (2026)",
                ),
            ],
        }
        self.kept, self.others, self.faded = [], [], []
        y = 190
        for area, papers in areas.items():
            thesis = area.startswith("Reservoir")
            self._text(area, (100, y - 5), 520, 33, BLUE, "demi", thesis)
            for title, journal in papers:
                lines = 2 if len(title) > 110 else 1
                self._text(title, (740, y), 1110, 22, INK, "regular", thesis)
                self._text(journal, (740, y + 27 * lines), 1110, 19, CAPTION, "regular", thesis)
                y += 27 * lines + 32
            y += 56
        self.bar = accent()
        self.thesis = label("This thesis")

    def _text(self, words, at, w, size, color, font, kept):
        item = label(words)
        look(item, at=at, w=w, size=size, color=color, font=font, em=ORANGE)
        (self.kept if kept else self.others).append(item)
        if not kept:
            pale = label(words)
            look(pale, at=at, w=w, size=size, color=LIGHT, font=font, em=LIGHT)
            self.faded.append(pale)

    def layout(self):
        look(self.bar, at=(104, 296), w=56)
        look(self.thesis, at=(176, 276), w=500, size=28, color=BLUE, font="demi")

    def script(self):
        self.start()
        self.add(*self.kept, *self.others)

        self.click("thesis", transition="dissolve", transition_seconds=0.8)
        self.remove(*self.others)
        self.add(*self.faded, self.bar, self.thesis)


class Chaos(Slide):
    title = "Chaos and predictability"

    def objects(self):
        self.last_frame = plot("figures/butterfly.py", "last_frame")
        self.horizon = equation("pred_horizon", r"$T=\frac{1}{\lambda_{\max}}\,\ln\frac{\Delta}{\delta}$")
        self.precision = plot("figures/butterfly.py", "precision")

    def layout(self):
        look(self.last_frame, self.precision, at=(100, 175), w=1720)
        look(self.horizon, at=(1080, 905), scale=3.0)

    def script(self):
        self.start(seconds=3.8, autoplay=False)


        self.play_movie("figures/butterfly.py", at=(100, 175), w=1720)

        self.click("precision", seconds=0.8, autoplay=True)

        # self.clear_video()
        self.add(self.last_frame)
        self.add(self.precision)

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] On the left, two solutions of the Lorenz equations — integrated from the equations themselves, no
                model involved — that start a small distance δ apart; the orange copy is displaced along the direction in
                which perturbations grow. For a while the two cannot be told apart. On the right is the distance between
                these two solutions on a logarithmic axis. It grows along a straight line, so exponentially, at a rate
                given by the largest Lyapunov exponent, 0.91 per time unit for Lorenz, until it reaches the size of the
                attractor, Δ, and saturates.

                [c1] Inverting the growth law gives the predictability horizon: T equals one over λ_max times the
                logarithm of Δ over δ. For this δ the two solutions part after about 5 Lyapunov times. Every forecast is
                in this situation: the model never knows the present state exactly, and even with the exact equations an
                initial error δ is amplified until the forecast carries no information.
            """,
            precision="""
                [c2] The dependence on the initial error is logarithmic. Here is the same pair started ten and a hundred
                times closer: each factor of ten in precision adds only ln 10, about 2.3 Lyapunov times, to the horizon.
                This is also why every horizon in this talk is measured in Lyapunov times, the natural clock of each
                system: one Lyapunov time is about 1.1 time units for Lorenz and about fourteen for Rössler, so only in
                these units can different systems be compared.
            """,
        )
        self.bridge("How far can a model learned from data forecast within this limit?")
        self.not_spoken("""
            Illustrative: the separation curves on the right are idealised (slope λ, soft bend into Δ, faint wobble), with
            T, T′, T″ at the theory values 5, 7.3, 9.6 λt. The left panel is a real Lorenz pair (DOP853) whose separation
            is rescaled to that curve before T. δ = Δ·e⁻⁵ (do not quote). Lyapunov times: Lorenz 1/0.906 = 1.10, Rössler
            1/0.071 ≈ 14 time units.
        """)


class ReservoirComputing(Slide):
    title = "Reservoir computing"

    def objects(self):
        # the black box (simulation and geometry in slides/drawings/black_box_reservoir.py)
        self.X, self.Y, self.BOX_W, self.BOX_H = 960, 620, 360, 280  # middle and size of the box; the labels follow it
        self.INPUT_FROM, self.NODE_X, self.OUTPUT_TO = (
            330,
            1212,
            1590,
        )  # where the input starts, the readout node is, the output ends
        self.net = black_box_reservoir(
            at=(self.X, self.Y),
            width=self.BOX_W,
            height=self.BOX_H,
            cell_size=29,
            cell_gap=10,
            input_from=self.INPUT_FROM,
            node_x=self.NODE_X,
            output_to=self.OUTPUT_TO,
            amplitude=30,
            steps=(8900, 9172),  # of the simulation, shown between the first and last moment of the video
        )
        self.u, self.x, self.y, self.W_out = (
            formula(r"\vu(t)"),
            formula(r"\vx(t)"),
            formula(r"\vy(t)"),
            formula(r"\W_{\mathrm{out}}"),
        )

        self.driven_system = text("Driven dynamical system")

        # three kinds of reservoir, running with one clock (s)
        self.LOOP, self.FRAME = 8, 1 / 30  # s: period of the three reservoirs, one frame of the video
        self.clock = value(0)
        self.LEFT, self.MIDDLE, self.RIGHT, self.PANEL_Y = 380, 960, 1540, 585  # centres of the three panels
        self.SIZE = 1  # of the three drawings
        self.liquid = ripple_tank(self.clock, at=(self.LEFT, self.PANEL_Y), height=400 * self.SIZE)
        self.arm = soft_arm(self.clock, at=(self.MIDDLE, self.PANEL_Y), size=self.SIZE)
        self.esn = driven_esn(self.clock, at=(self.RIGHT, self.PANEL_Y), size=self.SIZE)
        self.liquid_name, self.arm_name, self.esn_name = (
            text("Liquid state machine"),
            text("Physical reservoir"),
            text("Echo state network"),
        )
        self.maass, self.nakajima, self.jaeger = (
            text("Maass, Natschläger & Markram 2002"),
            text("Nakajima et al. 2015"),
            text("Jaeger 2001"),
        )
        self.arm_u, self.arm_y, self.esn_u, self.esn_y = (
            formula("u(t)"),
            formula("y(t)"),
            formula("u(t)"),
            formula("y(t)"),
        )

    def layout(self):
        look(
            self.u,
            size=40,
            at=((self.INPUT_FROM + self.X - self.BOX_W / 2) / 2, self.Y + self.BOX_H / 2 + 57),
            anchor="center",
        )
        look(self.x, size=40, color=BLUE, at=(self.X, self.Y + self.BOX_H / 2 + 57), anchor="center")
        look(
            self.y,
            size=40,
            color=ORANGE,
            at=((self.NODE_X + 28 + self.OUTPUT_TO) / 2, self.Y + self.BOX_H / 2 + 57),
            anchor="center",
        )
        look(self.W_out, size=40, color=ORANGE, at=(self.NODE_X - 30, self.Y - 140), anchor="center")
        group(self.u, self.x, self.y, self.W_out).set_z_index(6)
        look(
            self.driven_system,
            size=64,
            weight=SEMIBOLD,
            color=BLUE,
            at=(self.X, 300),
            anchor="center",
        )

        for name, reference, middle in (
            (self.liquid_name, self.maass, self.LEFT),
            (self.arm_name, self.nakajima, self.MIDDLE),
            (self.esn_name, self.jaeger, self.RIGHT),
        ):
            look(
                name, size=31, weight=SEMIBOLD, color=BLUE, at=(middle, self.PANEL_Y - 242 * self.SIZE), anchor="center"
            )
            look(reference, size=25, color=CAPTION, at=(middle, self.PANEL_Y + 244 * self.SIZE), anchor="center")
            name.align_to(self.liquid_name, UP)  # the capitals of the three names at the same height
        look(self.arm_u, size=22, at=(self.MIDDLE - 152 * self.SIZE, self.PANEL_Y - 174 * self.SIZE), anchor="center")
        look(self.arm_y, size=22, at=(self.MIDDLE + 216 * self.SIZE, self.PANEL_Y + 34 * self.SIZE), anchor="center")
        look(self.esn_u, size=22, at=(self.RIGHT - 238 * self.SIZE, self.PANEL_Y), anchor="center")
        look(self.esn_y, size=22, at=(self.RIGHT + 216 * self.SIZE, self.PANEL_Y + 34 * self.SIZE), anchor="center")
        group(self.arm_u, self.arm_y, self.esn_u, self.esn_y).set_z_index(24)

    def script(self):
        # the title, alone
        self.start(seconds=0.72, autoplay=False)


        self.play(show(self.driven_system, time=0.5))


        self.click("reservoir", seconds=8.6, autoplay=True)


        self.show_now(self.net.input, self.net.output)
        self.play(
            show(self.net.box, scale=0.97, time=0.9),
            grow_one_by_one(self.net.cells, lag=0.012, after=0.3, time=1),
            run(self.net.input_opacity, 1, after=0.4, time=0.8),
            show(self.u, self.x, after=0.4, time=0.8),
        )
        self.play(
            run(self.net.step, self.net.last_step, time=6.8, rate=linear),
            draw_one_by_one(self.net.readout, lag=0.08, after=0.1, time=0.6),
            grow_from_centre(self.net.node, after=0.4, time=0.6),
            show(self.W_out, self.y, after=0.4, time=0.6),
            run(self.net.output_opacity, 1, after=0.4, time=0.6),
        )
        self.hold_end(0.5)


        self.click("kinds", seconds=8, autoplay=True, loop=True, transition="dissolve", transition_seconds=0.8)


        self.hide_now(
            self.net.input,
            self.net.output,
            self.net.box,
            *self.net.cells,
            self.net.readout,
            self.net.node,
            self.u,
            self.x,
            self.y,
            self.W_out,
            self.driven_system,
        )
        self.show_now(
            self.liquid,
            self.arm,
            self.esn,
            self.liquid_name,
            self.arm_name,
            self.esn_name,
            self.maass,
            self.nakajima,
            self.jaeger,
            self.arm_u,
            self.arm_y,
            self.esn_u,
            self.esn_y,
        )
        self.play(run(self.clock, self.LOOP - self.FRAME, time=self.LOOP - self.FRAME, rate=linear))
        self.hold_end(self.FRAME)  # the last frame of the loop: the next one would be the first again

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] Reservoir computing in its most abstract form: a dynamical system — the reservoir — is driven by an
                input u(t). Its state x(t) is a nonlinear function of the recent input history, and the only thing that is
                fitted is a linear readout from that state to the desired output y(t). The reservoir itself is never
                trained.
            """,
            kinds="""
                [c1] What the reservoir is made of is almost secondary. The liquid state machine of Maass, Natschläger and
                Markram treats it as a liquid: a perturbed medium whose ripples hold the recent input, originally a
                network of spiking neurons modelling cortical microcircuits; Fernando and Sojakka took the word literally
                with a bucket of water and a camera. Nakajima and colleagues built one from a soft silicone arm hanging in
                water: a motor rotates its base with the input, the arm bends in a wave that travels down its length, and
                a linear combination of ten bend sensors along it is the output. The echo state network of Jaeger is the
                abstract version: a random recurrent network of tanh units simulated on a computer, and the reservoir of
                this thesis. Since then reservoirs have also been built from photonic delay loops, spintronic oscillators
                and other media.
            """,
        )
        self.bridge("Reservoirs have been put to work in many fields.")


class Applications(Slide):
    title = "Reservoir computing: applications"

    def objects(self):
        fields = {
            "Forecasting chaotic time series": [
                "Jaeger & Haas 2004, Science 304",
                "Pathak et al. 2017, Chaos 27",
            ],
            "Large spatiotemporal chaos": [
                "Pathak et al. 2018, Phys. Rev. Lett. 120",
                "Vlachas et al. 2020, Neural Netw. 126",
            ],
            "Hidden variables and attractor reconstruction": [
                "Lu et al. 2017, Chaos 27",
                "Lu, Hunt & Ott 2018, Chaos 28",
            ],
            "Climate: El Niño and sea surface temperature": [
                "Hassanibesheli, Kurths & Boers 2022, Environ. Res.: Climate 1",
                "Walleshauser & Bollt 2022, Nonlin. Processes Geophys. 29",
            ],
            "Speech recognition": [
                "Triefenbach et al. 2010, NIPS 23",
                "Triefenbach, Demuynck & Martens 2014, IEEE Signal Process. Lett. 21",
            ],
            "Time-series and EEG classification": [
                "Bianchi et al. 2021, IEEE Trans. Neural Netw. Learn. Syst. 32",
                "Bozhkov et al. 2017, Neurocomputing 231",
            ],
            "Physical and photonic hardware": [
                "Appeltant et al. 2011, Nat. Commun. 2",
                "Nakajima, Tanaka & Hashimoto 2021, Commun. Phys. 4",
                "Tanaka et al. 2019, Neural Netw. 115 (review)",
            ],
        }
        self.entries = [(accent(), label(field), [label(p) for p in papers]) for field, papers in fields.items()]

    def layout(self):
        for k, (bar, field, papers) in enumerate(self.entries):
            x, y = 100 + 900 * (k // 4), 196 + 196 * (k % 4)  # two columns of four
            look(bar, at=(x, y), w=48)
            look(field, at=(x, y + 14), w=820, size=27, color=BLUE, font="demi")
            for i, paper in enumerate(papers):
                look(paper, at=(x, y + 62 + 34 * i), w=820, size=21)

    def script(self):
        self.start()


        for bar, field, papers in self.entries:
            self.add(bar, field, *papers)

    def speaker_notes(self):
        self.notes(
            """
                [c0] Reservoirs, and echo state networks in particular, have been used well beyond the chaotic forecasting
                they made their name in: for large spatiotemporal systems, to infer variables that are not measured, for
                climate indices such as El Niño, in speech recognition and the classification of time series, and built in
                physical hardware, from a single delayed nonlinear node to photonic chips.
            """,
        )
        self.bridge("Echo state networks came out of a problem with training recurrent neural networks.")
        self.not_spoken("""
            Papers from the Zotero library. Two Zotero records have the author order wrong: Lu, Hunt & Ott 2018 is listed
            as Ott, Lu, Hunt (published order Lu, Hunt, Ott; Chaos 28, 061104), and Pathak et al. 2017 as Ott, Pathak, Lu,
            Hunt, Girvan (published order Pathak, Lu, Hunt, Girvan, Ott; Chaos 27, 121102).
        """)


class RecurrentNetworks(Slide):
    title = "Recurrent neural networks"
    transition = "no transition effect"

    def objects(self):
        W, W_IN, W_OUT = r"\W", r"\W_{\mathrm{in}}", r"\W_{\mathrm{out}}"
        STEPS = ["t", "t+1", "t+2", "t+T-1", "t+T"]
        self.KEPT = 3  # the copy that the folded network becomes and comes back from (time t+T-1)
        self.UNROLLING, self.INFLATING = 26, 57  # beats in the two longest moves, each of them 1 s long
        tight = [step.replace("+", "{+}").replace("-", "{-}") for step in STEPS]

        # the recurrent network (geometry in slides/drawings/rnn.py)
        self.FOLDED_X, self.STEP_X, self.DOTS_X = (
            960,
            (330, 540, 750, 1110, 1320),
            930,
        )  # folded, the time steps, the dots between them
        self.OUT_Y, self.STATE_Y, self.IN_Y = 330, 512, 690  # heights of outputs, states and inputs
        self.TIME_Y, self.LOSS_X, self.LOSS_Y = 790, 1530, 228
        self.BARS_Y = 935  # foot of the bars of the gradient
        self.net = rnn(
            folded_x=self.FOLDED_X,
            step_x=self.STEP_X,
            dots_x=self.DOTS_X,
            out_y=self.OUT_Y,
            state_y=self.STATE_Y,
            in_y=self.IN_Y,
            time_y=self.TIME_Y,
            loss_at=(self.LOSS_X, self.LOSS_Y),
        )
        self.folded, self.unrolled, self.refolded = self.net.folded, self.net.unrolled, self.net.refolded
        self.h, self.u, self.y = formula(r"\mathbf{h}_t"), formula(r"\vu(t)"), formula(r"\vy(t)")
        self.w, self.w_in, self.w_out = formula(W), formula(W_IN), formula(W_OUT)

        # unrolled in time
        self.hs = [formula(rf"\mathbf{{h}}_{{{step}}}") for step in STEPS]
        self.us, self.ys = [formula(rf"\vu({step})") for step in tight], [formula(rf"\vy({step})") for step in tight]
        self.ws, self.w_in_t, self.w_out_t = [formula(W) for _ in STEPS], formula(W_IN), formula(W_OUT)
        self.other_ws = [symbol for k, symbol in enumerate(self.ws) if k != self.KEPT]
        self.dots, self.time_label = formula(r"\cdots"), text("time")
        self.loss_symbol, self.loss_label = formula(r"\mathcal{L}"), text("loss")
        self.loss = group(self.unrolled.loss_box, self.loss_symbol)

        # gradient, schematic: relative to the one at the last state, from the last state to the first
        BARS = dict(base_y=self.BARS_Y, width=44, height=34)  # height: of the bar of strength 1
        self.vanishing = rnn_gradient(self.net, [1.0, 0.5, 0.15, 0.075, 0.035], **BARS)
        self.exploding = rnn_gradient(self.net, [1.0, 1.35, 2.2, 2.85, 3.5], **BARS)
        self.bars_line = line((self.STEP_X[0] - 50, self.BARS_Y), (self.STEP_X[-1] + 50, self.BARS_Y), color=LIGHT)
        self.norm = formula(r"\big\|\partial\mathbf{h}_{t+T}/\partial\mathbf{h}_{t'}\big\|")

        # folded again, with fixed weights
        self.h_fixed, self.u_fixed, self.y_fixed = formula(r"\mathbf{h}_t"), formula(r"\vu(t)"), formula(r"\vy(t)")
        self.w_fixed, self.w_in_fixed, self.w_out_fixed = formula(W), formula(W_IN), formula(W_OUT)

        # the echo state network (geometry in slides/drawings/esn_network.py)
        self.esn = esn_network()
        self.MIDDLE = 1  # of its three inputs and outputs: the one that the single input or output becomes
        self.x_esn, self.u_esn, self.y_esn = formula(r"\vx(t)"), formula(r"\vu(t)"), formula(r"\vy(t)")
        self.w_esn, self.w_in_esn, self.w_out_esn = formula(W), formula(W_IN), formula(W_OUT)

        self.werbos = text("Werbos 1990")
        self.hochreiter = text("Hochreiter 1991  ·  Bengio, Simard & Frasconi 1994  ·  Pascanu, Mikolov & Bengio 2013")
        self.jaeger = text("Jaeger 2001  ·  Maass, Natschläger & Markram 2002")

    def layout(self):
        look(self.h, self.h_fixed, size=40, color=BLUE, at=(self.FOLDED_X, self.STATE_Y), anchor="center")
        look(self.u, self.u_fixed, size=36, at=(self.FOLDED_X, self.IN_Y + 58), anchor="center")
        look(self.y, self.y_fixed, size=36, at=(self.FOLDED_X, self.OUT_Y - 56), anchor="center")
        look(self.w, self.w_fixed, size=36, at=(self.FOLDED_X + 170, self.STATE_Y), anchor="center")
        look(self.w_in, self.w_in_fixed, size=36, at=(self.FOLDED_X - 52, self.IN_Y - 68), anchor="center")
        look(self.w_out, self.w_out_fixed, size=36, at=(self.FOLDED_X - 58, self.OUT_Y + 74), anchor="center")
        look(self.w_in_t, size=36, at=(self.STEP_X[0] - 46, self.IN_Y - 72), anchor="center")
        look(self.w_out_t, size=36, at=(self.STEP_X[0] - 52, self.OUT_Y + 78), anchor="center")
        look(self.y, self.y_fixed, self.w_out_fixed, color=ORANGE)
        look(self.w_fixed, self.w_in_fixed, color=MUTED)

        for k, x in enumerate(self.STEP_X):
            look(self.hs[k], size=28, color=BLUE, at=(x, self.STATE_Y), anchor="center")
            look(self.us[k], size=30, at=(x, self.IN_Y + 46), anchor="center")
            look(self.ys[k], size=30, color=ORANGE, at=(x, self.OUT_Y - 46), anchor="center")
        for symbol, x in zip(self.ws, self.net.unrolled.chain_x):
            look(symbol, size=36, at=(x - 3, self.STATE_Y - 30), anchor="center")
        look(self.dots, size=40, at=(self.DOTS_X, self.STATE_Y), anchor="center")
        look(self.time_label, size=30, color=CAPTION, at=(self.STEP_X[-1] + 72, self.TIME_Y))
        look(self.loss_symbol, size=36, at=(self.LOSS_X, self.LOSS_Y), anchor="center")
        look(self.loss_label, size=30, color=INK, at=(self.LOSS_X + 43, self.LOSS_Y))
        look(self.norm, size=28, color=RED, at=(self.STEP_X[0] - 62, self.BARS_Y - 42), anchor="right")

        look(self.u_esn, size=40, at=self.esn.label_at.u, anchor="center")
        look(self.x_esn, size=40, color=BLUE, at=self.esn.label_at.x, anchor="center")
        look(self.y_esn, size=40, color=ORANGE, at=self.esn.label_at.y, anchor="center")
        look(self.w_in_esn, size=40, color=MUTED, at=self.esn.label_at.W_in, anchor="center")
        look(self.w_esn, size=40, color=MUTED, at=self.esn.label_at.W, anchor="center")
        look(self.w_out_esn, size=40, color=ORANGE, at=self.esn.label_at.W_out, anchor="center")

        look(self.werbos, self.hochreiter, self.jaeger, size=26, color=CAPTION, at=(120, 972))
        group(
            *(self.h, self.u, self.y, self.w, self.w_in, self.w_out),
            *(
                *self.hs,
                *self.us,
                *self.ys,
                *self.ws,
                self.w_in_t,
                self.w_out_t,
                self.dots,
                self.time_label,
                self.loss_label,
            ),
            *(self.h_fixed, self.u_fixed, self.y_fixed, self.w_fixed, self.w_in_fixed, self.w_out_fixed),
            *(self.x_esn, self.u_esn, self.y_esn, self.w_esn, self.w_in_esn, self.w_out_esn),
        ).set_z_index(5)
        self.loss.set_z_index(3)

    def script(self):
        # The recurrent network appears piece by piece: state h, input u with W_in, the loop W, output y with W_out;
        # then a pulse runs through it.
        self.start(seconds=2.5, autoplay=False)


        self.play(0.315, grow_from_centre(self.folded.state), show(self.h))
        self.play(0.315, grow_from_centre(self.folded.input), draw(self.folded.arrow_in), show(self.u, self.w_in))
        self.play(0.315, draw(self.folded.loop), show(self.w))
        self.play(
            0.315,
            grow_from_centre(self.folded.output),
            draw(self.folded.arrow_out),
            show(self.y, self.w_out),
            show(self.werbos),
        )
        self.play(1.035, each_frame(self.net.pulse, self.net.run_pulse, rate=linear))
        self.hide_now(self.net.pulse)


        # The loop opens into a chain, one copy of the state per time step, all with the same W; the outputs are
        # joined to the loss.
        self.click("unrolled", seconds=1.6, autoplay=True)


        # the folded network unrolls (times in beats)
        self.play(
            1,
            *spread(self.folded.state, self.unrolled.state, self.KEPT),
            *spread(self.folded.input, self.unrolled.input, self.KEPT),
            *spread(self.folded.output, self.unrolled.output, self.KEPT),
            *spread(self.folded.arrow_in, self.unrolled.arrow_in, self.KEPT),
            *spread(self.folded.arrow_out, self.unrolled.arrow_out, self.KEPT),
            *spread(self.folded.loop, self.unrolled.chain, self.KEPT),
            reshape(self.w, self.ws[self.KEPT]),
            reshape(self.w_in, self.w_in_t),
            reshape(self.w_out, self.w_out_t),
            *[show(symbol, after=15 / self.UNROLLING) for symbol in (*self.hs, *self.us, *self.ys, *self.other_ws)],
            draw(self.unrolled.time, after=9 / self.UNROLLING),
            show(self.time_label, after=20 / self.UNROLLING),
            show(self.dots, after=16 / self.UNROLLING),
            hide(self.h, self.u, self.y, time=8 / self.UNROLLING),
        )
        self.play(0.405, *[draw(m) for m in self.unrolled.to_loss], show(self.loss, scale=0.9), show(self.loss_label))


        # The gradient travels back along the chain, with a bar for its norm at every step: first it vanishes (the
        # bars shrink), then it explodes (they grow).
        self.click("gradient", seconds=3.3, autoplay=True)


        self.play(0.315, hide(self.werbos), show(self.hochreiter), draw(self.bars_line), show(self.norm))
        self.play(*travel_back(self.vanishing, speed=1))
        self.pause(0.675)
        self.play(0.225, hide(*self.vanishing.arcs, *self.vanishing.bars))
        self.play(*travel_back(self.exploding, speed=1))


        # W and W_in turn grey (fixed at random) and the chain folds back into one network; the state then swells into
        # the echo state network, where only the readout is trained.
        self.click("esn", seconds=2.6, autoplay=True)


        self.play(
            0.405,
            hide(*self.exploding.arcs, *self.exploding.bars, self.norm, self.bars_line, self.hochreiter),
            show(self.jaeger),
            *[into(a, fixed) for a, fixed in zip(self.unrolled.chain, self.net.fixed_chain)],
            *[into(a, fixed) for a, fixed in zip(self.unrolled.arrow_in, self.net.fixed_in)],
            restyle(*self.ws, self.w_in_t, color=MUTED),
        )
        self.play(
            *gather(self.unrolled.state, self.refolded.state, self.KEPT, time=0.9),
            *gather(self.unrolled.input, self.refolded.input, self.KEPT, time=0.9),
            *gather(self.unrolled.output, self.refolded.output, self.KEPT, time=0.9),
            *gather(self.unrolled.arrow_in, self.refolded.arrow_in, self.KEPT, time=0.9),
            *gather(self.unrolled.arrow_out, self.refolded.arrow_out, self.KEPT, time=0.9),
            *gather(self.unrolled.chain, self.refolded.loop, self.KEPT, time=0.9),
            reshape(self.ws[self.KEPT], self.w_fixed, time=0.9),
            reshape(self.w_in_t, self.w_in_fixed, time=0.9),
            reshape(self.w_out_t, self.w_out_fixed, time=0.9),
            hide(*self.hs, *self.other_ws, time=0.315),
            hide(self.dots, *self.us, *self.ys, self.unrolled.time, self.time_label, time=0.36),
            hide(self.loss, self.loss_label, *self.unrolled.to_loss[::-1], time=0.405),
            show(self.h_fixed, self.u_fixed, self.y_fixed, after=0.54, time=0.36),
        )
        self.pause(0.12)
        # the state inflates to the blob of the network, which fills with nodes and edges (times in beats)
        self.play(
            1,
            reshape(self.refolded.state, self.esn.blob, time=38 / self.INFLATING),
            *spread(
                self.refolded.input, self.esn.input_nodes, self.MIDDLE, keep_at_back=False, time=38 / self.INFLATING
            ),
            *spread(
                self.refolded.output, self.esn.output_nodes, self.MIDDLE, keep_at_back=False, time=38 / self.INFLATING
            ),
            hide(
                self.h_fixed,
                self.u_fixed,
                self.y_fixed,
                self.w_fixed,
                self.w_in_fixed,
                self.w_out_fixed,
                time=12 / self.INFLATING,
            ),
            hide(self.refolded.loop, self.refolded.arrow_in, self.refolded.arrow_out, time=14 / self.INFLATING),
            show(
                self.x_esn,
                self.u_esn,
                self.y_esn,
                self.w_esn,
                self.w_in_esn,
                self.w_out_esn,
                after=30 / self.INFLATING,
                time=18 / self.INFLATING,
            ),
            grow_one_by_one(self.esn.nodes, lag=0.03, after=20 / self.INFLATING, time=26 / self.INFLATING),
            draw_one_by_one(self.esn.recurrent, lag=0.02, after=25 / self.INFLATING, time=26 / self.INFLATING),
            draw_one_by_one(self.esn.inputs, lag=0.03, after=30 / self.INFLATING, time=20 / self.INFLATING),
            draw_one_by_one(self.esn.readout, lag=0.03, after=35 / self.INFLATING),
        )

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] ▸ (your remark on neural networks)

                The machine-learning way to model dynamics is the recurrent neural network: a hidden state h that feeds
                back on itself through W, is driven by the input and is read out to an output. It is trained by
                backpropagation through time, introduced by Werbos.
            """,
            unrolled="""
                [c1] Backpropagation through time unrolls the network: one copy of the hidden state per time step, all
                sharing the same weights. Inputs u(t), u(t+1), … enter one per step, outputs y(t), y(t+1), … leave one per
                step, and the loss sums the errors over all of them.
            """,
            gradient="""
                [c2] The gradient that reaches an early state through the chain is a product of one Jacobian per step —
                the bars are the norm of that product. If the Jacobians contract, the signal vanishes and long
                dependencies cannot be learned; if they expand, it explodes and training becomes unstable. Hochreiter
                found this in 1991, Bengio, Simard and Frasconi independently in 1994, and Pascanu, Mikolov and Bengio
                analysed both regimes in 2013.
            """,
            esn="""
                [c3] The echo state network takes a radical step: fix the input and recurrent weights at random and train
                only the readout. That is the echo state network of Jaeger, in 2001, and independently the liquid state
                machine of Maass and colleagues. Training becomes one linear regression, with no gradients through time.
                Echo state networks are the model of this thesis; from here on the reservoir state is called x(t).
            """,
        )
        self.bridge("Here is the model.")


class EchoStateNetworks(Slide):
    title = "Echo state networks"

    def objects(self):
        self.smoother = lambda x: smooth(smooth(x))  # softer start and end

        # the network (geometry in slides/drawings/esn_network.py)
        self.SMALL = dict(at=(120, 182), scale=0.57)  # top left corner and scale of the small network
        self.net = esn_network(small_at=self.SMALL["at"], small_scale=self.SMALL["scale"])
        self.u, self.x, self.y = formula(r"\vu(t)"), formula(r"\vx(t)"), formula(r"\vy(t)")
        self.W_in, self.W, self.W_out = formula(r"\W_{\mathrm{in}}"), formula(r"\W"), formula(r"\W_{\mathrm{out}}")
        self.citation = text("Jaeger 2001  ·  Maass, Natschläger & Markram 2002")

        # the same, on the small network at the top left (its nodes are painted with the trained states)
        self.PLOT_X, self.PLOT_Y, self.MIDDLE_Y = (
            (150, 700),
            (625, 915),
            755,
        )  # plot of u(t): left and right, top and axis, zero of u
        self.Z_X, self.D_X, self.ROWS_Y = (
            1100,
            1590,
            335,
        )  # left sides of the matrices, height of their first row; the labels follow
        self.train = esn_training(
            plot_x=self.PLOT_X,
            plot_y=self.PLOT_Y,
            middle_y=self.MIDDLE_Y,
            amplitude=44,
            Z_x=self.Z_X,
            D_x=self.D_X,
            first_row=self.ROWS_Y,
            row_step=68,
        )
        self.u_small, self.x_small, self.y_small = formula(r"\vu(t)"), formula(r"\vx(t)"), formula(r"\vy(t)")
        self.W_in_small, self.W_small, self.W_out_small = (
            formula(r"\W_{\mathrm{in}}"),
            formula(r"\W"),
            formula(r"\W_{\mathrm{out}}"),
        )
        self.W_in_accent, self.W_accent = formula(r"\W_{\mathrm{in}}"), formula(r"\W")
        (
            self.blob_small,
            self.recurrent_small,
            self.inputs_small,
            self.input_small,
            self.readout_small,
            self.output_small,
        ) = [
            small(part, **self.SMALL)
            for part in (
                self.net.blob,
                self.net.recurrent,
                self.net.inputs,
                self.net.input_nodes,
                self.net.readout,
                self.net.output_nodes,
            )
        ]
        self.nodes_small = paint(small(self.net.nodes, **self.SMALL), self.train.last)
        self.feedback = formula(r"\hat{\vu}(t+\Delta t)=\vy(t)")

        # training: plot of u(t), rows of Z and D (slides/drawings/esn_training.py)
        self.t, self.T0, self.u_plot, self.y_plot = formula("t"), formula("T_0"), formula(r"\vu(t)"), formula(r"\vy(t)")
        self.T_train = formula(r"T_{\text{train}}")
        self.Z, self.Z_dots, self.D, self.D_dots = (
            formula(r"\mathbf{Z}"),
            formula(r"\vdots"),
            formula(r"\mathbf{D}"),
            formula(r"\vdots"),
        )
        self.Z_rows = [
            formula(rf"\vx({at})^{{\!\top}}") for at in ("t", r"t{+}\Delta t", r"t{+}2\Delta t", r"t{+}3\Delta t")
        ]
        self.D_rows = [
            formula(rf"\vu({at})^{{\!\top}}")
            for at in (r"t{+}\Delta t", r"t{+}2\Delta t", r"t{+}3\Delta t", r"t{+}4\Delta t")
        ]
        self.ridge = formula(
            W_out=r"\W_{\mathrm{out}}",
            eq="=",
            D=r"\mathbf{D}^{\!\top}",
            Z=r"\mathbf{Z}",
            open=r"\,\big(",
            Zt=r"\mathbf{Z}^{\!\top}",
            Z2=r"\mathbf{Z}",
            plus="+",
            beta=r"\beta",
            I=r"\mathbf{I}",
            close=r"\big)^{-1}",
        )

        # the model
        self.esn_name, self.leaky_name = text("Echo state network"), text("Leaky integrator")
        TANH = dict(
            tanh=r"\tanh\!\big(",
            W_in=r"\W_{\mathrm{in}}\,",
            u=r"\vu(t)",
            plus="+",
            W=r"\W\,",
            previous=r"\vx(t-\Delta t)",
            close=r"\big)",
        )
        self.esn = formula(x=r"\vx(t)", eq="=", **TANH)
        self.leaky = formula(
            x=r"\vx(t)",
            eq="=",
            one_minus="(1-",
            alpha=r"\alpha",
            end=r")\,",
            kept=r"\vx(t-\Delta t)",
            plus_new="+",
            alpha_new=r"\alpha\,",
            **TANH,
        )
        self.leaky_new = [
            self.leaky.one_minus,
            self.leaky.alpha,
            self.leaky.end,
            self.leaky.kept,
            self.leaky.plus_new,
            self.leaky.alpha_new,
        ]
        self.readout = formula(y=r"\vy(t)", eq="=", W_out=r"\W_{\mathrm{out}}\,", x=r"\vx(t)")
        self.W_def = formula(W=r"\W", eq="=", rho=r"\rho", W0=r"\,\W_0/\rho(\W_0)")
        self.W_in_def = formula(
            W_in=r"\W_{\mathrm{in}}", eq="=", sigma=r"\sigma_{\mathrm{in}}", raw=r"\,\widetilde{\W}_{\mathrm{in}}"
        )

        # the right panels (slides/drawings/esn_panel.py)
        PANEL = dict(at=(1250, 200), width=560)  # top left corner and width of all of them
        self.esn_side = esn_panel(**PANEL, reference="Jaeger 2001, GMD Report 148")
        self.leak_side = esn_panel(
            **PANEL, reference="Jaeger, Lukoševičius, Popovici & Siewert 2007, Neural Networks 20"
        )
        self.radius_side = esn_panel(r"Spectral radius $\rho$", **PANEL, plot="spectrum")
        self.scaling_side = esn_panel(
            r"Input scaling $\sigma_{\mathrm{in}}$ and the echo state property",
            **PANEL,
            plot="tanh",
            reference="Yildiz, Jaeger & Kiebel 2012, Neural Networks 35",
        )
        self.topology_side = esn_panel("Reservoir topology", **PANEL, plot="graphs")
        self.parameters_side = esn_panel(
            "Parameters",
            **PANEL,
            symbols=[
                (r"$\rho$", "spectral radius", GREEN),
                (r"$\sigma_{\mathrm{in}}$", "input scaling", GOLD),
                (r"$\alpha$", "leak rate", PLUM),
                (r"$\beta$", "ridge regularization", RED),
                (r"$N,\ p$", "size, connection density", SLATE),
            ],
            small_print=[
                r"$[\W_0]_{ij}\sim\mathcal{U}[-1,1]$ with probability $p$, scaled to $\rho$",
                r"$[\widetilde{\W}_{\mathrm{in}}]_{ij}\sim\mathcal{U}[-1,1]$, scaled by $\sigma_{\mathrm{in}}$",
            ],
        )

    def layout(self):
        look(self.u, self.x, self.y, self.W_in, self.W, self.W_out, size=40)
        look(
            self.u_small,
            self.x_small,
            self.y_small,
            self.W_in_small,
            self.W_small,
            self.W_out_small,
            self.W_in_accent,
            self.W_accent,
            size=40,
        )
        look(self.u, self.u_small, at=self.net.label_at.u, anchor="center")
        look(self.x, self.x_small, at=self.net.label_at.x, anchor="center", color=BLUE)
        look(self.y, self.y_small, at=self.net.label_at.y, anchor="center", color=ORANGE)
        look(self.W_in, self.W_in_small, self.W_in_accent, at=self.net.label_at.W_in, anchor="center")
        look(self.W, self.W_small, self.W_accent, at=self.net.label_at.W, anchor="center")
        look(self.W_in, self.W, color=MUTED)
        look(self.W_in_small, self.W_small, color=INK)
        look(self.W_out, self.W_out_small, at=self.net.label_at.W_out, anchor="center", color=ORANGE)
        group(self.u, self.x, self.y, self.W_in, self.W, self.W_out).set_z_index(5)
        group(
            self.u_small,
            self.x_small,
            self.y_small,
            self.W_in_small,
            self.W_small,
            self.W_out_small,
            self.W_in_accent,
            self.W_accent,
        ).set_z_index(5)
        look(self.citation, size=26, color=CAPTION, at=(120, 972))

        # the same, on the small network at the top left
        to_small(
            *(
                self.u_small,
                self.x_small,
                self.y_small,
                self.W_in_small,
                self.W_small,
                self.W_out_small,
                self.W_in_accent,
                self.W_accent,
            ),
            **self.SMALL,
            label_scale=0.75,  # of their 40 px
        )
        accent_label(self.W_in_accent, GREEN)
        accent_label(self.W_accent, GREEN)
        look(self.feedback, size=34, color=ORANGE, at=(1120, 230), anchor="center")

        look(self.t, size=30, color=MUTED, at=(self.PLOT_X[1] + 46, self.PLOT_Y[1]), anchor="center")
        look(self.T0, size=30, color=MUTED, at=(self.train.washout_x, self.PLOT_Y[0] - 22), anchor="center")
        look(self.T_train, size=30, color=BLUE, at=(self.train.train_x, self.PLOT_Y[0] - 22), anchor="center")
        look(self.u_plot, size=34, at=(self.PLOT_X[1] + 70, self.MIDDLE_Y - 34), anchor="center")
        look(self.y_plot, size=34, color=ORANGE, at=(self.PLOT_X[1] + 70, self.MIDDLE_Y + 34), anchor="center")
        look(self.Z, size=38, at=(self.Z_X + 225, self.ROWS_Y - 55), anchor="center")
        look(self.D, size=38, at=(self.D_X + 22.5, self.ROWS_Y - 55), anchor="center")
        look(self.Z_dots, size=36, color=MUTED, at=(self.Z_X + 225, self.train.row_y(4)), anchor="center")
        look(self.D_dots, size=36, color=MUTED, at=(self.D_X + 21.5, self.train.row_y(4)), anchor="center")
        for k in range(4):
            look(self.Z_rows[k], size=30, color=BLUE, at=(self.Z_X - 18, self.train.row_y(k)), anchor="right")
            look(self.D_rows[k], size=30, at=(self.D_X + 61, self.train.row_y(k)))
        look(self.ridge, size=40, at=(1350, 830), anchor="center")
        look(self.ridge.W_out, color=ORANGE)

        look(self.esn_name, self.leaky_name, size=30, weight=SEMIBOLD, color=BLUE, at=(120, 628))
        look(self.esn, self.leaky, at=(120, 690))
        look(self.readout, at=(120, 756))
        look(self.W_def, at=(120, 846))
        look(self.W_in_def, at=(120, 906))
        look(self.readout.W_out, color=ORANGE)
        look(self.W_def.W, self.W_def.rho, self.W_in_def.W_in, color=GREEN)
        look(self.W_in_def.sigma, color=GOLD)

    def script(self):
        # The network shrinks to the top left; below it the driving data u(t), and on the right the states are stacked
        # as the rows of Z.
        self.start(seconds=1.0, autoplay=True)


        self.show_now(
            self.net.blob,
            self.net.recurrent,
            self.net.inputs,
            self.net.readout,
            self.net.nodes,
            self.net.input_nodes,
            self.net.output_nodes,
        )
        self.show_now(self.u, self.x, self.y, self.W_in, self.W, self.W_out, self.citation)

        # the network shrinks to the top left; plot of u(t) and rows of Z
        self.play(
            into(self.net.blob, self.blob_small, time=0.81),
            into(self.net.recurrent, self.recurrent_small, time=0.81),
            into(self.net.inputs, self.inputs_small, time=0.81),
            into(self.net.input_nodes, self.input_small, time=0.81),
            into(self.net.nodes, self.nodes_small, time=0.81),
            into(self.u, self.u_small, time=0.81),
            into(self.x, self.x_small, time=0.81),
            into(self.W_in, self.W_in_small, time=0.81),
            into(self.W, self.W_small, time=0.81),
            hide(self.net.readout, self.net.output_nodes, self.y, self.W_out, self.citation, time=0.36),
            show(self.train.plot, self.t, self.T0, self.T_train, self.u_plot, after=0.405, time=0.405, rate=self.smoother),
            show(
                self.train.Z.rows,
                *self.Z_rows,
                self.train.Z.brackets,
                self.Z,
                self.Z_dots,
                after=0.405,
                time=0.405,
                rate=self.smoother,
            ),
        )


        # The targets fill D; ridge regression gives W_out; the output nodes appear in the network and the trained
        # output is traced over the data.
        self.click("readout", seconds=2.0, autoplay=True)


        self.play(
            0.45, grow_row_by_row(self.train.D.rows, self.D_rows), show(self.D, self.D_dots, self.train.D.brackets)
        )
        self.play(0.36, show(*self.ridge[1:]))
        self.play(
            0.405,
            show(self.ridge.W_out, scale=1.15),
            draw_one_by_one(self.readout_small, lag=0.02),
            grow_one_by_one(self.output_small, lag=0.15, rate=smooth),
            show(self.y_small, self.W_out_small),
        )
        self.play(draw(self.train.fit, steady=True, time=0.72), show(self.y_plot, time=0.27))


        # The training leaves; the output is fed back as the input (the loop is drawn) and pulses go round it for two
        # steps.
        self.click("closed_loop", seconds=3.5, autoplay=True)


        self.play(
            1,
            hide(self.train.plot, self.t, self.T0, self.T_train, self.u_plot, self.train.fit, self.y_plot, time=0.32),
            hide(self.train.Z.rows, *self.Z_rows, self.train.Z.brackets, self.Z, self.Z_dots, time=0.32),
            hide(self.train.D.rows, *self.D_rows, self.train.D.brackets, self.D, self.D_dots, self.ridge, time=0.32),
            draw_one_by_one(self.net.loop.right, lag=0.3, time=0.16),
            draw_one_by_one(self.net.loop.bus, lag=1, rate=linear, after=0.16, time=0.56),
            draw_one_by_one(self.net.loop.left, lag=0.3, overall=smooth, after=0.72),
            show(self.net.loop.tips, after=0.72, rate=self.smoother),
            restyle(self.net.input_nodes, color=ORANGE, after=0.72, rate=self.smoother),
            show(self.feedback, shift=(0, 8), after=0.72, rate=self.smoother),
        )
        # two steps on their own: the pulses go round the loop, the input and output nodes blink as they pass
        for before, now in ((self.train.last, self.train.closed[0]), self.train.closed):
            self.play(
                each_frame(self.net.pulses, self.net.step(before, now), time=1.17, rate=linear),
                restyle(*self.net.input_nodes, scale=1.22, after=0.405, time=0.18, rate=there_and_back),
                restyle(*self.output_small, scale=1.22, after=0.99, time=0.18, rate=there_and_back),
            )


        # The loop leaves; the equations of the ESN are written: x from tanh of input plus recurrence, y linear in x.
        self.click("equations", seconds=1.0, autoplay=True)


        self.play(
            hide(
                self.net.loop.right, self.net.loop.bus, self.net.loop.left, self.net.loop.tips, self.feedback, time=0.27
            ),
            restyle(self.net.input_nodes, color=INK, time=0.27),
            show(self.esn_name, shift=(10, 0), after=0.135, time=0.36),
            write_together(self.esn, self.readout, after=0.225, time=0.63),
            show(self.esn_side, after=0.45, time=0.36),
        )


        # The tanh equation becomes the leaky one: the (1 - alpha) x(t) term and alpha appear; the leak is drawn as
        # rings on the nodes.
        self.click("leak", seconds=1.0, autoplay=True)


        self.play(
            *[reshape(getattr(self.esn, name), getattr(self.leaky, name), time=0.9) for name in self.esn.names],
            show(*self.leaky_new, rise=6, after=0.315, time=0.585),
            hide(self.esn_side, time=0.27),
            show(self.leak_side, time=0.27),
            hide(self.esn_name, time=0.315),
            show(self.leaky_name, after=0.315, time=0.405),
            draw_one_by_one(self.net.rings, lag=0.02, time=0.9),
        )


        # W turns green in the equation and in the network; below, its definition by the spectral radius rho; at the
        # side, the spectrum.
        self.click("spectral_radius", seconds=1.0, autoplay=True)


        self.play(
            restyle(self.leaky.W, color=GREEN, time=0.9),
            show(self.W_def, rise=6, after=0.315, time=0.585),
            into(self.W, self.W_accent, time=0.36),
            recolor_lines(self.net.recurrent, color=GREEN, width=2, time=0.36),
            hide(self.leak_side, time=0.27),
            show(self.radius_side, time=0.27),
        )


        # W_in turns green in the equation and in the network; its definition with sigma_in appears; at the side,
        # saturation of tanh.
        self.click("input_scaling", seconds=1.0, autoplay=True)


        self.play(
            restyle(self.leaky.W_in, color=GREEN, time=0.9),
            show(self.W_in_def, rise=6, after=0.315, time=0.585),
            into(self.W_in, self.W_in_accent, time=0.36),
            recolor_lines(self.net.inputs, color=GREEN, width=2.6, time=0.36),
            hide(self.radius_side, time=0.27),
            show(self.scaling_side, time=0.27),
        )


        # The edges of W get arrows: W read as a directed graph; at the side, examples of topologies.
        self.click("topology", seconds=1.0, autoplay=True)


        self.play(
            1,
            hide(self.net.recurrent, time=1 / 3),
            draw_one_by_one(self.net.arrows, lag=0.02),
            hide(self.scaling_side, time=0.25),
            show(self.topology_side, time=0.25),
        )


        # alpha is coloured too, the definitions of W and W_in fade up and the list of all parameters takes the side.
        self.click("parameters", seconds=1.0, autoplay=True)


        self.play(
            0.81,
            restyle(self.leaky.alpha, self.leaky.alpha_new, color=PLUM),
            # fade_up(self.W_def, self.W_in_def, time=0.55),
            hide(self.topology_side, time=1 / 3),
            show(self.parameters_side, time=1 / 3),
        )

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] In an echo state network the data u(t) drive a large network of tanh units through fixed random input
                weights W_in, coupled by a fixed random recurrent matrix W, so the state x(t) carries a fading echo of the
                recent input. Training is teacher forcing: the true data u(t), plotted below the network, drive the
                reservoir. The first T₀ steps are discarded — the washout, while the reservoir forgets its arbitrary
                initial state; how long that takes is the first problem of this thesis. After that, each step writes the
                state as one row, x(t), x(t+Δt) and so on; stacked, the rows form the matrix Z.
            """,
            readout="""
                [c1] The targets, the next inputs u(t+Δt), u(t+2Δt) and so on, fill D in the same way. The readout is one
                ridge regression: W_out equals D transposed Z times the inverse of Z transposed Z plus β times the
                identity. A single linear solve, no gradient descent. On the left, the trained readout y(t), in orange,
                lies on the data.
            """,
            closed_loop="""
                [c2] To forecast, the output is fed back as the next input. The trained network becomes an autonomous
                dynamical system which, if training succeeded, shadows the system that generated the data.
            """,
            equations="""
                [c3] In equations. This is the formulation of Jaeger's 2001 report: the new state is the tanh of the input
                term plus the recurrent term, and the output is linear in the state. Several variants followed.
            """,
            leak="""
                [c4] The leaky integrator of Jaeger, Lukoševičius, Popovici and Siewert blends the previous state with the
                new one through the leak rate α. Each unit becomes a low-pass filter with a time constant of about one
                over α steps, which lets the time scale of the reservoir be matched to the time scale of the data. This
                leaky network with a linear readout is the model of this thesis.
            """,
            spectral_radius="""
                [c5] W itself is a random sparse matrix rescaled to a chosen spectral radius ρ, the largest modulus of its
                eigenvalues. On the right, the eigenvalues of a real 300-node matrix at ρ = 0.9, all inside the circle of
                radius ρ. Without input and without leak, the linearised state decays like ρ to the n, so an echo lasts
                about minus one over ln ρ steps — ten steps at 0.9, a hundred at 0.99. The leak stretches this further:
                the factor per step becomes one minus α·(1 − ρ), closer to one than ρ, so the echo lasts about one over
                α(1 − ρ) steps. The spectral radius sets how long the reservoir remembers.
            """,
            input_scaling="""
                [c6] The input weights are uniform on minus one to one, scaled by σ_in, the input scaling. For a long time
                ρ < 1 was treated as the condition for the echo state property — that the state becomes a function of the
                input history alone. Yildiz, Jaeger and Kiebel showed that this is a misconception: ρ < 1 is neither
                necessary nor sufficient, because the echo state property belongs to the reservoir together with its
                input. Strong drive pushes the units into saturation, where tanh is flat; on the right are the
                pre-activations of a driven reservoir at small and at large σ_in, and the mean slope of tanh drops from
                0.99 to 0.59. Saturation contracts the dynamics, so a reservoir with ρ above one can still forget its
                initial state, if it is driven hard enough.
            """,
            topology="""
                [c7] Read W as the weighted adjacency matrix of a directed graph and the choice of reservoir becomes a
                choice of network: random graphs, the deterministic cycle of Rodan and Tiňo, small-world and scale-free
                networks have all been studied. I explored several of them; the reference construction in this thesis is
                the plain one — each entry nonzero with probability p, its weight uniform on minus one to one, and the
                matrix rescaled to ρ. Which edges exist turns out to matter for the transient, and that brings one
                specific topology back in part one.
            """,
            parameters="""
                [c8] These are the parameters from here on: ρ, σ_in, α, β, and the size and density N and p; above them,
                how W and W_in are drawn.
            """,
        )
        self.bridge("Three choices are hidden in every such experiment.")


class OpenProblems(Slide):
    title = "Open problems"

    def objects(self):
        self.sync = SimpleNamespace(
            picture=plot("figures/gaps.py", "sync"),
            bar=accent("transient"),
            heading=label("1 · Synchronization time"),
            body=label("Behavior of the synchronization time and its sensitivity to the usual reservoir parameters"),
            part=label("Part 1 · transient times and topology"),
        )
        self.discretisation = SimpleNamespace(
            picture=plot("figures/gaps.py", "sampling"),
            bar=accent("sagitta"),
            heading=label("2 · Time discretization"),
            body=label(
                "Choice of the sampling step Δt for a fair comparison of valid prediction times across chaotic systems"
            ),
            part=label("Part 2 · the sagitta criterion"),
        )
        self.metric = SimpleNamespace(
            picture=plot("figures/gaps.py", "vpt"),
            bar=accent("efh"),
            heading=label("3 · Evaluation metric"),
            body=label("A metric that measures the forecast horizon and its fit for parameter optimization."),
            part=label("Part 3 · the Expected Forecast Horizon"),
        )
        self.integration = SimpleNamespace(
            bar=accent("hpo"),
            heading=label("4 · Integration"),
            body=label("A comprehensive process integrating all the previous parts into a library and an optimization module that combines the results to maximize the forecast horizon"),
            part=label("Part 4 · hyperparameter optimization"),
        )

    def layout(self):
        for x, problem, color in (
            (100, self.sync, GREEN),
            (700, self.discretisation, ORANGE),
            (1300, self.metric, PLUM),
        ):
            look(problem.picture, at=(x, 190), w=520)
            look(problem.bar, at=(x, 545))
            look(problem.heading, at=(x, 561), w=540, size=29, color=color, font="demi")
            look(problem.body, at=(x, 610), w=520, size=24)
            look(problem.part, at=(x, 730), w=520, size=22, color=color, font="medium")

        look(self.integration.bar, at=(100, 838))
        look(self.integration.heading, at=(100, 854), w=420, size=29, color=RED, font="demi")
        look(self.integration.body, at=(420, 858), w=1400, size=24)
        look(self.integration.part, at=(420, 936), w=1400, size=22, color=RED, font="medium")

    def script(self):

        self.start(autoplay=True)

        self.click("synchronisation")

        self.add(self.sync.picture, self.sync.bar, self.sync.heading, self.sync.body, self.sync.part)


        self.click("discretisation")


        self.add(
            self.discretisation.picture,
            self.discretisation.bar,
            self.discretisation.heading,
            self.discretisation.body,
            self.discretisation.part,
        )


        self.click("metric")


        self.add(self.metric.picture, self.metric.bar, self.metric.heading, self.metric.body, self.metric.part)


        self.click("integration")


        self.add(self.integration.bar, self.integration.heading, self.integration.body, self.integration.part)

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] Three choices sit inside every forecasting experiment with an echo state network, and none of them
                had been studied systematically. The first is the synchronisation time: how long the washout must be, and
                how it depends on the spectral radius, the size, the density and the leak. In ensembles of random
                reservoirs it is heavy-tailed: most synchronise quickly, a few take far longer. In this ensemble of forty
                reservoirs driven by the logistic map the median is 83 steps, five take more than 200, and one has not
                synchronised after a thousand.
            """,
            discretisation="""
                [c1] The second is the sampling step. A continuous system has to be discretised before it is fed to a
                reservoir, and the same Lorenz trajectory sampled at Δt = 0.022 and at Δt = 0.12 are very different tasks:
                in one the samples follow the curve closely, in the other consecutive samples cut across the loops. Most
                studies take a round number or a precedent, so valid prediction times of different systems, or of the same
                system in different papers, cannot be compared unless Δt is chosen by a common criterion. You will see
                these two pictures again in part two.
            """,
            metric="""
                [c2] The third is the score. The valid prediction time is the first crossing of a threshold. When the
                error hovers near τ, a tiny change in the model moves that crossing a long way: here a five per cent
                change of the ridge parameter moves the valid prediction time from 5.7 to 10.5 Lyapunov times. I picked
                this case as the worst of a scan — usually the two agree — but it can happen at every crossing. As a score
                it is noisy, and as the objective of an optimiser it is discontinuous.
            """,
            integration="""
                [c3] The fourth contribution puts the three answers together: a library and an optimisation pipeline that
                sample the system at a principled step, build and wash out the reservoir correctly, score forecasts
                smoothly, and let an optimiser maximise the forecast horizon.
            """,
        )
        self.bridge("All of it is implemented in two libraries.")


class Software(Slide):
    title = "Software"

    def objects(self):
        self.resdag = SimpleNamespace(
            logo=image("F_resdag_logo.png"),
            name=label("ResDAG"),
            tag=label("Reservoir computing for PyTorch"),
            features=bullets(
                "PyTorch modules throughout, on CPU or GPU",
                "Architectures composed as directed acyclic graphs",
                "Algebraic readouts (ridge, Cholesky, CG, SVD, RLS) or gradient training, BPTT included",
                "Optuna optimization with the tree-structured Parzen estimator",
                "Expected Forecast Horizon as metric and objective",
                dot=INK,
            ),
            links=[
                label("github.com/El3ssar/ResDAG"),
                label("el3ssar.github.io/ResDAG"),
                label("DOI 10.5281/zenodo.18236953"),
            ],
        )
        self.tsdynamics = SimpleNamespace(
            logo=image("F_tsdynamics_logo.png"),
            name=label("TSDynamics"),
            tag=label("Dynamical systems in Python"),
            features=bullets(
                "177 built-in systems: flows, maps, delay and stochastic systems",
                "Equations written once, integrated by a native Rust engine",
                "Lyapunov spectra, attractors, basins, Poincaré sections",
                "Trajectories and Lyapunov exponents used throughout this thesis",
                dot=INK,
            ),
            links=[
                label("github.com/El3ssar/TSDynamics"),
                label("el3ssar.github.io/TSDynamics"),
            ],
        )

    def layout(self):
        for x, library in ((140, self.resdag), (1000, self.tsdynamics)):
            look(library.logo, at=(x, 200), w=110)
            look(library.name, at=(x + 140, 206), w=600, size=44, color=INK, font="demi")
            look(library.tag, at=(x + 140, 268), w=620, size=22, color=CAPTION)
            look(library.features, at=(x, 370), w=760, size=23, gap=0.55)
            for i, link in enumerate(library.links):
                look(link, at=(x, 700 + 34 * i), w=760, size=20, color=BLUE, font="medium")

    def script(self):
        self.start()


        for library in (self.resdag, self.tsdynamics):
            self.add(library.logo, library.name, library.tag, library.features, *library.links)

    def speaker_notes(self):
        self.notes(
            """
                [c0] Everything in this thesis runs on two open-source libraries I wrote alongside it. ResDAG builds,
                trains and optimises reservoir models in PyTorch: reservoirs, readouts and transforms are modules composed
                as graphs, readouts are trained by an algebraic solve or by gradient descent, and the Expected Forecast
                Horizon of part three and the Optuna optimisation of part four are part of it. TSDynamics provides the
                dynamical systems — the trajectories, Lyapunov exponents and attractors used throughout. Both are on PyPI
                and documented.
            """,
        )
        self.bridge("With this, part one.")
        self.not_spoken("""
            ResDAG: PyPI 6.0.0 (thesis runs used 5.0.2); Zenodo DOI 10.5281/zenodo.18236953. TSDynamics: 177 built-in
            systems, Rust integration engine. No speed claims (the only validated cross-library benchmark shows ResDAG
            slower than ReservoirPy on CPU).
        """)
