"""Trajectories of the benchmark systems from `tsdynamics` at the thesis parameter values: Lorenz sigma=10, rho=28,
beta=8/3 · Rössler a=b=0.2, c=5.7 · Chen a=35, b=3, c=28 · Hénon a=1.4, b=0.3. Deterministic.
"""
from __future__ import annotations

import numpy as np
import tsdynamics as ts


def lorenz_on_attractor():
    """A point on the Lorenz attractor (after 100 time units from (1, 1, 1)), a canonical start."""
    tr = ts.systems.Lorenz().run(final_time=100.0, dt=0.01, ic=[1.0, 1.0, 1.0])
    return np.asarray(tr.y)[-1].copy()


def run_flow(name: str, final_time: float, dt: float, ic=None, transient: float = 0.0):
    sysobj = {"Lorenz": ts.systems.Lorenz, "Rössler": ts.systems.Rossler,
              "Chen": ts.systems.Chen}[name]()
    tr = sysobj.run(final_time=final_time, dt=dt, ic=None if ic is None else list(ic),
                    transient=transient)
    return np.asarray(tr.t), np.asarray(tr.y)


def run_henon(steps: int, transient: int = 1000):
    tr = ts.systems.Henon().run(steps=steps, ic=[0.1, 0.1], transient=transient)
    return np.asarray(tr.y)
