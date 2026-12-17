"""Depth-shaded 3-D curves in plain matplotlib axes: colour mixing, an orthographic camera, line segments (Motivation
and Part 4 figures).
"""
from __future__ import annotations

import numpy as np
from matplotlib.colors import to_rgb


def mix(c1, c2, t):
    """Blend colour c1 -> c2 by t in [0, 1] (t may be an array): one RGB row per t."""
    a, b = np.array(to_rgb(c1)), np.array(to_rgb(c2))
    t = np.atleast_1d(t)[:, None]
    return a[None, :] * (1 - t) + b[None, :] * t


def project(P, azim_deg, elev_deg, center):
    """Orthographic camera with z up: (X, Y, depth), larger depth = farther away. At azim = elev = 0 it looks along
    +y (x to the right, z up)."""
    Q = np.asarray(P, float) - center
    x, y, z = Q.T
    a, e = np.deg2rad(azim_deg), np.deg2rad(elev_deg)
    yr = x * np.sin(a) + y * np.cos(a)
    return x * np.cos(a) - y * np.sin(a), z * np.cos(e) - yr * np.sin(e), yr * np.cos(e) + z * np.sin(e)


def segments(X, Y):
    """Consecutive line segments of a polyline, for a LineCollection."""
    return np.stack([np.column_stack([X[:-1], Y[:-1]]), np.column_stack([X[1:], Y[1:]])], axis=1)
