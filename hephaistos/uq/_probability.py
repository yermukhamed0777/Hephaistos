"""Conditional integration for two limits sharing one tip load."""

from __future__ import annotations

import math
from fractions import Fraction
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import Variation


# Positive nodes and weights of the symmetric 8-point Gauss-Legendre rule.
_RULE = (
    (0.1834346424956498, 0.3626837833783620),
    (0.5255324099163290, 0.3137066458778873),
    (0.7966664774136267, 0.2223810344533745),
    (0.9602898564975363, 0.1012285362903763),
)


def _conditional(stiff: float, strength: float, e: float, f: float) -> float:
    """Average P(load <= min(stiff * modulus, strength)) at fixed thickness."""
    # Express load and capacities as deviations from the nominal load.
    # This keeps a symmetric interval centered on zero even for tiny f.
    center, radius = stiff - 1, stiff * e
    low, high = center - radius, center + radius
    if not f:
        if strength < 1 or high < 0:
            return 0.
        if low >= 0:
            return 1.
        return high / (2 * radius)

    # The load CDF as a function of stiffness capacity is a linear ramp
    # capped by the yield constraint. Integrate the ramp and plateau over E.
    start, stop = -f, min(f, strength - 1)
    if stop <= start or high <= start:
        return 0.
    if low >= stop:
        return (stop - start) / (2 * f)
    if high == low:
        return (min(low, stop) - start) / (2*f)
    left, right = max(low, start), min(high, stop)
    ramp = max(0., right - left) * ((left - start) + (right - start)) / 2
    plateau = max(0., high - max(low, stop)) * (stop - start)
    return (ramp + plateau) / ((high - low) * 2*f)


def pass_probability(a: float, b: float, variation: Variation) -> float:
    """Integrate over thickness, splitting where an active constraint changes."""
    h, e, f = variation.thickness, variation.modulus, variation.load
    lo, hi = 1 - h, 1 + h
    if min(a * lo**3 * (1 - e), b * lo**2) >= 1 + f:
        return 1.
    if min(a * hi**3 * (1 + e), b * hi**2) < 1 - f:
        return 0.
    ceiling = math.nextafter(1., 0.)  # Only the worst-case test can certify 100%.
    if f and not h and not e:
        # Subtracting 1 from a capacity close to nominal amplifies float error
        # in a narrow load band. Evaluate this single CDF on the decimal inputs
        # so selection and sizing can compare the same probability directly.
        capacity = Fraction(str(min(a, b)))
        width = Fraction(str(f))
        probability = (capacity - 1 + width) / (2 * width)
        return max(0., min(ceiling, float(probability)))
    if not h:
        return min(ceiling, _conditional(a, b, e, f))
    if not e and not f:
        critical = max((1 / a)**(1/3), math.sqrt(1 / b))
        return max(0., min(ceiling, .5 + (1 - critical) / (2 * h)))

    cuts = set()
    for modulus in (1 - e, 1 + e):
        cuts.add(b / (a * modulus))
        for load in (1 - f, 1 + f):
            cuts.add((load / (a * modulus))**(1/3))
            cuts.add(math.sqrt(load / b))
    # Bound the relative length of panels even for very broad tolerances.
    x = lo
    while x * 1.25 < hi:
        x *= 1.25
        cuts.add(x)
    points = [lo, *sorted(x for x in cuts if lo < x < hi), hi]
    terms = []
    for left, right in zip(points, points[1:]):
        for node, weight in _RULE:
            for sign in (-1, 1):
                t = (left + right + sign * node * (right - left)) / 2
                p = _conditional(a * t**3, b * t**2, e, f)
                terms.append(weight * (right - left) * p)
    return min(ceiling, math.fsum(terms) / (2 * (hi - lo)))
