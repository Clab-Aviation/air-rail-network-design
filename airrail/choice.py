"""MNL demand caps from Eqs. (37)–(39) and the two log envelopes in Section 5."""

from functools import lru_cache

import numpy as np
from scipy.special import expit


def log_grid(intervals, spacing, epsilon=1e-6):
    """Include finite endpoints to avoid log(0). Use the reflected grid for log(1-a)."""
    if intervals < 2 or spacing not in {"uniform", "slope"}:
        raise ValueError("Use at least two intervals and uniform or slope spacing")
    create = np.linspace if spacing == "uniform" else np.geomspace
    return create(epsilon, 1 - epsilon, intervals + 1)


@lru_cache(maxsize=32)
def envelope(method, intervals, spacing):
    """Merge the knots of two piecewise linear functions of the same share.

    For concave log(x), secants underestimate and the minimum of tangents
    overestimates. Adjacent tangents meet at ab log(b/a)/(b-a).
    """
    if method not in {"mc", "mr"}:
        raise ValueError("Expected mc or mr")
    x = log_grid(intervals, spacing)
    a, b = x[:-1], x[1:]
    cross = a * b * np.log(b / a) / (b - a)
    tx = np.r_[x[0], cross, x[-1]]
    ty = np.r_[np.log(x[0]), np.log(a) + cross / a - 1, np.log(x[-1])]
    lower = (x, np.log(x))
    upper = (tx, ty)
    left, right = (upper, lower) if method == "mc" else (lower, upper)
    # Both grids have the same endpoints. Reflect interior knots only so
    # roundoff in 1 - (1 - epsilon) cannot create a zero-length segment.
    knots = np.unique(np.r_[left[0], 1 - right[0][1:-1]])
    values = np.interp(knots, *left) - np.interp(1 - knots, *right)
    if not np.all(np.diff(values) > 0):
        raise ArithmeticError("Logit envelope must be increasing")
    return knots, values


def share_cap(utility_difference, method="m", intervals=20, spacing="slope"):
    """Invert the monotone logit bound for a fixed integer frequency."""
    if method == "m":
        return expit(utility_difference)
    x, y = envelope(method, intervals, spacing)
    # Outside the finite log domain use safe one-sided bounds.
    if method == "mc":
        return np.interp(utility_difference, y, x, left=0.0, right=x[-1])
    return np.interp(utility_difference, y, x, left=x[0], right=1.0)


def offset(path):
    """Base utility minus log of the fixed alternatives' total attraction."""
    return path["utility"] - np.logaddexp.reduce(path["outside"])
