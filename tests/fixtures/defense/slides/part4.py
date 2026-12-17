"""Part 4: the hyperparameter optimisation. Every number in the notes comes from sections/part4_hpo/campaign.py."""

from deck.stage import *
from deck.statics import *
from sections.part4_hpo.campaign import NM, SYS, best, f1, f2, n90, pct, per_sys, share_all, share_top, tmed
from sections.part4_hpo.figures.common import EFHL, TEX_HP
from slides.drawings.axis_label import axis_label, source_line
from slides.drawings.cd_map import cd_map
from slides.drawings.cd_panels import cd_panels, land
from slides.drawings.cd_trials import cd_trials, legend_band, legend_ring, sweep
from slides.drawings.convergence_panels import convergence_panels
from slides.drawings.curved_arrow import draw_arrow
from slides.drawings.formula_lines import centred, equals_at
from slides.drawings.importance_bars import importance_bars
from slides.drawings.node_classes import node_classes
from slides.drawings.search_loop import search_loop
from slides.drawings.toy_search import G_COLOR, N_RANDOM, N_TRIALS, count_trials, toy_search
from slides.drawings.verbs import grow_one_by_one, show_one_by_one
from slides.style import *

section("part4")


class Part4Divider(Divider):
    number = "04"
    title = "Integration"
    question = "How to make it all work **together**?"

    def speaker_notes(self):
        self.notes(
            "Part four: the three tools in one pipeline, with an optimiser on top.",
        )


class Integration(Slide):
    title = "Integration"

    def objects(self):
        SAGITTA_STEP = r"\Delta t_{0}\,\max\{m : S(m) \le \varepsilon\}"
        SOFT_HORIZON = r"\sum_{t}\prod_{k\le t}\sigma\!\left(\frac{\tau-e_k}{\delta}\right)"

        # the three parts, in columns
        self.sagitta_title = text("Sagitta step")
        self.step = formula(dt=r"\Delta t^{*}", eq="=", rhs=SAGITTA_STEP)
        self.reservoir_title = text("Dendrocycle")
        self.core = text("core")
        self.driven = text("driven")
        self.cd = formula(c="c", plus="+", d="d", to=r"\to 1")
        self.gate_title = text("Expected Forecast Horizon")
        self.efh = formula(efh=r"\mathrm{EFH}", eq="=", rhs=SOFT_HORIZON)

        # the loop
        self.reservoir_at, self.optimiser_at = (960, 560), (1212, 672)
        self.drawings = search_loop(  # illustrative
            # centres of the three drawings, in columns
            sagitta_at=(420, 570),
            reservoir_at=self.reservoir_at,
            gate_at=(1500, 566),
            # centres after the click, inside the loop, and how big they are then
            loop_sagitta_at=(400, 414),
            loop_reservoir_at=(930, 392),
            loop_gate_at=(1490, 396),
            loop_scale=0.85,
            arrows_y=392,  # the two upper arrows
            score_from=(1490, 604.5663),  # under the label EFH
            optimiser_at=self.optimiser_at,
            optimiser_radius=54,
        )
        self.columns = self.drawings.columns
        self.loop = self.drawings.loop
        self.arrows = self.drawings.arrows
        self.step_label = formula(dt=r"\Delta t^{*}")
        self.cd_label = formula(c="c", comma=r",\ ", d="d")
        self.efh_label = formula(efh=r"\mathrm{EFH}")
        self.theta_label = formula(theta=r"\theta")
        self.data = text("data")
        self.forecast = text("forecast")
        self.tpe = text("Opt.")
        self.optimiser = group(self.drawings.optimiser, self.tpe)

        self.theta = formula(
            theta=r"\theta",
            eq="=",
            dynamics=r"(\rho,\ \sigma_{\mathrm{in}},\ \alpha,\ \beta,\ ",
            c="c",
            comma1=r",\ ",
            d="d",
            close=")",
        )
        self.loss = formula(loss=r"\mathcal{L}(\theta)", eq="=", minus="-", efh=EFHL, arg=r"(\theta)")

    def layout(self):
        look(self.sagitta_title, size=30, color=ORANGE, weight="MEDIUM", at=(420, 318), anchor="center")
        look(self.reservoir_title, size=30, color=GREEN, weight="MEDIUM", at=(960, 318), anchor="center")
        look(self.gate_title, size=30, color=PLUM, weight="MEDIUM", at=(1500, 318), anchor="center")
        look(self.core, size=23, color=CORE, weight="MEDIUM", at=self.reservoir_at, anchor="center")
        look(self.driven, size=23, color=DRIVEN, weight="MEDIUM", at=self.drawings.driven_at)
        look(self.step, self.cd, self.efh, size=33)
        centred(self.step, x=420, y=796)
        look(self.cd, at=(960, 796), anchor="center")
        centred(self.efh, x=1500, y=796)

        look(self.step_label, size=34, at=(400, 570), anchor="center")
        look(self.cd_label, size=34, at=(930, 570), anchor="center")
        look(self.efh_label, size=34, at=(1490, 570), anchor="center")
        look(self.theta_label, size=34, at=self.drawings.theta_at, anchor="center")
        look(self.data, size=24, color=MUTED, at=(self.drawings.x_data, 362), anchor="center")
        look(self.forecast, size=24, color=MUTED, at=(self.drawings.x_forecast, 362), anchor="center")
        look(self.tpe, size=28, color=RED_DARK, weight="MEDIUM", at=self.optimiser_at, anchor="center")
        self.tpe.set_z_index(2)

        look(self.theta, self.loss, size=33)
        centred(self.theta, x=960, y=812)
        centred(self.loss, x=960, y=884)

        look(self.step.dt, self.step_label, color=ORANGE)
        look(self.cd.c, self.cd_label.c, self.theta.c, color=CORE)
        look(self.cd.d, self.cd_label.d, self.theta.d, color=DRIVEN)
        look(self.efh.efh, self.efh_label, self.loss.efh, color=PLUM)
        look(self.theta_label, self.theta.theta, self.loss.loss, color=RED)

    def script(self):
        # The three parts side by side: the sagitta step, the dendrocycle with c and d, and the EFH.
        self.start(seconds=1.5, autoplay=True)


        self.play(
            show(self.sagitta_title, self.columns.sagitta, self.step, rise=10, time=0.6),  # left column: the sagitta step
            show(
                # middle column: the dendrocycle
                self.reservoir_title,
                self.columns.reservoir,
                self.core,
                self.driven,
                self.cd,
                rise=10,
                after=0.65,
                time=0.6,
            ),
            show(self.gate_title, self.columns.gate, self.efh, rise=10, after=1.3, time=0.6),  # right column: the EFH
        )

        # s.hold_end(0.25)


        # The three drawings shrink into one loop: data -> reservoir -> forecast -> score -> optimiser ->
        # hyperparameters.
        self.click("loop", seconds=1.0, autoplay=True)


        self.play(
            # the drawings and their symbols move into the loop
            hide(self.sagitta_title, self.reservoir_title, self.gate_title, self.core, self.driven, time=0.4),  # titles and the words core, driven
            hide(self.cd.plus, self.cd.to, time=0.4),  # of c + d -> 1 only c and d stay
            hide(self.step.eq, self.step.rhs, time=0.4),  # of the step only dt* stays
            hide(self.efh.eq, self.efh.rhs, time=0.4),  # of the EFH formula only EFH stays
            into(self.columns.reservoir, self.loop.reservoir, time=0.9),  # the three drawings move and shrink
            into(self.columns.sagitta, self.loop.sagitta, time=0.9),
            into(self.columns.gate, self.loop.gate, time=0.9),
            reshape(self.cd.c, self.cd_label.c, time=0.9),  # the symbols move to their drawings
            reshape(self.cd.d, self.cd_label.d, time=0.9),
            reshape(self.step.dt, self.step_label.dt, time=0.9),
            reshape(self.efh.efh, self.efh_label.efh, time=0.9),
            show(self.cd_label.comma, after=0.8, time=0.2),  # the comma of 'c, d'
            # the loop closes
            *draw_arrow(self.arrows.data, after=0.75, time=0.3),  # arrow sagitta -> reservoir
            *draw_arrow(self.arrows.forecast, after=0.75, time=0.3),  # arrow reservoir -> EFH
            show(self.data, self.forecast, after=0.75, time=0.3),  # the words on them
            *draw_arrow(self.arrows.score, after=1.05, time=0.3),  # arrow EFH -> optimiser
            show(self.optimiser, scale=0.9, after=1.35, time=0.25),  # the optimiser
            *draw_arrow(self.arrows.theta, after=1.6, time=0.35),  # arrow optimiser -> reservoir
            show(self.theta_label, after=1.75, time=0.2),  # theta on it
        )

        # s.click("theta")
        # s.play(morph(theta_label, theta, keep=True, time=0.8), show(loss, rise=6, after=0.25, time=0.55))
        # s.play(morph(theta, time=0.8), show(loss, rise=6, after=0.25, time=0.55))

    def speaker_notes(self):
        self.notes(
            start="""
                The three parts so far: the dendrocycle, where every node is core or driven and c + d goes to one; the
                sagitta step Delta t*; and the EFH, a smooth score of a closed-loop forecast.
            """,
            loop="""
                Together they form one loop: each system is sampled at its sagitta step, a dendrocycle reservoir with c
                and d produces a closed-loop forecast, the EFH scores it, and the TPE optimiser proposes the next
                hyperparameters theta for the reservoir.
            """,
        )
        self.not_spoken(
            """
            Thesis 6_hpo.tex, Stages 1-4: sagitta step with eps = 0.1 and 95th-percentile aggregation (Hénon, a map, needs
            none); dendrocycle N = 300 with c, d; washout from the analytical estimate; ridge readout beta;
            closed-loop forecasts on 20 test trajectories, EFH with tau = 0.2, R = delta/tau = 0.2, EFH_lambda = EFH .
            Delta t* . lambda_max averaged over the 20; Optuna TPE (Bergstra et al. 2011), loss L = -EFH_lambda, about 500
            trials per system, one random seed per trial. The miniatures are the approved visuals of Part 1 (dendrocycle,
            core green / driven blue), Part 2 (sagitta construction) and Part 3 (gate); illustrative, no data.
        """,
            on="start",
        )


class Systems(Slide):
    title = "Benchmark systems"

    def objects(self):
        self.attractors = plot("figures/attractors.py")
        self.search_space = plot("figures/search_space.py")
        self.bar = accent()
        self.scoring = label("Optimization procedure")
        self.details = bullets(
            "Dendrocycle with **N = 300**, trained on a long trajectory after a washout",
            "Closed-loop forecasts on **20 different initial conditions**",
            "Objective: **-EFH** with τ = 0.1",
            "**Optuna TPE Bayesian Optimization**, 500 trials",
        )

    def layout(self):
        look(self.attractors, at=(100, 190), w=1720)
        look(self.search_space, at=(100, 545), w=600)
        look(self.bar, at=(800, 560))
        look(self.scoring, at=(800, 576), size=30, color=RED, font="demi")
        look(self.details, at=(800, 640))

    def script(self):
        # The four attractors.
        self.start()


        self.add(self.attractors)


        # The search space and the optimisation procedure.
        self.click("search")


        self.add(self.search_space, self.bar, self.scoring, self.details)

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] The benchmark: the Hénon map — a clean test, with no discretisation at all — and three
                flows, Lorenz, Rössler and Chen, sampled at their sagitta steps. Their largest exponents
                span a factor of thirty, which is why every horizon is in Lyapunov times.
            """,
            search="""
                [c1] The search space: spectral radius between 0.5 and 1.5, input scaling from 0.1 to 10 and
                the ridge, both on log scales; the leak from 0.1 to one; and the topology — the core
                fraction c uniform, the dendritic fraction d uniform on what is left, and the two weights.
                Each trial is a reservoir scored by the EFH of its closed-loop forecasts on twenty
                validation trajectories, so that one number summarises how long it forecasts.
            """,
        )
        self.bridge(
            "First, how the search behaves.",
        )
        self.not_spoken(
            """
                Thesis Table 5.1. The conditional prior d ~ U[0, 1 − c] places about a third of all draws at
                c + d ≥ 0.9 — know this for the c + d question (Q-C).
            """,
        )


class Convergence(Slide):
    title = "Convergence of the search"

    def objects(self):
        self.trial = value(0)
        self.chart = convergence_panels(  # campaign data; dots and lines follow `trial`
            self.trial,
            lefts=[260, 640, 1020, 1400],
            top=320,
            width=340,
            height=500,
            dot_radius=3.6,
            best_radius=8.5,
            line_width=3.6,
        )

        self.names = group(*[text(NM[system]) for system in SYS])
        self.efh = formula(EFHL)
        self.trial_label = text("trial")
        self.reached_90 = group(*[text(f"90 % by trial {n90(system)}") for system in SYS])
        self.best_values = group(*[text(f"best {best(system)[0]:.1f}") for system in SYS])

    def layout(self):
        for k, system in enumerate(SYS):
            look(
                self.names[k],
                size=30,
                color=SYSTEM_COLORS[system],
                weight="MEDIUM",
                at=(self.chart.left[k], self.chart.top - 72),
            )
            look(
                self.best_values[k],
                size=28,
                color=RED,
                weight="MEDIUM",
                at=(self.chart.right[k], self.chart.top - 72),
                anchor="right",
            )
            look(self.reached_90[k], size=23, color=RED_DARK, at=(self.chart.x90[k] - 4, self.chart.y(7.5)))
        look(self.efh, size=28, color=TEXT, at=(self.chart.left[0] - 14, self.chart.top - 26), anchor="bottom")
        look(
            self.trial_label,
            at=((self.chart.left[0] + self.chart.right[-1]) / 2, self.chart.bottom + 54.8),
            anchor="top",
        )

    def script(self):
        # The best EFH so far against the trial, for the four systems.
        self.start(seconds=1.6, autoplay=True)


        self.play(0.54, show(self.chart.axes), show(self.names, rise=5), show(self.efh, self.trial_label))  # 1. axes and names
        self.show_now(self.chart.dots, self.chart.lines)
        # the dots appear trial by trial and the red line follows the best so far
        self.play(run(self.trial, self.chart.last_trial, time=0.5, rate=linear))  # 2. all the trials
        self.run_code(lambda scene: self.trial.set_value(self.chart.complete))  # the last dots are opaque
        self.play(
            # show(chart.marks90, scale=0.6, time=0.27),
            # draw(chart.drops90, time=0.36),
            # show(reached_90, after=0.2025, time=0.405),
            show(self.chart.best_dots, scale=0.6, after=0.135, time=0.315),  # 3. dot at the best trial
            show(self.best_values, after=0.2025, time=0.405),  # its value
        )

    def speaker_notes(self):
        self.notes(
            start="""
                Each dot is one trial, its EFH in Lyapunov times against the trial number; the red line is
                the best so far. In every system it rises steeply and then flattens.
            """,
        )
        self.not_spoken(
            """
                Thesis HPO data sections/part4_hpo/data/campaign/*.csv (Optuna TPE, Hénon 504, Lorenz 504,
                Rössler 504, Chen 504 complete trials; trial numbers include the few failed trials, hence up
                to 511). Best EFH and trial: Hénon 4.92 (trial 465), Lorenz 6.71 (trial 467), Rössler 4.52
                (trial 414), Chen 6.45 (trial 216). n90 = first trial whose best-so-far reaches 0.9 x the
                final best (n90 in campaign.py). Rössler's late jump: trial 406, 4.1 -> 4.5 (best 4.52 at
                trial 414); elsewhere late gains are a tenth of a Lyapunov time or less. The best value is a
                selection score over the validation trajectories; the c + d >= 0.9 band level is the robust
                number.
            """,
            on="start",
        )


class Optima(Slide):
    title = "Optimal hyperparameters"
    settings = "every trial · best 10 % highlighted"

    def objects(self):
        self.spectral_radius = plot("figures/marginals.py", rows=1)
        self.input_scaling = plot("figures/marginals.py", rows=2)
        self.leak = plot("figures/marginals.py", rows=3)

    def layout(self):
        look(self.spectral_radius, self.input_scaling, self.leak, at=(100, 180), w=1720)

    def script(self):
        # Every trial against the spectral radius.
        self.start()


        self.add(self.spectral_radius)


        # Against the input scaling.
        self.click("input_scaling", transition="dissolve", transition_seconds=0.5)


        self.remove(self.spectral_radius)
        self.add(self.input_scaling)


        # Against the leak rate.
        self.click("leak", transition="dissolve", transition_seconds=0.5)


        self.remove(self.input_scaling)
        self.add(self.leak)

    def speaker_notes(self):
        weakly_driven = ("henon", "lorenz", "chen")
        rho_medians = ", ".join(f2(tmed(x, "spectral_radius")) for x in weakly_driven)
        input_medians = ", ".join(f2(tmed(x, "input_scaling")) for x in weakly_driven)
        self.notes(
            start=f"""
                [c0] Spectral radius. Each panel is every trial's EFH against ρ, with the best tenth highlighted. For Hénon,
                Lorenz and Chen the best tenth presses against the lower edge of the range, ρ = 0.5 — medians
                {rho_medians} — and the horizon falls as ρ grows. Rössler is the exception: its best trials
                sit around ρ ≈ {f1(tmed("rossler", "spectral_radius"))}.
            """,
            input_scaling=f"""
                [c1] Input scaling. Again Hénon, Lorenz and Chen want weak drive — medians {input_medians} — while
                Rössler's best trials use strong drive, around {f1(tmed("rossler", "input_scaling"))}. This looks like a
                contradiction with part one, where strong input made reservoirs synchronise faster. It is not: the echo state
                property is a prerequisite, not a proxy for forecasting. Once it holds, my reading is that weak drive keeps the
                units in the sensitive part of the tanh. And Rössler, whose best reservoirs run near ρ = 1, is exactly where
                part one says strong drive is needed to synchronise.
            """,
            leak=f"""
                [c2] And the leak. Lorenz and Chen want the state to follow the input almost at once — medians
                {f2(tmed("lorenz", "leak_rate"))} and {f2(tmed("chen", "leak_rate"))} — while Rössler wants a small leak,
                {f2(tmed("rossler", "leak_rate"))}: per step it turns about as fast as Lorenz, but it diverges much less per
                orbit, so a reservoir that averages over several turns pays off. Hénon sits in between at
                {f2(tmed("henon", "leak_rate"))}. The leak acts as a memory-length parameter.
            """,
        )
        self.bridge("And the topology itself — cycles or chains?")
        self.not_spoken(f"""
            Top-10 % medians: ρ {per_sys(lambda x: f2(tmed(x, "spectral_radius")))}; σ_in
            {per_sys(lambda x: f2(tmed(x, "input_scaling")))}; leak {per_sys(lambda x: f2(tmed(x, "leak_rate")))}. Effective
            drive for Rössler α·σ_in ≈ {f2(tmed("rossler", "leak_rate") * tmed("rossler", "input_scaling"))}. The Hénon, Lorenz
            and Chen optima sit at the lower edge of the ρ and σ_in ranges; if asked: the box was fixed before the runs, and the
            trend says smaller ρ and σ_in might do even better — a natural extension. λ per orbit: Rössler ≈ 0.41, Lorenz and
            Chen ≈ 0.68.
        """)


class Rediscovered(Slide):
    title = "Reservoir topology"

    def objects(self):
        self.plane = cd_map(left=610)
        self.c = axis_label("core fraction", "c")
        self.d = axis_label("driven fraction", "d", upright=True)
        self.vpt = axis_label("forercast horizon", r"(\lambda t)", symbol_size=26.4, upright=True)
        self.diagonal = formula("c+d=1")
        self.best_vpt = formula(rf"{self.plane.best_vpt:.1f}\,\lambda t")
        self.best_at = formula(rf"c={self.plane.best_c:.2f},\ d={self.plane.best_d:.2f}")
        self.best_label = group(self.best_vpt, self.best_at)
        # source = source_line(
        #     "data: thesis Fig. 2.12  ·  Lorenz, dendrocycle N = 400, ρ = 0.9, α = 1, "
        #     "20 reservoirs × 20 trajectories per cell"
        # )

        self.panels = cd_panels(
            "c + d = 1",
            "no quiescent nodes",
            lefts=[192, 612, 1032, 1452],
            top=292,
            side=360,
            font_size=22.6,  # of the two texts
        )
        self.names = [text(NM[system]) for system in SYS]
        self.c_labels = [formula("c") for _ in self.panels]
        self.d_label = formula("d")
        self.heat_map = group(self.plane.cells, self.plane.diagonal)
        self.henon, self.lorenz, self.rossler, self.chen = [
            group(panel.drawing, c_label) for panel, c_label in zip(self.panels, self.c_labels)
        ]

        self.cloud = cd_trials(  # campaign data
            self.panels, bar_y=908, bar_width=300, bar_height=14, dot_radius=4.2, ring_radius=8
        )
        self.shares = [text(pct(share_top(system))) for system in SYS]
        self.shares_of = [text("of top 10 % at c + d ≥ 0.9") for _ in SYS]
        self.bar_zero = [text("0") for _ in SYS]
        self.bar_best = [text(f1(best(system)[0])) for system in SYS]
        self.bar_label = [axis_label("EFH", r"(\lambda t)", size=22, symbol_size=24) for _ in SYS]
        self.bars = group(self.cloud.bars, *self.bar_zero, *self.bar_best, *self.bar_label)
        self.ring = legend_ring(radius=8)
        self.ring_label = text("top 10 % of trials")
        self.band = legend_band(width=40, height=18)
        self.band_label = text("band c + d ≥ 0.9")

        self.collapsed = plot("figures/cd_sum.py")

    def layout(self):
        look(self.c, color=CORE, at=self.plane.label_at.c, anchor="top")
        look(self.d, color=DRIVEN, at=self.plane.label_at.d, anchor="right")
        look(self.vpt, at=self.plane.label_at.vpt)
        look(self.diagonal, size=28)
        self.diagonal.rotate(-np.pi / 4)
        look(self.diagonal, at=self.plane.label_at.diagonal, anchor="center")
        look(self.best_vpt, size=32)
        look(self.best_at, size=24, color=TEXT)
        stack(self.best_vpt, self.best_at, gap=10)
        look(self.best_label, at=self.plane.label_at.best, anchor="tl")

        for panel, system, name, c_label in zip(self.panels, SYS, self.names, self.c_labels):
            look(
                name,
                size=30,
                weight="MEDIUM",
                color=SYSTEM_COLORS[system],
                at=(panel.middle, panel.top - 24),
                anchor="center",
            )
            look(c_label, size=34, color=CORE, at=(panel.middle, panel.bottom + 50), anchor="top")
        look(
            self.d_label,
            size=34,
            color=DRIVEN,
            at=(self.panels[0].left - 64, (self.panels[0].top + self.panels[0].bottom) / 2),
            anchor="center",
        )

        for k, system in enumerate(SYS):
            x = self.panels[k].middle
            look(self.shares[k], size=44, weight="MEDIUM", color=SYSTEM_COLORS[system], at=(x, 800), anchor="center")
            look(self.shares_of[k], size=24, color=TEXT, at=(x, 848), anchor="center")
            look(
                self.bar_zero[k],
                size=22,
                color=CAPTION,
                at=(self.cloud.bar_left[k], self.cloud.bar_y + 28),
                anchor="center",
            )
            look(
                self.bar_best[k],
                size=22,
                color=CAPTION,
                at=(self.cloud.bar_right[k], self.cloud.bar_y + 28),
                anchor="center",
            )
            look(self.bar_label[k], color=CAPTION, at=(x, self.cloud.bar_y + 28), anchor="center")
        look(self.band_label, size=24, color=TEXT, at=(1812, 206), anchor="right")
        left_of(self.band, self.band_label, gap=12)
        look(self.ring_label, size=24, color=TEXT)
        left_of(self.ring_label, self.band, gap=44, y_of=self.band_label)
        left_of(self.ring, self.ring_label, gap=12)

        look(self.collapsed, at=(100, 180), w=1720)

    def script(self):
        # The heat map of the (c, d) plane from part 1.
        self.start(seconds=0.8, autoplay=False)


        self.play(
            show(self.plane.ticks, self.c, self.d, self.plane.color_bar, self.vpt, time=0.36),  # ticks, axis names and colour bar
            show_one_by_one(self.plane.cells, lag=0.01, time=0.675),  # the cells, diagonal by diagonal
            draw(self.plane.diagonal, after=0.54, time=0.495),  # the line c + d = 1
            show(self.diagonal, after=0.54, time=0.495),  # its label
            draw(self.plane.best_box, after=0.54, time=0.495),  # box around the best cell
            draw(self.plane.lead, after=0.54, time=0.495),  # line from it to its label
            show(self.best_label, after=0.54, time=0.495),  # the label
        )


        # The heat map shrinks into the Lorenz panel, and the panels of the other systems appear.
        self.click("panels", seconds=1.2, autoplay=True)


        # the heat map (Lorenz data) lands in the Lorenz panel
        self.play(
            1.44,
            land(
                self.heat_map, self.plane, self.panels[1], travel=0.6, fade_after=0.3, fade=0.35
            ),  # parts of the 1.44 s
            hide(
                self.plane.ticks,
                self.c,
                self.d,
                self.plane.color_bar,
                self.vpt,
                self.diagonal,
                self.plane.best_box,
                self.plane.lead,
                self.best_label,
                time=0.25,
            ),
            show(self.lorenz, after=0.4, time=0.4),  # the Lorenz panel
            show(self.henon, after=0.5, time=0.35),  # the others, one after another
            show(self.rossler, after=0.57, time=0.35),
            show(self.chen, after=0.64, time=0.35),
            show(*self.names, self.d_label, after=0.6),  # names of the systems and of the axis d
        )
        self.hide_now(self.heat_map)


        # The trials of the search, with the best 10 % ringed.
        self.click("trials", seconds=1.8, autoplay=True)


        # a front parallel to the diagonal uncovers the trials; front: its width in c + d
        self.play(
            3,  # seconds in total; the times inside are fractions of it
            show(self.cloud.bands, self.bars, self.band, self.band_label, self.ring, self.ring_label, time=0.2),  # bands c + d >= 0.9, colour bars and legend
            sweep(self.cloud.dots, front=0.12, time=0.85),  # the trials
            sweep(self.cloud.rings, front=0.12, time=0.85),  # rings of the best 10 %
            show(*self.shares, *self.shares_of, after=0.75),  # share of the best 10 % in the band
        )


        # The last picture replaces it.
        self.click("collapsed", transition="dissolve", transition_seconds=0.5)


        self.clear_video()
        self.add(self.collapsed)

    def speaker_notes(self):
        self.notes(
            start="""
                Part one: in the Lorenz reservoirs of the (c, d) scan the forecast horizon grows towards the diagonal c +
                d = 1, where no node is quiescent.
            """,
            panels="""
                The optimiser searched the same plane for all four systems without being told this; here is where its
                trials went.
            """,
            trials=f"""
                [c1] Every trial, coloured by its horizon; the best tenth is ringed. The best tenth: {per_sys(lambda x: pct(share_top(x)))} at c + d ≥ 0.9, against
                {per_sys(lambda x: pct(share_all(x)))} of all trials.
            """,
            collapsed="""
                [c2] Collapsed onto c + d: the best forecasts are all near one; for Lorenz and Chen the drop below c + d ≈ 0.8 is
                a cliff.
            """,
        )
        self.bridge("Let me condense part four.")
        self.not_spoken(f"""
            Heat map of thesis Fig. 2.12 as in Part 1 (sections/part1_transients/data/cd_heatmap.csv; Lorenz,
            dendrocycle N = 400, rho = 0.9, alpha = 1, 20 reservoirs x 20 trajectories per cell; best cell 6.4 at c =
            0.37, d = 0.63; y axis relabelled 'driven fraction d' as in the thesis node classes). On the click it slides into the
            Lorenz panel of the four empty (c, d) panels. Top-10 % share at c + d >= 0.9 vs all trials: Hénon 98 % vs 64 %, Lorenz 98 % vs
            66 %, Rössler 68 % vs 56 %, Chen 100 % vs 94 %.
            Top-10 % share at c + d ≥ 0.9 vs all trials: {per_sys(lambda x: f"{pct(share_top(x))} vs {pct(share_all(x))}")}.
        """)


class Part4Results(Slide):
    title = "Part 4: results"

    def objects(self):
        self.converged = card(
            "1 · The search converged softly",
            "The plots of EFH against each hyperparameter show tendencies: evidence that the optimization works well, because "
            "the loss is continuous and differentiable.",
        )
        self.criteria = card(
            "2 · The criteria of part 1 applied",
            "Reservoirs were screened by their transients, and the washout was set from the estimate for ρ < 1, with a factor of 2 "
            "for ρ ≥ 1.",
        )
        self.rediscovered = card(
            "3 · The hypothesis rediscovered",
            "Without restrictions, the optimization found that reservoirs whose nodes are all core or driven are better for "
            "forecasting.",
        )
        self.histogram = plot("figures/cd_sum.py")

    def layout(self):
        look(self.converged, at=(100, 250))
        look(self.criteria, at=(690, 250))
        look(self.rediscovered, at=(1280, 250))
        look(self.histogram, at=(510, 560), w=900)

    def script(self):
        # Card 1: the search converged softly.
        self.start()


        self.add(self.converged)


        # Card 2: the criteria of part 1 applied.
        self.click("criteria")


        self.add(self.criteria)


        # Card 3: the hypothesis of part 1 rediscovered, with its picture.
        self.click("rediscovered")


        self.add(self.rediscovered, self.histogram)

    def speaker_notes(self):
        self.notes(
            start="""
                [c0] The search saturates early: a few hyperparameters matter, and which ones depends on the
                system.
                [c1] Small spectral radius and weak drive, Rössler excepted; leak and cycle/chain balance
                follow the dynamics.
                [c2] The best reservoirs have almost no quiescent nodes: c + d → 1, found without being
                told.
            """,
        )
        self.bridge(
            "Let me put the four parts together.",
            on="start",
        )
