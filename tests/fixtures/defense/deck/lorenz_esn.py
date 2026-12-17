"""One numpy ESN trained on Lorenz: its closed-loop forecasts are the "Open problems" example of the Motivation and the
thread of Part 3. Standardised Lorenz, dt = 0.02; ridge readout on [x, x^2, 1]; e(t) = RMSE over the 3 standardised
channels (thesis eq. efh_rmse).
"""
from __future__ import annotations

import numpy as np

from deck.systems import run_flow

T_TRAIN, WASHOUT = 20000, 500
WARMUP = 300        # teacher-forced steps before a forecast


def train_esn(seed=0, N=500, dt=0.02):
    """(ridge, forecast): ridge(beta) -> W_out; forecast(W_out, start, H) -> error curve (full=True: error,
    forecast, truth)."""
    _, Y = run_flow("Lorenz", 1200, dt, ic=[1, 1, 1], transient=50)
    mu, sd = Y.mean(0), Y.std(0)
    Z = (Y - mu) / sd
    rng = np.random.default_rng(seed)
    A = (rng.random((N, N)) < 6 / N) * rng.uniform(-1, 1, (N, N))
    W = A * 0.9 / np.max(np.abs(np.linalg.eigvals(A)))
    W_in = rng.uniform(-0.15, 0.15, (N, 3))
    b = rng.uniform(-0.2, 0.2, N)

    def step(x, u):
        return np.tanh(W @ x + W_in @ u + b)

    def feat(x):
        return np.concatenate([x, x ** 2, [1.0]])

    x = np.zeros(N)
    X = []
    for t in range(T_TRAIN):
        x = step(x, Z[t])
        X.append(feat(x))
    X = np.array(X[WASHOUT:])
    Yt = Z[WASHOUT + 1:T_TRAIN + 1]
    G, R = X.T @ X, X.T @ Yt

    def ridge(beta):
        return np.linalg.solve(G + beta * np.eye(G.shape[0]), R)

    def forecast(W_out, start, H, full=False):
        x = np.zeros(N)
        for t in range(start - WARMUP, start):
            x = step(x, Z[t])
        y = feat(x) @ W_out
        out = [y]
        for _ in range(H - 1):
            x = step(x, y)
            y = feat(x) @ W_out
            out.append(y)
        out = np.array(out)
        e = np.sqrt(np.mean((out - Z[start:start + H]) ** 2, axis=1))
        return (e, out, Z[start:start + H]) if full else e

    return ridge, forecast
