"""Random reservoirs and the synchronisation distance (Motivation "Open problems" and Part 1 figures).

Matrices come from resdag's own graph builder (`resdag.init.graphs.random.random_adjacency`: exactly n_links non-zero
U(-1,1) entries), rescaled to the requested spectral radius; the dynamics run in float64 numpy so that the
machine-precision floor (~1e-15) is visible, as in the thesis.

Conventions (thesis Ch. 3):  x(t) = tanh(W_in u(t) + W x(t-1)) (no leak), x1(0) ~ U(-1,1)^N, x2(0) = 0,
D(t) = ||x1(t) - x2(t)||, eps = 1e-7. Input: Ulam/logistic map u_{t+1} = 1 - 2 u_t^2 in [-1, 1].
"""
from __future__ import annotations

import numpy as np
from resdag.init.graphs.random import random_adjacency

EPS = 1e-7


def reservoir(N=100, n_links=200, rho=0.9, seed=0):
    """(W, W_in) as float64: sparse random W (resdag random_adjacency, n_links non-zeros) with spectral radius rho."""
    rng = np.random.default_rng(seed)
    A = random_adjacency(N, n_links / N**2, seed=int(rng.integers(2**31))).astype(np.float64)
    r = np.max(np.abs(np.linalg.eigvals(A)))
    if r == 0:
        return None, None
    W = A / r * rho
    W_in = rng.uniform(-1, 1, size=N)
    return W, W_in


def ulam(T, seed=0):
    rng = np.random.default_rng(seed)
    u = np.empty(T)
    u[0] = rng.uniform(-0.99, 0.99)
    for t in range(1, T):
        u[t] = 1 - 2 * u[t - 1] ** 2
    return u


def run_pair(W, W_in, u, x1_0, x2_0=None):
    """Evolve two copies under the same input; return (X1, X2) with shape (T+1, N)."""
    N = W.shape[0]
    x1 = np.array(x1_0, dtype=np.float64)
    x2 = np.zeros(N) if x2_0 is None else np.array(x2_0, dtype=np.float64)
    T = len(u)
    X1 = np.empty((T + 1, N)); X2 = np.empty((T + 1, N))
    X1[0], X2[0] = x1, x2
    for t in range(T):
        drive = W_in * u[t]
        x1 = np.tanh(drive + W @ x1)
        x2 = np.tanh(drive + W @ x2)
        X1[t + 1], X2[t + 1] = x1, x2
    return X1, X2


def distance(W, W_in, u, x1_0, **kw):
    X1, X2 = run_pair(W, W_in, u, x1_0, **kw)
    return np.linalg.norm(X1 - X2, axis=1)


def first_below(D, eps=EPS):
    idx = np.nonzero(D < eps)[0]
    return int(idx[0]) if len(idx) else None
