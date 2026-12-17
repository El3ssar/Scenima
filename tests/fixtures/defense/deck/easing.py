"""Easing used by matplotlib movies and Manim clips."""
from __future__ import annotations

import numpy as np


def smoothstep(u):
    """3u^2 - 2u^3 on [0, 1], constant outside."""
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)
