"""Optional uncertainty analysis for Metron's inline rectangular cantilevers."""

from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass
from statistics import mean, stdev

from hephaistos.api import Metron

from ._probability import pass_probability

__all__ = [
    "Design", "Sensitivity", "Simulation", "Variation", "designs",
    "select_stock", "sobol", "thickness_trials",
]


def _number(x: float) -> bool:
    return type(x) is int or (isinstance(x, float) and math.isfinite(x))


@dataclass(frozen=True)
class Variation:
    """Independent uniform relative half-widths, e.g. thickness=0.05 for ±5%."""

    thickness: float = 0.0
    modulus: float = 0.0
    load: float = 0.0

    def __post_init__(self):
        for name, value in vars(self).items():
            if not _number(value) or not 0 <= value < 1:
                raise ValueError(f"{name} must be a finite fraction in [0, 1)")
            if 0 < value < 1e-8:
                raise ValueError(f"{name} is below numerical resolution (1e-8)")


@dataclass(frozen=True)
class Design:
    """Nominal stock and ratios of limiting load to nominal load."""

    material_id: str
    thickness_mm: float
    mass_g: float
    deflection_mm: float
    stiffness_margin: float
    yield_margin: float

    def __post_init__(self):
        for name, value in vars(self).items():
            if name != "material_id" and (not _number(value) or value <= 0):
                raise ValueError(f"{name} must be positive and finite")

    def _scale(self, ratio: float) -> Design:
        return Design(
            self.material_id, self.thickness_mm * ratio, self.mass_g * ratio,
            self.deflection_mm / ratio**3, self.stiffness_margin * ratio**3,
            self.yield_margin * ratio**2,
        )

    def reliability(self, variation: Variation) -> float:
        """Probability of satisfying both the deflection and yield limits."""
        return pass_probability(self.stiffness_margin, self.yield_margin, variation)

    def simulate(self, variation: Variation, *, trials: int, seed: int) -> Simulation:
        """Evaluate one fixed design. Use matching seeds for paired comparisons."""
        rng = _generator(trials, seed)
        h, e, f = variation.thickness, variation.modulus, variation.load
        samples = []
        deflection = strength = failures = 0
        for _ in range(trials):
            t = rng.uniform(1 - h, 1 + h)
            modulus = rng.uniform(1 - e, 1 + e)
            force = rng.uniform(1 - f, 1 + f)
            scale = modulus * t**3
            samples.append(self.deflection_mm * force / scale)
            flex = force > self.stiffness_margin * scale
            weak = force > self.yield_margin * t**2
            deflection += flex
            strength += weak
            failures += flex or weak
        samples.sort()
        return Simulation(
            trials, seed, failures, deflection, strength, mean(samples), stdev(samples),
            samples[math.ceil(.025 * trials) - 1], samples[math.ceil(.975 * trials) - 1],
        )

    def minimum_size(self, variation: Variation, target: float) -> Design:
        """Least continuous nominal thickness for this material at a target probability."""
        _validate_target(target)
        # Worst-case bounds provide a feasible upper bracket for both constraints.
        force = 1 + variation.load
        high = max(
            (force / (self.stiffness_margin * (1 - variation.modulus))) ** (1 / 3),
            math.sqrt(force / self.yield_margin),
        ) / (1 - variation.thickness)
        high *= 1 + 1e-12
        low = 0.0
        for _ in range(52):
            mid = (low + high) / 2
            if self._scale(mid).reliability(variation) >= target:
                high = mid
            else:
                low = mid
        return self._scale(high)


def designs(model: Metron) -> tuple[Design, ...]:
    """Load nominal candidates, including ones that fail at nominal thickness."""
    if any(m.catalog_id for m in model.case.materials):
        raise ValueError("UQ requires inline materials; catalog thickness bands are unsupported")
    limits = model.case.constraints
    return tuple(
        Design(
            c.material.material_id, c.thickness_m * 1000, c.mass_kg * 1000,
            c.tip_deflection_m * 1000, limits.max_tip_deflection_m / c.tip_deflection_m,
            c.yield_safety_factor / limits.min_yield_safety_factor,
        )
        for c in model.evaluate().candidates
    )


def _validate_target(target: float) -> None:
    if not _number(target) or not 0 < target <= 1:
        raise ValueError("target must be a probability in (0, 1]")


def select_stock(model: Metron, variation: Variation, target: float) -> Design | None:
    """Select before measurement by nominal mass, using Metron's tie order."""
    _validate_target(target)

    def qualifies(d: Design) -> bool:
        # For load alone compare capacities to the load quantile directly.
        # Inverting the CDF first can reject exact boundary stock by a few ulps.
        if variation.load and not variation.thickness and not variation.modulus:
            required = 1 + (2 * target - 1) * variation.load
            return min(d.stiffness_margin, d.yield_margin) >= required
        return d.reliability(variation) >= target

    return min(
        (d for d in designs(model) if qualifies(d)),
        key=lambda d: (d.mass_g, d.material_id, d.thickness_mm),
        default=None,
    )


def _generator(trials: int, seed: int) -> random.Random:
    if type(trials) is not int or trials < 2 or type(seed) is not int:
        raise ValueError("trials must be an integer >= 2 and seed an integer")
    return random.Random(seed)


@dataclass(frozen=True)
class Simulation:
    trials: int
    seed: int
    failures: int
    deflection_failures: int
    yield_failures: int
    mean_mm: float
    sd_mm: float
    p025_mm: float
    p975_mm: float

    @property
    def failure_probability(self) -> float:
        return self.failures / self.trials

    @property
    def wilson95(self) -> tuple[float, float]:
        """Wilson interval for sampling uncertainty of the joint failure rate."""
        z = 1.959963984540054
        n, p = self.trials, self.failure_probability
        center = p + z*z / (2*n)
        half = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n))
        denom = 1 + z*z/n
        lower = 0.0 if self.failures == 0 else (center - half) / denom
        upper = 1.0 if self.failures == n else (center + half) / denom
        return lower, upper


def thickness_trials(
    model: Metron, tolerance: float, *, trials: int, seed: int
) -> Counter[Design | None]:
    """UQ-1/2: count lightest passing specimens after measuring each thickness."""
    stock = designs(model)
    u = Variation(thickness=tolerance).thickness
    rng = _generator(trials, seed)
    counts = Counter()
    for _ in range(trials):
        best = winner = None
        for d in stock:
            t = rng.uniform(1 - u, 1 + u)
            if d.stiffness_margin * t**3 >= 1 and d.yield_margin * t**2 >= 1:
                key = (d.mass_g * t, d.material_id, d.thickness_mm * t)
                if best is None or key < best:
                    best, winner = key, d
        counts[winner] += 1
    return counts


@dataclass(frozen=True)
class Sensitivity:
    first: float
    total: float


def sobol(variation: Variation) -> dict[str, Sensitivity]:
    """Exact deflection variance shares for the three independent factors."""
    h, e, f = variation.thickness, variation.modulus, variation.load
    # Squared coefficients of variation of H^-3, E^-1 and F.
    # The small-width series avoids subtracting two nearly equal numbers.
    modulus = e**2 / 3 if e < 1e-4 else (e / math.atanh(e))**2 / (1 - e**2) - 1
    v = {
        "thickness": h**2 * (3 + h**2 / 5) / (1 - h**2),
        "modulus": modulus,
        "load": f**2 / 3,
    }
    a, b, c = v.values()
    variance = a + b + c + a*b + a*c + b*c + a*b*c
    if not variance:
        raise ValueError("Sobol indices are undefined for zero variance")
    return {
        name: Sensitivity(x / variance, x * math.prod(
            1 + y for other, y in v.items() if other != name
        ) / variance)
        for name, x in v.items()
    }
