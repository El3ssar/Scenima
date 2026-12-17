"""The sagitta on sampled trajectories (Part 2 figures and the Motivation "Open problems" panel).

Trajectories come from ``tsdynamics`` and every sagitta number from ``tsdynamics.analysis.sampling.sagitta``:
``sagitta_profile(y, span=m, relative=False, normalize=True)`` is the pointwise sagitta s_i(m) of the thesis (Eq.
discrete_sagitta) at every centre i of the sigma-normalised trajectory; S_curve aggregates it with the 95th
percentile, which is exactly the thesis' S(m) (all centres i = m .. N-1-m).

Thesis protocol (Sagitta_plots.ipynb): canonical parameters, IC (1,1,1) [Rössler (1,1,0)], transient 50 time units
discarded, T = 200 (Lorenz/Chen) / 500 (Rössler).
"""
from __future__ import annotations

import numpy as np
import tsdynamics as ts
from tsdynamics.analysis.sampling.sagitta import sagitta_profile

from deck.paths import section
from deck.theme import SEC

ACC = SEC["sagitta"]
ACC_FILL = "#FBE3CD"                      # very light tint of the accent (areas)
COARSE_FILL = "#F7D3D9"                   # the same for a too coarse step
DATA = section("part2").data              # cached trajectories
EPS = 0.1
TRANSIENT = 50.0                          # time units discarded

SYSTEMS = {
    "Lorenz": dict(cls=ts.systems.Lorenz, ic=[1.0, 1.0, 1.0], T=200.0),
    "Rössler": dict(cls=ts.systems.Rossler, ic=[1.0, 1.0, 0.0], T=500.0),
    "Chen": dict(cls=ts.systems.Chen, ic=[1.0, 1.0, 1.0], T=200.0),
}


def trajectory(name: str, dt0: float, T: float | None = None) -> np.ndarray:
    """(n, 3) trajectory of `name` sampled at dt0 after the transient (thesis protocol), cached in data/."""
    spec = SYSTEMS[name]
    T = spec["T"] if T is None else T
    ic = spec["ic"]
    key = f"traj_{name.encode('ascii', 'ignore').decode()}_{dt0:g}_{T:g}_{'_'.join(f'{v:g}' for v in ic)}_{TRANSIENT:g}.npy"
    f = DATA / key
    if f.exists():
        return np.load(f)
    tr = spec["cls"]().run(final_time=T, dt=dt0, ic=ic, transient=TRANSIENT)
    y = np.asarray(tr.y, dtype=float)
    np.save(f, y)
    return y


def pointwise(y: np.ndarray, m: int, normalize: bool = True) -> np.ndarray:
    """s_i(m) for the interior centres i = m .. n-1-m (tsdynamics.sagitta_profile, absolute)."""
    s = sagitta_profile(y, span=int(m), relative=False, normalize=normalize)
    return s[m:len(s) - m]


def S_curve(y: np.ndarray, spans) -> np.ndarray:
    """Aggregated sagitta S(m) = P_95{s_i(m)} on the sigma-normalised trajectory."""
    return np.array([np.percentile(pointwise(y, m), 95.0) for m in spans])


def m_star(S: np.ndarray, spans) -> int:
    """Largest span with S(m) <= EPS (thesis rule, S monotone in the small-span regime)."""
    spans = np.asarray(spans)
    ok = np.where(S <= EPS)[0]
    return int(spans[ok[-1]]) if len(ok) else 1


# the Lorenz segment of the sampling-step drawings (x-z projection)
SEG_DT0, SEG_START, SEG_LEN = 0.002, 5.0, 1.92


def lorenz_segment(strides) -> tuple[np.ndarray, dict[int, float]]:
    """(samples of the segment at SEG_DT0, {m: S(m) of the whole trajectory} for the given strides)."""
    y = trajectory("Lorenz", SEG_DT0)
    i0 = int(round(SEG_START / SEG_DT0))
    seg = y[i0:i0 + int(round(SEG_LEN / SEG_DT0)) + 1]
    return seg, {m: float(S_curve(y, [m])[0]) for m in strides}
