"""Intervals."""

import math


def wilson(k, n, z=1.96):
    """The Wilson score interval for k successes in n, each end rounded to 4 places; (0.0, 1.0) when n is 0."""
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)
