"""Compute a teaching load envelope for a rectangular cantilever case."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import astuple, dataclass, fields

from ._version import __version__
from .case import Case, load_case_file
from .solver import evaluate_case
from .units import M_TO_MM

ENVELOPE_SCHEMA_VERSION = "1.0"

INPUT_POLICY = (
    "Inline teaching properties only: the envelope evaluates every supplied "
    "material against every supplied stock thickness, and rejects any case "
    "whose materials carry catalog IDs. Limits are the applied tip loads at "
    "which one constraint is exactly met; self-weight is reported but not "
    "included, matching the point-load model."
)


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


@dataclass(frozen=True)
class LimitDiagnostics:
    """Where the closed-form model is still defensible, for one pair."""

    material_id: str
    thickness_mm: float
    slenderness_ratio: float
    slender_beam_applicable: bool
    deflection_to_length_ratio: float
    yield_limit_small_deflection_valid: bool
    max_tip_load_yield_n: float
    self_weight_n: float
    self_weight_tip_deflection_mm: float


def _require_inline(case: Case) -> None:
    if any(material.catalog_id is not None for material in case.materials):
        raise ValueError(
            "The teaching envelope requires inline properties without catalog IDs."
        )


def _evaluated_pairs(case: Case) -> tuple[tuple[LoadLimit, LimitDiagnostics], ...]:
    """Return one limit/diagnostics pair per inline material-thickness pair."""
    _require_inline(case)

    pairs = []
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

        diagnostics = LimitDiagnostics(
            material_id=candidate.material.material_id,
            thickness_mm=thickness_mm,
            slenderness_ratio=candidate.slenderness_ratio,
            slender_beam_applicable=candidate.slender_beam_applicable,
            deflection_to_length_ratio=candidate.deflection_to_length_ratio,
            yield_limit_small_deflection_valid=(
                candidate.yield_limit_small_deflection_valid
            ),
            max_tip_load_yield_n=candidate.max_tip_load_yield_n,
            self_weight_n=candidate.self_weight_n,
            self_weight_tip_deflection_mm=(
                candidate.self_weight_tip_deflection_m * M_TO_MM
            ),
        )
        pairs.append(
            (
                LoadLimit(
                    material_id=candidate.material.material_id,
                    thickness_mm=thickness_mm,
                    mass_g=mass_g,
                    deflection_limit_n=deflection_limit,
                    yield_limit_n=yield_limit,
                    governing_limit_n=governing_load,
                    governing_constraint=governing,
                    load_reserve_ratio=reserve,
                ),
                diagnostics,
            )
        )
    return tuple(pairs)


def load_envelope(case: Case) -> tuple[LoadLimit, ...]:
    """Return one limit per inline pair using linear static beam theory."""
    return tuple(limit for limit, _ in _evaluated_pairs(case))


def diagnostics_envelope(case: Case) -> tuple[LimitDiagnostics, ...]:
    """Return the model-validity diagnostics for every inline pair."""
    return tuple(diagnostics for _, diagnostics in _evaluated_pairs(case))


def envelope_dict(case: Case) -> dict[str, object]:
    """Return the teaching envelope as one JSON-ready payload."""
    pairs = _evaluated_pairs(case)
    limits = []
    for limit, diagnostics in pairs:
        limits.append(
            {
                "material_id": limit.material_id,
                "thickness_mm": limit.thickness_mm,
                "mass_g": limit.mass_g,
                "deflection_limit_n": limit.deflection_limit_n,
                "yield_limit_n": limit.yield_limit_n,
                "governing_limit_n": limit.governing_limit_n,
                "governing_limit_n_display": _display(limit.governing_limit_n),
                "governing_constraint": limit.governing_constraint,
                "load_reserve_ratio": limit.load_reserve_ratio,
                "load_reserve_ratio_display": _display(limit.load_reserve_ratio),
                "load_reserve_passes": limit.load_reserve_ratio >= 1.0,
                "diagnostics": {
                    "slenderness_ratio": diagnostics.slenderness_ratio,
                    "slender_beam_applicable": diagnostics.slender_beam_applicable,
                    "deflection_to_length_ratio": (
                        diagnostics.deflection_to_length_ratio
                    ),
                    "yield_limit_small_deflection_valid": (
                        diagnostics.yield_limit_small_deflection_valid
                    ),
                    "max_tip_load_yield_n": diagnostics.max_tip_load_yield_n,
                    "self_weight_n": diagnostics.self_weight_n,
                    "self_weight_tip_deflection_mm": (
                        diagnostics.self_weight_tip_deflection_mm
                    ),
                },
            }
        )

    counts = {"deflection": 0, "yield": 0, "both": 0}
    for limit in (limit for limit, _ in pairs):
        counts[limit.governing_constraint] += 1
    reserves = [limit.load_reserve_ratio for limit, _ in pairs]

    return {
        "schema_version": ENVELOPE_SCHEMA_VERSION,
        "tool": "metron",
        "tool_version": __version__,
        "mode": "load_envelope",
        "input_policy": INPUT_POLICY,
        "case_id": case.case_id,
        "title": case.title,
        "description": case.description,
        "inputs": {
            "beam": {
                "length_m": case.beam.length_m,
                "width_m": case.beam.width_m,
                "tip_force_n": case.beam.tip_force_n,
            },
            "constraints": {
                "max_tip_deflection_m": case.constraints.max_tip_deflection_m,
                "min_yield_safety_factor": case.constraints.min_yield_safety_factor,
            },
            "stock_thicknesses_m": list(case.stock_thicknesses_m),
        },
        "assumptions": {
            "model": "Euler-Bernoulli point load, self-weight excluded from limits",
            "deflection_limit": "tip_force_n * max_tip_deflection_m / tip_deflection_m",
            "yield_limit": "tip_force_n * yield_safety_factor / min_yield_safety_factor",
            "governing_limit_n": "min(deflection_limit_n, yield_limit_n)",
            "load_reserve_ratio": "governing_limit_n / tip_force_n",
            "tie_rule": (
                "Limits equal within 1e-12 relative tolerance report 'both'; "
                "otherwise the smaller limit governs."
            ),
            "diagnostics": (
                "slenderness_ratio = L/t; deflection_to_length_ratio = delta/L "
                "at the applied load; self_weight_tip_deflection_mm is the "
                "3W/8 equivalent tip-load check and is not part of the limits."
            ),
        },
        "limits": limits,
        "summary": {
            "evaluated_count": len(limits),
            "governing_constraint_counts": counts,
            "passing_pair_count": sum(
                1 for reserve in reserves if reserve >= 1.0
            ),
            "min_load_reserve_ratio": min(reserves) if reserves else None,
            "max_load_reserve_ratio": max(reserves) if reserves else None,
        },
    }


def _display(value: float) -> str:
    return format(value, ".6g")


def _emit_json(payload: dict[str, object]) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    # Reject unpaired JSON surrogates before writing anything at all.
    text.encode("utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(text + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_file", help="Metron JSON case using inline teaching properties")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the structured envelope payload instead of CSV rows",
    )
    args = parser.parse_args()
    try:
        case = load_case_file(args.case_file)
        if args.json:
            _emit_json(envelope_dict(case))
            return
        rows = load_envelope(case)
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
