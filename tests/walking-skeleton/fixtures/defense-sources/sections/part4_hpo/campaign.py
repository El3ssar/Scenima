"""The thesis HPO campaign (504 trials per system) and the numbers the deck quotes from it.

Data: data/campaign/*.csv and importances.csv, reconstructed from the thesis figures (data/campaign/README.md).
Used by the slides and figures of part 4, by the conclusions and by the presenter guide.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from deck.paths import section

DATA = section("part4").data / "campaign"
SYS = ["henon", "lorenz", "rossler", "chen"]        # deck order
NM = {"henon": "Hénon", "lorenz": "Lorenz", "rossler": "Rössler", "chen": "Chen"}


def f1(x):
    return f"{x:.1f}"


def f2(x):
    return f"{x:.2f}"


def pct(x):
    return f"{100 * x:.0f} %"


def per_sys(fn, sep=", "):
    return sep.join(f"{NM[s]} {fn(s)}" for s in SYS)


@lru_cache(None)
def trials(s) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{s}.csv").sort_values("trial").reset_index(drop=True)


@lru_cache(None)
def importances() -> pd.DataFrame:
    return pd.read_csv(DATA / "importances.csv")


def top(s, frac=0.1):
    d = trials(s)
    return d.nlargest(int(round(frac * len(d))), "efh_lambda")


def best(s):
    d = trials(s)
    r = d.loc[d.efh_lambda.idxmax()]
    return float(r.efh_lambda), int(r.trial)


def n90(s):
    d = trials(s)
    cb = np.maximum.accumulate(d.efh_lambda.values)
    return int(d.trial.values[np.argmax(cb >= 0.9 * cb[-1])])


def share_top(s):
    return float((top(s).c_plus_d >= 0.9).mean())


def share_all(s):
    return float((trials(s).c_plus_d >= 0.9).mean())


def below08(s):
    d = trials(s)
    return float(d[d.c_plus_d < 0.8].efh_lambda.max() / d.efh_lambda.max())


def tmed(s, k):
    return float(top(s)[k].median())


def imp_rank(s, n=3):
    im = importances()
    rows = im[im.system == NM[s]].sort_values("importance", ascending=False).head(n)
    return [(r.param, float(r.importance)) for r in rows.itertuples()]


def table_hpo():
    L = ["| system | best EFH (λt) @ trial | 90 % of best by trial | best 10 % at c + d ≥ 0.9 (all trials) | "
         "best 10 %: ρ / σ_in / leak / c / d (medians) | best below c + d = 0.8 |",
         "|---|---|---|---|---|---|"]
    for x in SYS:
        b, t = best(x)
        L.append(f"| {NM[x]} | {b:.2f} @ {t} | {n90(x)} | {pct(share_top(x))} ({pct(share_all(x))}) | "
                 + " / ".join(f"{tmed(x, k):.2f}" for k in ("spectral_radius", "input_scaling", "leak_rate", "c", "d"))
                 + f" | {pct(below08(x))} of best |")
    return "\n".join(L)


def table_importance():
    L = ["| system | top three fANOVA importances (thesis figure) |", "|---|---|"]
    for x in SYS:
        L.append(f"| {NM[x]} | " + ", ".join(f"{p} {v:.3f}" for p, v in imp_rank(x, 3)) + " |")
    return "\n".join(L)


def guide_tables() -> list[str]:
    """Tables of the presenter guide."""
    return [table_hpo(), "\n" + table_importance() + "\n"]
