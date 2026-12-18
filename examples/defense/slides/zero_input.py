from scenima import *
from lib.drawings.cycle_activity import cycle_activity
from lib.drawings.place_line import centre_line
from lib.drawings.verbs import show_one_by_one, shrink_away
from lib.style import GREEN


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
