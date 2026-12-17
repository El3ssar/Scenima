"""Conclusions: the results of the four parts, the methodology and its libraries, thank you."""

from pathlib import Path
from types import SimpleNamespace

from deck.stage import *
from deck.statics import *
from slides.style import *
from sections.part4_hpo.campaign import NM, SYS, best, f1

section("conclusions")


class ConclusionsDivider(Divider):
    title = "Conclusions"

    def speaker_notes(self):
        self.notes("")


class Conclusions(Slide):
    title = "Conclusions"

    def objects(self):
        self.transients = card(
            "Preparing the reservoir",
            "We can know how long a reservoir needs to synchronize before training. "
            "The washout is no longer a guess, and reservoirs that synchronize too slowly can be discarded in advance.",
            "transient",
        )
        self.sagitta = card(
            "Sampling by geometry",
            "A universal criterion for sampling trajectories, with no need of derivatives or equations."
            "Different systems are sampled in the same way, comparisons differ only on system-dependent factors.",
            "sagitta",
        )
        self.efh = card(
            "Measuring forecasts",
            "The EFH keeps the meaning of the valid prediction time, but it is continuous and differentiable. "
            "The same quantity can evaluate a forecast and serve as an optimization objective.",
            "efh",
        )
        self.hypothesis = card(
            "Cycles are important",
            "The transients suggested that reservoirs with only core and driven nodes forecast better. "
            "An optimization that knew nothing about this found the same, so we can choose the connectivity beforehand.",
            "hpo",
        )

    def layout(self):
        look(self.transients, at=(100, 190))
        look(self.sagitta, at=(990, 190))
        look(self.efh, at=(100, 600))
        look(self.hypothesis, at=(990, 600))
        look(self.transients, self.sagitta, self.efh, self.hypothesis, w=830, head_size=36, size=30)

    def script(self):
        # one block per press
        self.start()


        self.add(self.transients)


        self.click("sagitta")


        self.add(self.sagitta)


        self.click("efh")


        self.add(self.efh)


        self.click("hypothesis")


        self.add(self.hypothesis)

    def speaker_notes(self):
        horizons = " · ".join(f"{NM[x]} {f1(best(x)[0])}" for x in SYS)
        self.notes(f"""
            [c0] One sentence per part. Transients: below ρ = 1 the washout has a closed-form scale; near one it has long tails,
            so measure it; cycles hold the memory, and forecast skill rises as no node is left detached from the core. Sagitta: a
            derivative-free, idempotent rule that picks the sampling step from the geometry of the trajectory, so that different
            systems are sampled at comparable geometric resolution. EFH: a smooth, bounded valid prediction time — a restricted
            mean survival time — with gradients at the failure onset and steadier under noise.

            And the pipeline: the three compose without friction, the optimiser saturates early on a low-dimensional,
            system-dependent landscape, reaches {horizons} Lyapunov times, and — knowing nothing about graphs — puts its best
            configurations where no node is detached from the core.
        """)


class Methodology(Slide):
    title = "A unified methodology"

    def objects(self):
        LOGOS = Path(__file__).parents[1] / "sections/motivation/assets/figs"
        self.together = label(
            "These results form one process, from the data to the optimized forecast. All of it is open source, so that anyone can use it and build on it."
        )
        self.resdag = SimpleNamespace(
            logo=image(LOGOS / "F_resdag_logo.png"),
            name=label("ResDAG"),
            tag=label("Reservoir computing for PyTorch"),
            use=label("Build, train and optimize reservoirs, with the Expected Forecast Horizon as metric and objective."),
            links=[label("github.com/El3ssar/ResDAG"), label("el3ssar.github.io/ResDAG")],
        )
        self.tsdynamics = SimpleNamespace(
            logo=image(LOGOS / "F_tsdynamics_logo.png"),
            name=label("TSDynamics"),
            tag=label("Dynamical systems in Python"),
            use=label("Simulate and analyze dynamical systems, and choose their sampling step with the sagitta."),
            links=[label("github.com/El3ssar/TSDynamics"), label("el3ssar.github.io/TSDynamics")],
        )

    def layout(self):
        look(self.together, at=(100, 210), w=1720, size=36)
        for x, library in ((100, self.resdag), (990, self.tsdynamics)):
            look(library.logo, at=(x, 560), w=190)
            look(library.name, at=(x + 230, 556), w=600, size=54, color=INK, font="demi")
            look(library.tag, at=(x + 230, 632), w=600, size=26, color=CAPTION)
            look(library.use, at=(x + 230, 690), w=590, size=26)
            for i, link in enumerate(library.links):
                look(link, at=(x + 230, 805 + 42 * i), w=600, size=26, color=BLUE, font="medium")

    def script(self):
        self.start()


        self.add(self.together)


        self.click("libraries")


        for library in (self.resdag, self.tsdynamics):
            self.add(library.logo, library.name, library.tag, library.use, *library.links)

    def speaker_notes(self):
        self.notes("")


class End(Slide):
    title = "end"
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
        self.vpt = video("shared/end_vpt.mp4")  # sections/motivation/figures/end_vpt.py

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
        look(self.vpt, at=(960, 985), w=900)

    def script(self):
        # The title page again, with its movie.
        self.start(seconds=50, autoplay=True, loop=True)


        self.play_movie("sections/motivation/figures/title_lorenz.py", at=(960, 70), w=900)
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
            self.vpt,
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
