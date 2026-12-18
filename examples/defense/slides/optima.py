from scenima import *
from lib.campaign import f1, f2, per_sys, tmed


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
