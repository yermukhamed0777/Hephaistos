"""Compute a teaching load envelope for a rectangular cantilever case."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import astuple, dataclass
from pathlib import Path
from typing import Any

from ._version import __version__
from .case import Case, load_case_file
from .catalog import CatalogResolutionError, load_catalog_file, validate_catalog
from .solver import (
    DEFLECTION_REJECTION,
    EVIDENCE_REJECTION,
    STRENGTH_REJECTION,
    CandidateResult,
    evaluate_case,
)
from .units import M_TO_MM

ENVELOPE_SCHEMA_VERSION = "1.0"

INPUT_POLICY = (
    "Every supplied material is evaluated against every supplied stock "
    "thickness. Materials may carry catalog IDs resolved through a validated "
    "catalog; when a material carries catalog IDs the catalog is required. A "
    "pair whose yield evidence is not applicable is withheld: yield_limit_n is "
    "null rather than estimated. Limits are the applied tip loads at which one "
    "constraint is exactly met; self-weight is reported but not included, "
    "matching the point-load model."
)

# Stable CSV header: the eight strictly numeric columns of the original CLI.
CSV_COLUMNS = (
    "material_id",
    "thickness_mm",
    "mass_g",
    "deflection_limit_n",
    "yield_limit_n",
    "governing_limit_n",
    "governing_constraint",
    "load_reserve_ratio",
)

WITHHELD = "lacks_applicable_evidence"


class EnvelopeError(ValueError):
    """An envelope input error carrying a stable diagnostic code and path."""

    def __init__(self, code: str, message: str, path: str = "$.materials") -> None:
        super().__init__(message)
        self.code = code
        self.path = path


@dataclass(frozen=True)
class LoadLimit:
    material_id: str
    thickness_mm: float
    mass_g: float
    deflection_limit_n: float | None
    yield_limit_n: float | None
    governing_limit_n: float | None
    governing_constraint: str
    load_reserve_ratio: float | None
    passes: bool = False
    evidence_status: str = "inline"
    failed_constraints: tuple[str, ...] = ()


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


def _load_catalog(catalog: Any) -> dict[str, Any] | None:
    """Normalize a path, mapping, or None into a validated catalog mapping."""
    if catalog is None:
        return None
    if isinstance(catalog, (str, Path)):
        try:
            return load_catalog_file(catalog)
        except OSError:
            raise
        except ValueError as exc:
            raise EnvelopeError("invalid_catalog", str(exc), path="$.catalog") from exc
    try:
        return validate_catalog(catalog)
    except ValueError as exc:
        raise EnvelopeError("invalid_catalog", str(exc), path="$.catalog") from exc


def _require_catalog(case: Case, catalog: object) -> None:
    if catalog is None and any(
        material.catalog_id is not None for material in case.materials
    ):
        raise EnvelopeError(
            "catalog_required",
            "A material references a catalog ID. Supply its catalog to compute the load envelope.",
            path="$.catalog",
        )


def _evidence_status(candidate: CandidateResult) -> str:
    if EVIDENCE_REJECTION in candidate.rejection_codes:
        return "withheld"
    evidence = candidate.yield_evidence
    if evidence is not None and evidence.from_catalog:
        return "catalog"
    return "inline"


def _failed_constraints(candidate: CandidateResult) -> tuple[str, ...]:
    """Mirror ``metron.report`` selection failure names for one candidate."""
    failed: list[str] = []
    if DEFLECTION_REJECTION in candidate.rejection_codes:
        failed.append("tip_deflection")
    if STRENGTH_REJECTION in candidate.rejection_codes:
        failed.append("yield_safety")
    if EVIDENCE_REJECTION in candidate.rejection_codes:
        failed.append(EVIDENCE_REJECTION)
    return tuple(failed)


def _numerical_range() -> ValueError:
    return ValueError("A calculated envelope value is outside the model's numerical range.")


def _evaluated_pairs(
    case: Case, catalog: Any = None
) -> tuple[tuple[LoadLimit, LimitDiagnostics], ...]:
    """Return one limit/diagnostics pair per material-thickness pair."""
    catalog_document = _load_catalog(catalog)
    _require_catalog(case, catalog_document)

    evaluation = evaluate_case(case, catalog=catalog_document)
    pairs = []
    reference_load = case.beam.tip_force_n
    for candidate in evaluation.candidates:
        withheld = EVIDENCE_REJECTION in candidate.rejection_codes
        mass_g = candidate.mass_kg * 1000
        thickness_mm = candidate.thickness_m * M_TO_MM
        if not all(math.isfinite(value) and value > 0 for value in (mass_g, thickness_mm)):
            raise _numerical_range()
        deflection_limit = None
        if candidate.tip_deflection_m is not None and candidate.tip_deflection_m > 0:
            deflection_limit = reference_load * (
                case.constraints.max_tip_deflection_m / candidate.tip_deflection_m
            )
            if not (math.isfinite(deflection_limit) and deflection_limit > 0):
                raise _numerical_range()
        if deflection_limit is None and not withheld:
            raise _numerical_range()

        if withheld:
            # Fail closed: never warrant a yield load from inapplicable evidence.
            yield_limit = None
            governing_load = None
            reserve = None
            governing = WITHHELD
        else:
            yield_limit = reference_load * (
                candidate.yield_safety_factor / case.constraints.min_yield_safety_factor
            )
            governing_load = min(deflection_limit, yield_limit)
            reserve = governing_load / reference_load
            values = (deflection_limit, yield_limit, reserve)
            if not all(math.isfinite(value) and value > 0 for value in values):
                raise _numerical_range()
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
                    passes=candidate.meets_all_constraints and not withheld,
                    evidence_status=_evidence_status(candidate),
                    failed_constraints=_failed_constraints(candidate),
                ),
                diagnostics,
            )
        )
    return tuple(pairs)


def load_envelope(case: Case, catalog: Any = None) -> tuple[LoadLimit, ...]:
    """Return one limit per pair using linear static beam theory."""
    return tuple(limit for limit, _ in _evaluated_pairs(case, catalog))


def diagnostics_envelope(
    case: Case, catalog: Any = None
) -> tuple[LimitDiagnostics, ...]:
    """Return the model-validity diagnostics for every pair."""
    return tuple(diagnostics for _, diagnostics in _evaluated_pairs(case, catalog))


def envelope_dict(case: Case, catalog: Any = None) -> dict[str, object]:
    """Return the teaching envelope as one JSON-ready payload."""
    pairs = _evaluated_pairs(case, catalog)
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
                "load_reserve_passes": limit.passes,
                "passes": limit.passes,
                "evidence_status": limit.evidence_status,
                "failed_constraints": list(limit.failed_constraints),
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
    withheld_count = 0
    for limit in (limit for limit, _ in pairs):
        if limit.governing_constraint == WITHHELD:
            withheld_count += 1
        else:
            counts[limit.governing_constraint] += 1
    if withheld_count:
        counts[WITHHELD] = withheld_count
    reserves = [
        limit.load_reserve_ratio
        for limit, _ in pairs
        if limit.load_reserve_ratio is not None
    ]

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
            "withheld": (
                "When yield evidence is not applicable the pair is withheld: "
                "yield_limit_n, governing_limit_n and load_reserve_ratio are "
                "null and the pair never passes."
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
            "passing_pair_count": sum(1 for limit, _ in pairs if limit.passes),
            "withheld_pair_count": withheld_count,
            "min_load_reserve_ratio": min(reserves) if reserves else None,
            "max_load_reserve_ratio": max(reserves) if reserves else None,
        },
    }


def _display(value: float | None) -> str | None:
    return None if value is None else format(value, ".6g")


def _emit_json(payload: dict[str, object]) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    # Reject unpaired JSON surrogates before writing anything at all.
    text.encode("utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(text + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_file", help="Metron JSON case file")
    parser.add_argument(
        "--catalog",
        help="path to a materials catalog JSON file (required for cases with catalog IDs)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the structured envelope payload instead of CSV rows",
    )
    args = parser.parse_args()
    try:
        case = load_case_file(args.case_file)
        catalog = _load_catalog(args.catalog)
        if args.json:
            _emit_json(envelope_dict(case, catalog))
            return
        rows = load_envelope(case, catalog)
        # Reject unpaired JSON surrogates before writing even the header.
        for row in rows:
            row.material_id.encode("utf-8")
        if any(
            row.yield_limit_n is None
            or row.governing_limit_n is None
            or row.load_reserve_ratio is None
            for row in rows
        ):
            raise EnvelopeError(
                "withheld_envelope",
                "At least one pair has no applicable yield evidence; the CSV "
                "envelope requires strictly numeric limits.",
            )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    # Redirected Windows stdout may default to a legacy code page.
    sys.stdout.reconfigure(encoding="utf-8", newline="")
    writer = csv.writer(sys.stdout)
    writer.writerow(CSV_COLUMNS)
    writer.writerows(astuple(row)[: len(CSV_COLUMNS)] for row in rows)


if __name__ == "__main__":
    main()
