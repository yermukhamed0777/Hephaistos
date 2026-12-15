"""Compute a teaching load envelope for a rectangular cantilever case."""

from __future__ import annotations

import argparse
import csv
import math
import sys
from dataclasses import astuple, dataclass, fields

from .case import Case, load_case_file
from .solver import evaluate_case


@dataclass(frozen=True)
class LoadLimit:
    material_id: str
    thickness_mm: float
    mass_g: float
    deflection_limit_n: float
    yield_limit_n: float
    governing_limit_n: float
    governing_constraint: str
    load_reserve_ratio: float


def load_envelope(case: Case) -> tuple[LoadLimit, ...]:
    """Return one limit per inline pair using linear static beam theory."""
    if any(material.catalog_id is not None for material in case.materials):
        raise ValueError("The teaching envelope requires inline properties without catalog IDs.")

    rows = []
    reference_load = case.beam.tip_force_n
    for candidate in evaluate_case(case).candidates:
        deflection_limit = reference_load * (
            case.constraints.max_tip_deflection_m / candidate.tip_deflection_m
        )
        yield_limit = reference_load * (
            candidate.yield_safety_factor / case.constraints.min_yield_safety_factor
        )
        governing_load = min(deflection_limit, yield_limit)
        reserve = governing_load / reference_load
        mass_g = candidate.mass_kg * 1000
        thickness_mm = candidate.thickness_m * 1000
        values = (deflection_limit, yield_limit, reserve, mass_g, thickness_mm)
        if not all(math.isfinite(value) and value > 0 for value in values):
            raise ValueError("A calculated envelope value is outside the model's numerical range.")

        if math.isclose(deflection_limit, yield_limit, rel_tol=1e-12):
            governing = "both"
        elif deflection_limit < yield_limit:
            governing = "deflection"
        else:
            governing = "yield"
        rows.append(
            LoadLimit(
                material_id=candidate.material.material_id,
                thickness_mm=thickness_mm,
                mass_g=mass_g,
                deflection_limit_n=deflection_limit,
                yield_limit_n=yield_limit,
                governing_limit_n=governing_load,
                governing_constraint=governing,
                load_reserve_ratio=reserve,
            )
        )
    return tuple(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_file", help="Metron JSON case using inline teaching properties")
    args = parser.parse_args()
    try:
        rows = load_envelope(load_case_file(args.case_file))
        # Reject unpaired JSON surrogates before writing even the header.
        for row in rows:
            row.material_id.encode("utf-8")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    # Redirected Windows stdout may default to a legacy code page.
    sys.stdout.reconfigure(encoding="utf-8", newline="")
    writer = csv.writer(sys.stdout)
    writer.writerow(field.name for field in fields(LoadLimit))
    writer.writerows(astuple(row) for row in rows)


if __name__ == "__main__":
    main()
