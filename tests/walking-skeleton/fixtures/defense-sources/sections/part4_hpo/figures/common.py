"""Shared by the Part 4 drawings: the section red-pink as leitmotif, the colours of the other parts and of the
systems, and the spelling of the hyperparameters.

Colours: HPO for the optimiser, the loss, best-so-far, "good" trials and highlights; SYS_C per system; EFHC (Part 3 plum) for the EFH; SAG (Part 2 orange) for the sagitta step; REST grey for trials
that are not highlighted. Every number on screen comes from sections.part4_hpo.campaign.

Use:  from sections.part4_hpo.figures.common import *
"""
from __future__ import annotations

from deck.manim.derivation import *  # noqa: F401,F403
from sections.part4_hpo import campaign
from sections.part4_hpo.campaign import SYS, best, imp_rank, importances, n90, trials  # noqa: F401

# ── palette ─────────────────────────────────────────────────────────────────────
HPO = theme.SEC["hpo"]
HPO_LIGHT = "#E58F9A"
HPO_PALE = "#F7DDE0"
HPO_DARK = "#8C2A38"
SAG = theme.SEC["sagitta"]
EFHC = theme.SEC["efh"]
REST = "#B4BBC6"            # "the rest" / non-highlighted trials
NM = dict(campaign.NM)      # slug -> display name
SYS_C = {s: theme.SYSTEM[NM[s]] for s in SYS}

# ── math names (one spelling everywhere) ────────────────────────────────────────
TEX_HP = {"spectral_radius": r"\rho", "input_scaling": r"\sigma_{\mathrm{in}}", "leak_rate": r"\alpha",
            "ridge_beta": r"\beta", "c": "c", "d": "d", "core_weight": "w_c", "dendritic_weight": "w_d"}
EFHL = r"\mathrm{EFH}_{\lambda}"
