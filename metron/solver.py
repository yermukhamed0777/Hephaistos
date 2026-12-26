"""Evaluate every material/thickness pair and select the lightest feasible one."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace

from .beam import (
    beam_mass,
    deflection_to_length_ratio,
    MAX_SMALL_DEFLECTION_RATIO,
    MIN_SLENDERNESS_RATIO,
    maximum_bending_stress,
    max_tip_load_for_yield,
    second_moment_of_area,
    self_weight_force,
    self_weight_tip_deflection,
    slenderness_ratio,
    tip_deflection,
    yield_safety_factor,
)
from .case import Case, Material
from .units import M_TO_MM
from .catalog import (
    CODE_AMBIGUOUS_RECORD,
    CODE_DUPLICATE_MATERIAL,
    CODE_INVALID_RECORD,
    CatalogResolutionError,
)

STATUS_FEASIBLE = "feasible"
STATUS_NO_FEASIBLE_CANDIDATE = "no_feasible_candidate"

DEFLECTION_REJECTION = "tip_deflection_exceeds_limit"
STRENGTH_REJECTION = "yield_safety_below_minimum"
EVIDENCE_REJECTION = "lacks_applicable_evidence"

TIE_BREAK_RULE = (
    "Lowest mass_kg. Exact ties are resolved by material_id in ascending "
    "Unicode code-point order, then thickness_m in ascending order."
)


def _parse_interval(value: object) -> tuple[float, float, bool, bool] | None:
    """Parse a documented nonnegative thickness interval in millimetres."""
    if not isinstance(value, str):
        return None
    interval = value.strip()
    if len(interval) < 5 or interval[0] not in "([" or interval[-1] not in ")]":
        return None
    try:
        lo, hi = (float(bound.strip()) for bound in interval[1:-1].split(","))
    except ValueError:
        return None
    if not math.isfinite(lo) or not math.isfinite(hi) or not 0 <= lo < hi:
        return None
    return lo, hi, interval[0] == "[", interval[-1] == "]"


def _is_within_interval(
    lo: float, hi: float, left_incl: bool, right_incl: bool,
    thickness_m: float,
) -> bool:
    """Check if thickness_m falls within [lo, hi] with given inclusivity."""
    if left_incl and right_incl:
        return lo <= thickness_m <= hi
    elif left_incl and not right_incl:
        return lo <= thickness_m < hi
    elif not left_incl and right_incl:
        return lo < thickness_m <= hi
    else:  # not left_incl and not right_incl
        return lo < thickness_m < hi


class NumericalRangeError(ValueError):
    """Finite inputs produced a result outside the representable float range."""


_PRODUCT_FORM_ALIASES = {
    "extrusion": "extrusion",
    "extrusions": "extrusion",
    "extruded": "extrusion",
    "extruded profile": "extrusion",
    "extruded profiles": "extrusion",
    "extruded shape": "extrusion",
    "extruded shapes": "extrusion",
    "extruded stock": "extrusion",
}


def _canonical_product_form(value: str) -> str:
    """Normalize a product-form label for comparison."""
    key = " ".join(value.strip().lower().replace("-", " ").split())
    return _PRODUCT_FORM_ALIASES.get(key, key)


def _product_form_matches(material: Material, prop: dict) -> bool:
    """A catalog record without a product_form imposes no form restriction."""
    required = prop.get("product_form")
    if not isinstance(required, str) or not required.strip():
        return True
    declared = material.product_form
    if not isinstance(declared, str) or not declared.strip():
        return False
    return _canonical_product_form(declared) == _canonical_product_form(required)


def _catalog_yield_forms(material: Material, catalog: dict | None) -> tuple[str, ...]:
    """Product forms required by the referenced catalog's yield records."""
    if material.catalog_id is None or catalog is None:
        return ()
    selected = next(
        (record for record in catalog.get("materials", []) if record.get("id") == material.catalog_id),
        None,
    )
    if selected is None:
        return ()
    forms = set()
    for prop in selected.get("properties", []):
        form = prop.get("product_form") if prop.get("property") == "yield_strength_mpa" else None
        if isinstance(form, str) and form.strip():
            forms.add(_canonical_product_form(form))
    return tuple(sorted(forms))


@dataclass(frozen=True)
class YieldEvidence:
    """The yield value actually used for one candidate and where it came from.

    Built by the solver's resolution step, so a report never has to infer it
    from a material ID or parse a human-readable note.
    """

    value_pa: float
    basis: str                        # "minimum", "typical" or "inline"
    from_catalog: bool
    applies: bool
    catalog_id: str | None = None
    document_identity: str | None = None
    source_url: str | None = None
    source_location: str | None = None
    source_note: str | None = None
    product_form: str | None = None
    thickness_interval_mm: str | None = None
    missing: str | None = None        # stable code when applies is False
    reason: str | None = None          # human-readable explanation

    @property
    def is_nominal(self) -> bool:
        """True when a catalog-backed case fell back to its inline value."""
        return self.catalog_id is not None and not self.applies


def _resolve_yield_from_catalog(
    material: Material,
    thickness_m: float,
    catalog: dict | None,
) -> YieldEvidence:
    """Return the yield used and the structured evidence behind it.

    A uniquely applicable catalog record is used when its thickness interval
    contains the candidate and its product form matches. Otherwise the inline
    nominal value is kept for the screening calculation, ``applies`` is false
    for catalog-backed materials, and the reason prevents selection.
    """
    inline = YieldEvidence(
        value_pa=material.yield_strength_pa,
        basis="inline",
        from_catalog=False,
        applies=True,
    )
    if material.catalog_id is None:
        return inline
    if catalog is None:
        return replace(
            inline,
            catalog_id=material.catalog_id,
            applies=False,
            missing="catalog_missing",
            reason="catalog not supplied",
        )

    selected = next(
        (record for record in catalog.get("materials", []) if record.get("id") == material.catalog_id),
        None,
    )
    if selected is None:
        return replace(
            inline,
            catalog_id=material.catalog_id,
            applies=False,
            missing="catalog_record_missing",
            reason="catalog record not found",
        )

    thickness_mm = thickness_m * 1e3
    applicable = []
    interval_matched = False
    form_mismatch = False
    for prop in selected.get("properties", []):
        if prop.get("property") != "yield_strength_mpa":
            continue
        interval = _parse_interval(prop.get("thickness_interval_mm"))
        if interval is None or not _is_within_interval(*interval, thickness_mm):
            continue
        interval_matched = True
        if not _product_form_matches(material, prop):
            form_mismatch = True
            continue
        value = prop.get("value_mpa")
        basis = prop.get("typical_or_minimum")
        note = prop.get("source_applicability")
        if (
            not isinstance(value, (float, int)) or isinstance(value, bool)
            or not math.isfinite(value) or value <= 0
            or basis not in ("typical", "minimum")
            or not isinstance(note, str) or not note.strip()
        ):
            continue
        applicable.append(prop)

    if len(applicable) == 1:
        prop = applicable[0]
        url = prop.get("url")
        location = prop.get("page_table_row")
        return YieldEvidence(
            value_pa=prop["value_mpa"] * 1e6,
            basis=prop["typical_or_minimum"],
            from_catalog=True,
            applies=True,
            catalog_id=material.catalog_id,
            document_identity=prop.get("document_identity"),
            source_url=url if isinstance(url, str) and url.strip() else None,
            source_location=(
                location if isinstance(location, str) and location.strip() else None
            ),
            source_note=prop.get("source_applicability"),
            product_form=prop.get("product_form"),
            thickness_interval_mm=prop.get("thickness_interval_mm"),
        )

    if len(applicable) > 1:
        missing = "ambiguous_record"
        reason = "multiple catalog yield records apply to this stock"
    elif form_mismatch:
        missing = "product_form_mismatch"
        reason = (
            f"product form {material.product_form or 'none'} does not match the catalog "
            "yield record"
        )
    elif interval_matched:
        missing = "incomplete_record"
        reason = "the catalog yield record is incomplete"
    else:
        missing = "thickness_out_of_range"
        reason = f"no catalog yield interval contains {thickness_mm:g} mm"
    return replace(
        inline,
        catalog_id=material.catalog_id,
        applies=False,
        missing=missing,
        reason=reason,
    )


# Authoritative catalog fields for the properties resolved deterministically
# below. The convenience fields (value_pa, value_g_cm3) are never read, so a
# stale convenience value cannot change a design.
_PROPERTY_FIELDS: dict[str, tuple[str, float, str]] = {
    "elastic_modulus_gpa": ("value_gpa", 1e9, "GPa"),
    "density_kg_m3": ("value_kg_m3", 1.0, "kg/m^3"),
}


def _resolve_property_from_catalog(
    material: Material,
    thickness_m: float,
    catalog: dict | None,
    property_name: str,
    default_value: float,
) -> float:
    """Resolve a stiffness or density property from the catalog deterministically.

    Only the properties whose catalog record is a plain value plus an optional
    thickness interval are resolved here. Yield strength keeps its own evidence
    contract in :func:`_resolve_yield_from_catalog`.

    The contract, in order:

    * Inline material (no ``catalog_id``) or no catalog: the inline value.
    * No catalog record with this id: the inline value.
    * No record for this property: the inline value.
    * Exactly one applicable record: its value, converted to SI.
    * Two or more applicable records: :class:`CatalogResolutionError`. The
      result must never depend on record order, so the solver neither picks a
      record nor averages them.
    * No applicable record (every interval excludes the thickness): the inline
      value.

    A record applies when its ``thickness_interval_mm`` contains the candidate
    thickness, or when the interval is ``null``, which documents that the value
    is available at every thickness. A record whose value field is JSON ``null``
    is missing an authoritative value and is rejected at any thickness it
    claims to cover; it is not skipped and does not fall back to the inline
    value. Any other unusable value or interval raises
    :class:`CatalogResolutionError` instead of silently becoming an engineering
    input.

    Parameters
    ----------
    material : Material
        The material instance with optional catalog_id.
    thickness_m : float
        Thickness in metres for interval checking.
    catalog : dict or None
        Material catalog dict as loaded from materials_catalog.json.
    property_name : str
        Name of the property to resolve: "elastic_modulus_gpa" or
        "density_kg_m3".
    default_value : float
        The material's inline value in SI units.

    Returns
    -------
    float
        The resolved property value in SI units.
    """
    catalog_id = material.catalog_id
    if catalog_id is None or catalog is None:
        return default_value

    value_field, multiplier, source_unit = _PROPERTY_FIELDS[property_name]
    record = _single_catalog_record(catalog, catalog_id)
    if record is None:
        return default_value
    rows = [
        prop
        for prop in record.get("properties", [])
        if prop.get("property") == property_name
    ]
    if not rows:
        return default_value

    thickness_mm = thickness_m * 1e3
    applicable: list[tuple[tuple[float, float, bool, bool], str, float]] = []
    # Stabilize the first diagnostic even if several rows are malformed.
    # This ordering never breaks ties between applicable property values.
    rows.sort(key=lambda p: (
        repr(p.get("thickness_interval_mm")), value_field in p, repr(p.get(value_field))
    ))
    for prop in rows:
        interval = _catalog_applicability(
            catalog_id, property_name, prop, thickness_mm
        )
        if interval is not None and not _is_within_interval(*interval, thickness_mm):
            continue
        if value_field not in prop:
            raise CatalogResolutionError(
                code=CODE_INVALID_RECORD,
                catalog_id=catalog_id,
                property_name=property_name,
                thickness_m=thickness_m,
                message=(
                    f"catalog material {catalog_id!r}: property {property_name!r} "
                    f"omits the authoritative {value_field} at {thickness_mm:g} mm. "
                    f"Expected a finite positive number in {source_unit}."
                ),
            )
        raw_value = prop[value_field]
        if raw_value is None:
            raise CatalogResolutionError(
                code=CODE_INVALID_RECORD,
                catalog_id=catalog_id,
                property_name=property_name,
                thickness_m=thickness_m,
                message=(
                    f"catalog material {catalog_id!r}: property {property_name!r} "
                    f"has a JSON null {value_field} at {thickness_mm:g} mm. "
                    f"Expected a finite positive number in {source_unit}; a null "
                    "value is missing, not an unknown that may be ignored."
                ),
            )
        value = _finite_positive_number(raw_value)
        if value is None or not math.isfinite(value * multiplier):
            raise CatalogResolutionError(
                code=CODE_INVALID_RECORD,
                catalog_id=catalog_id,
                property_name=property_name,
                thickness_m=thickness_m,
                message=(
                    f"catalog material {catalog_id!r}: property {property_name!r} "
                    f"has no usable {value_field} at {thickness_mm:g} mm. Expected "
                    f"a finite positive number in {source_unit} representable in SI; got {raw_value!r}."
                ),
            )
        applicable.append((_interval_sort_key(interval), _interval_text(interval), value))

    if len(applicable) == 1:
        _, _, value = applicable[0]
        return value * multiplier

    if len(applicable) > 1:
        applicable.sort(key=lambda item: item[0])
        texts = ", ".join(item[1] for item in applicable)
        raise CatalogResolutionError(
            code=CODE_AMBIGUOUS_RECORD,
            catalog_id=catalog_id,
            property_name=property_name,
            thickness_m=thickness_m,
            message=(
                f"catalog material {catalog_id!r}: property {property_name!r} is "
                f"ambiguous at {thickness_mm:g} mm because {len(applicable)} "
                f"records apply ({texts}). Ambiguous records are rejected instead "
                "of choosing one by record order; keep the applicable thickness "
                "ranges disjoint."
            ),
        )

    return default_value


def _single_catalog_record(catalog: dict, catalog_id: str) -> dict | None:
    """Return the one catalog record with this id, or None when absent."""
    matches = [
        record
        for record in catalog.get("materials", [])
        if record.get("id") == catalog_id
    ]
    if len(matches) > 1:
        raise CatalogResolutionError(
            code=CODE_DUPLICATE_MATERIAL,
            catalog_id=catalog_id,
            property_name=None,
            thickness_m=None,
            message=(
                f"catalog material {catalog_id!r} appears {len(matches)} times. "
                "Catalog ids must be unique so that a property lookup cannot "
                "depend on record order."
            ),
        )
    return matches[0] if matches else None


def _finite_positive_number(value: object) -> float | None:
    """Return the value as a finite positive float, or None when unusable."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except (OverflowError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0.0:
        return None
    return number


def _catalog_applicability(
    catalog_id: str,
    property_name: str,
    prop: dict,
    thickness_mm: float,
) -> tuple[float, float, bool, bool] | None:
    """Parse a record's thickness interval; None means every thickness.

    A malformed interval is rejected because the solver cannot tell whether the
    record covers the candidate; falling back to the inline value would let a
    typo silently change the design.
    """
    raw = prop.get("thickness_interval_mm")
    if raw is None:
        return None
    interval = _parse_interval(raw)
    if interval is None:
        raise CatalogResolutionError(
            code=CODE_INVALID_RECORD,
            catalog_id=catalog_id,
            property_name=property_name,
            thickness_m=thickness_mm / 1e3,
            message=(
                f"catalog material {catalog_id!r}: property {property_name!r} has "
                f"an unusable thickness_interval_mm {raw!r} at {thickness_mm:g} mm. "
                'Use two finite bounds such as "[3, 6)" or null for all thicknesses.'
            ),
        )
    return interval


def _interval_text(interval: tuple[float, float, bool, bool] | None) -> str:
    """Canonical description used in diagnostics, independent of record order."""
    if interval is None:
        return "all thicknesses"
    lo, hi, left_inclusive, right_inclusive = interval
    return (
        f"{'[' if left_inclusive else '('}{lo:g}, {hi:g}"
        f"{']' if right_inclusive else ')'}"
    )


def _interval_sort_key(
    interval: tuple[float, float, bool, bool] | None,
) -> tuple[float, float, bool, bool]:
    """Order applicable records by their documented coverage, not their index."""
    if interval is None:
        return (0.0, math.inf, True, True)
    return interval


def _require_representable(
    values: dict[str, float],
    material_id: str,
    thickness_m: float,
) -> None:
    for name, value in values.items():
        if not math.isfinite(value) or value <= 0.0:
            raise NumericalRangeError(
                f"Calculation of {name} for material {material_id!r} at "
                f"thickness {thickness_m * 1.0e3:g} mm produced a non-finite "
                "or non-positive value. The inputs are outside the numeric "
                "range supported by this model."
            )


def _diagnostic(function: Callable[..., float], *args: float) -> float | None:
    """A missing range-limited teaching value must not reject a finite design."""
    try:
        value = function(*args)
    except (ArithmeticError, ValueError):
        return None
    return value if math.isfinite(value) and value > 0 else None


@dataclass(frozen=True)
class CandidateResult:
    """One material and one stock thickness, evaluated in SI."""

    material: Material
    thickness_m: float
    second_moment_m4: float
    max_bending_stress_pa: float
    tip_deflection_m: float
    mass_kg: float
    yield_safety_factor: float
    deflection_passes: bool
    yield_passes: bool
    rejection_codes: tuple[str, ...]
    outcome_category: str
    governing_property: str | None
    governing_source: str | None
    uses_typical: bool
    reference_note: str | None
    yield_evidence: YieldEvidence | None = None
    # Numerical control under the values used, independent of evidence eligibility.
    governing_constraint: str | None = None
    deflection_utilization: float | None = None
    yield_utilization: float | None = None
    # Model-validity diagnostics: teaching aids, never pass/fail inputs.
    slenderness_ratio: float | None = None
    slender_beam_applicable: bool | None = None
    deflection_to_length_ratio: float | None = None
    yield_limit_small_deflection_valid: bool | None = None
    max_tip_load_yield_n: float | None = None
    self_weight_n: float | None = None
    self_weight_tip_deflection_m: float | None = None

    @property
    def self_weight_tip_deflection_mm(self) -> float | None:
        if self.self_weight_tip_deflection_m is None:
            return None
        value = self.self_weight_tip_deflection_m * M_TO_MM
        return value if math.isfinite(value) else None

    @property
    def meets_all_constraints(self) -> bool:
        return not self.rejection_codes

    @property
    def selection_key(self) -> tuple[float, str, float]:
        """Deterministic ordering used only to pick among feasible candidates."""
        return (self.mass_kg, self.material.material_id, self.thickness_m)


@dataclass(frozen=True)
class Evaluation:
    """The complete candidate set and the deterministic selection outcome."""

    case: Case
    candidates: tuple[CandidateResult, ...]
    selected: CandidateResult | None
    status: str

    @property
    def feasible_candidates(self) -> tuple[CandidateResult, ...]:
        return tuple(c for c in self.candidates if c.meets_all_constraints)


def evaluate_case(
    case: Case,
    *,
    catalog: dict | None = None,
) -> Evaluation:
    """Evaluate all pairs and choose the lightest that satisfies both limits.

    A candidate passes a limit when it is equal to it (inclusive boundary).
    No value is rounded before comparison or selection.

    Parameters
    ----------
    case : Case
        The validated case with geometry, constraints, and materials.
    catalog : dict or None
        Optional material catalog dict as loaded from materials_catalog.json.
        When provided, thickness-dependent yield resolution and source
        citations are activated for materials that reference the catalog.

    Returns
    -------
    Evaluation
        The complete candidate set and the deterministic selection outcome.
    """
    beam = case.beam
    limits = case.constraints
    candidates: list[CandidateResult] = []

    for material in case.materials:
        has_catalog_ref = material.catalog_id is not None
        required_forms = _catalog_yield_forms(material, catalog)
        declared_form = (
            _canonical_product_form(material.product_form)
            if isinstance(material.product_form, str) and material.product_form.strip()
            else None
        )
        form_note = None
        if required_forms and declared_form not in required_forms:
            form_note = (
                f"catalog yield evidence requires product form "
                f"{'/'.join(required_forms)}; case declares {material.product_form or 'none'}"
            )
        for thickness_m in case.stock_thicknesses_m:
            # Catalog property resolution is an input-validation step, so it runs
            # outside the numeric-range guard below: an ambiguous or unusable
            # record must never be reported as an overflow.
            modulus_pa = _resolve_property_from_catalog(
                material, thickness_m, catalog, "elastic_modulus_gpa", material.elastic_modulus_pa
            )
            density_kg_m3 = _resolve_property_from_catalog(
                material, thickness_m, catalog, "density_kg_m3", material.density_kg_m3
            )
            try:
                inertia = second_moment_of_area(beam.width_m, thickness_m)
                stress = maximum_bending_stress(
                    beam.tip_force_n,
                    beam.length_m,
                    beam.width_m,
                    thickness_m,
                )
                deflection = tip_deflection(
                    beam.tip_force_n,
                    beam.length_m,
                    beam.width_m,
                    thickness_m,
                    modulus_pa,
                )
                mass = beam_mass(
                    density_kg_m3,
                    beam.width_m,
                    thickness_m,
                    beam.length_m,
                )
                # Resolve yield considering thickness and catalog
                yield_evidence = _resolve_yield_from_catalog(material, thickness_m, catalog)
                yield_pa = yield_evidence.value_pa
                typical_or_minimum = yield_evidence.basis
                source_note = yield_evidence.source_note
                interval_applies = yield_evidence.applies
                safety = yield_safety_factor(yield_pa, stress)
            except (ArithmeticError, ValueError) as exc:
                raise NumericalRangeError(
                    f"Calculation for material {material.material_id!r} at "
                    f"thickness {thickness_m * 1.0e3:g} mm failed in the "
                    f"representable numeric range: {exc}"
                ) from exc

            _require_representable(
                {
                    "second_moment_of_area": inertia,
                    "maximum_bending_stress": stress,
                    "tip_deflection": deflection,
                    "mass": mass,
                    "yield_safety_factor": safety,
                },
                material.material_id,
                thickness_m,
            )

            # Only the selection quantities above are required to be representable.
            slenderness = _diagnostic(slenderness_ratio, beam.length_m, thickness_m)
            slender_beam = (
                None if slenderness is None else slenderness >= MIN_SLENDERNESS_RATIO
            )
            deflection_ratio = _diagnostic(deflection_to_length_ratio, deflection, beam.length_m)
            geometry = (beam.length_m, beam.width_m, thickness_m)
            yield_load = _diagnostic(
                max_tip_load_for_yield, yield_pa, limits.min_yield_safety_factor, *geometry
            )
            yield_small_deflection = None
            if yield_load is not None:
                at_yield = _diagnostic(tip_deflection, yield_load, *geometry, modulus_pa)
                if at_yield is not None:
                    ratio = _diagnostic(deflection_to_length_ratio, at_yield, beam.length_m)
                    if ratio is not None:
                        yield_small_deflection = ratio <= MAX_SMALL_DEFLECTION_RATIO
            self_weight = _diagnostic(self_weight_force, mass)
            self_weight_deflection = _diagnostic(
                self_weight_tip_deflection, mass, *geometry, modulus_pa
            )

            deflection_passes = deflection <= limits.max_tip_deflection_m
            yield_passes = safety >= limits.min_yield_safety_factor
            # Numerical control is the check with the larger fraction of its
            # limit used. It is independent of yield-evidence eligibility.
            deflection_utilization = deflection / limits.max_tip_deflection_m
            yield_utilization = limits.min_yield_safety_factor / safety
            governing_constraint = (
                "tip_deflection"
                if deflection_utilization >= yield_utilization
                else "yield_safety_factor"
            )

            # Determine outcome category and governing property/source
            outcome_category: str
            governing_property: str | None = None
            governing_source: str | None = None
            uses_typical = False

            if not deflection_passes:
                outcome_category = "fails an engineering constraint"
                governing_property = "tip_deflection"
            elif not yield_passes:
                outcome_category = "fails an engineering constraint"
                governing_property = "yield_safety_factor"
                # Note whether we used typical or minimum yield
                uses_typical = typical_or_minimum == "typical"
            elif has_catalog_ref and interval_applies and source_note is not None:
                # Passes and uses catalog-referenced data within applicability
                outcome_category = "passes under the stated assumptions"
                if governing_constraint == "tip_deflection":
                    governing_property = "tip_deflection"
                else:
                    governing_property = "yield_safety_factor (from catalog)"
                    governing_source = source_note
                uses_typical = typical_or_minimum == "typical"
            elif has_catalog_ref and not interval_applies:
                # Passes nominally but has no applicable yield evidence: the
                # stock form does not match the record, or the thickness does.
                outcome_category = "lacks applicable evidence"
                governing_property = "yield_safety_factor (extrapolated)"
                governing_source = (
                    form_note
                    if yield_evidence.missing == "product_form_mismatch" and form_note is not None
                    else f"yield from catalog interval not applicable at "
                         f"{thickness_m * 1.0e3:g} mm"
                )
                uses_typical = typical_or_minimum == "typical"
            else:
                outcome_category = "passes under the stated assumptions"
                # Both limits pass: report which one has the smaller margin.
                governing_property = governing_constraint

            rejection_codes: list[str] = []
            if not deflection_passes:
                rejection_codes.append(DEFLECTION_REJECTION)
            if not yield_passes:
                rejection_codes.append(STRENGTH_REJECTION)
            # A catalog-backed candidate needs applicable yield evidence even
            # when the nominal calculation passes both limits.
            if has_catalog_ref and not interval_applies:
                rejection_codes.append(EVIDENCE_REJECTION)

            # Build a reference note for the output
            reference_note: str | None = None
            if source_note is not None:
                reference_note = f"governed by {source_note}"
            elif typical_or_minimum == "minimum" and has_catalog_ref:
                reference_note = (
                    f"using minimum yield ({typical_or_minimum}) for thickness "
                    f"{thickness_m * 1.0e3:g} mm"
                )
            elif has_catalog_ref and interval_applies:
                reference_note = (
                    f"using typical yield ({typical_or_minimum}) from catalog, "
                    "interval applies"
                )
            elif has_catalog_ref and not interval_applies:
                reference_note = governing_source or (
                    f"using typical yield ({typical_or_minimum}) from catalog, "
                    "interval not applicable at %s mm"
                    % (thickness_m * 1.0e3)
                )
            else:
                reference_note = None

            candidates.append(
                CandidateResult(
                    material=material,
                    thickness_m=thickness_m,
                    second_moment_m4=inertia,
                    max_bending_stress_pa=stress,
                    tip_deflection_m=deflection,
                    mass_kg=mass,
                    yield_safety_factor=safety,
                    deflection_passes=deflection_passes,
                    yield_passes=yield_passes,
                    rejection_codes=tuple(rejection_codes),
                    # Additional metadata for the worked comparison
                    outcome_category=outcome_category,
                    governing_property=governing_property,
                    governing_source=governing_source,
                    uses_typical=uses_typical,
                    reference_note=reference_note,
                    yield_evidence=yield_evidence,
                    governing_constraint=governing_constraint,
                    deflection_utilization=deflection_utilization,
                    yield_utilization=yield_utilization,
                    slenderness_ratio=slenderness,
                    slender_beam_applicable=slender_beam,
                    deflection_to_length_ratio=deflection_ratio,
                    yield_limit_small_deflection_valid=yield_small_deflection,
                    max_tip_load_yield_n=yield_load,
                    self_weight_n=self_weight,
                    self_weight_tip_deflection_m=self_weight_deflection,
                )
            )

    feasible = [candidate for candidate in candidates if candidate.meets_all_constraints]
    selected = min(feasible, key=lambda candidate: candidate.selection_key, default=None)
    status = STATUS_FEASIBLE if selected is not None else STATUS_NO_FEASIBLE_CANDIDATE
    return Evaluation(
        case=case,
        candidates=tuple(candidates),
        selected=selected,
        status=status,
    )
