"""Deterministic resolution of catalog modulus and density records (PR #24).

The result of a material-selection calculation must not depend on the order of
equivalent catalog records. These tests cover the resolution contract for
``elastic_modulus_gpa`` and ``density_kg_m3``: unique applicability, documented
inline fallback, thickness boundaries, ambiguity rejection and malformed
records. All fixtures are synthetic teaching data, not material data.
"""

from __future__ import annotations

import copy
import itertools
import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from hephaistos import CaseValidationError, Metron
from metron.case import Case, load_case_file, parse_case_document
from metron.catalog import (
    CODE_AMBIGUOUS_RECORD,
    CODE_DUPLICATE_MATERIAL,
    CODE_INVALID_RECORD,
    CatalogResolutionError,
    validate_catalog,
)
from metron.solver import (
    EVIDENCE_REJECTION,
    STATUS_FEASIBLE,
    STATUS_NO_FEASIBLE_CANDIDATE,
    evaluate_case,
)

ROOT = Path(__file__).resolve().parents[1]
MATERIALS_CATALOG = ROOT / "metron" / "data" / "materials_catalog.json"
EXTRUSION_CASE = ROOT / "cases" / "support_arm_synthetic_extrusion.json"
REFERENCE_CASE = ROOT / "cases" / "support_arm_reference.json"

MATERIAL_ID = "SYN-AL-B"
MODULUS = "elastic_modulus_gpa"
DENSITY = "density_kg_m3"
VALUE_FIELDS = {MODULUS: "value_gpa", DENSITY: "value_kg_m3"}


def load_catalog() -> dict:
    return json.loads(MATERIALS_CATALOG.read_text(encoding="utf-8"))


def catalog_record(catalog: dict, material_id: str = MATERIAL_ID) -> dict:
    return next(record for record in catalog["materials"] if record["id"] == material_id)


def bundled_row(property_name: str, material_id: str = MATERIAL_ID) -> dict:
    """A copy of a bundled synthetic row, so source metadata stays realistic."""
    record = catalog_record(load_catalog(), material_id)
    return copy.deepcopy(
        next(row for row in record["properties"] if row["property"] == property_name)
    )


def row(property_name: str, value: object, interval: object = None, **overrides: object) -> dict:
    """Build one synthetic catalog row for the given property."""
    built = bundled_row(property_name)
    built[VALUE_FIELDS[property_name]] = value
    built["thickness_interval_mm"] = interval
    built.update(overrides)
    return built


def with_rows(
    catalog: dict,
    property_name: str,
    rows: list[dict],
    material_id: str = MATERIAL_ID,
) -> dict:
    record = catalog_record(catalog, material_id)
    record["properties"] = [
        prop for prop in record["properties"] if prop["property"] != property_name
    ] + list(rows)
    return catalog


def case_at(*thickness_mm: float) -> Case:
    case = load_case_file(EXTRUSION_CASE)
    return replace(
        case, stock_thicknesses_m=tuple(value / 1000.0 for value in thickness_mm)
    )


def temporary_path(*, suffix: str = ".json") -> Path:
    """Create and close an empty temporary file, returning its path."""
    handle = tempfile.NamedTemporaryFile(mode="w", suffix=suffix, delete=False, encoding="utf-8")
    handle.close()
    return Path(handle.name)


def candidate_at(evaluation, thickness_mm: float):
    matches = [
        candidate
        for candidate in evaluation.candidates
        if abs(candidate.thickness_m - thickness_mm / 1000.0) < 1e-15
    ]
    if len(matches) != 1:
        raise AssertionError(f"Expected one candidate at {thickness_mm} mm; got {len(matches)}")
    return matches[0]


def expected_deflection_m(modulus_pa: float, thickness_m: float) -> float:
    """Tip deflection for the bundled 100 x 20 mm beam under a 10 N tip load."""
    return 4 * 10.0 * 0.100**3 / (modulus_pa * 0.020 * thickness_m**3)


def expected_mass_kg(density: float, thickness_m: float) -> float:
    return density * 0.020 * thickness_m * 0.100


class AmbiguityRejectionTests(unittest.TestCase):
    """R24-01 and R24-02: two broadly applicable records must not be reordered."""

    def assert_rejected(self, catalog: dict, property_name: str) -> CatalogResolutionError:
        with self.assertRaises(CatalogResolutionError) as context:
            evaluate_case(case_at(4.0), catalog=catalog)
        error = context.exception
        self.assertEqual(error.code, CODE_AMBIGUOUS_RECORD)
        self.assertEqual(error.catalog_id, MATERIAL_ID)
        self.assertEqual(error.property_name, property_name)
        self.assertAlmostEqual(error.thickness_m * 1e3, 4.0)
        self.assertIn(MATERIAL_ID, str(error))
        self.assertIn(property_name, str(error))
        self.assertIn("4 mm", str(error))
        self.assertIn("ambiguous", str(error))
        return error

    def test_r24_01_conflicting_broad_modulus_records_are_rejected(self) -> None:
        rows = [row(MODULUS, 35.0), row(MODULUS, 70.0)]
        messages = set()
        for permutation in itertools.permutations(rows):
            with self.subTest(values=[item["value_gpa"] for item in permutation]):
                catalog = with_rows(load_catalog(), MODULUS, list(permutation))
                error = self.assert_rejected(catalog, MODULUS)
                messages.add(str(error))
        self.assertEqual(len(messages), 1, "diagnostics must not depend on record order")

    def test_r24_02_conflicting_broad_density_records_are_rejected(self) -> None:
        rows = [row(DENSITY, 2700.0), row(DENSITY, 3000.0)]
        messages = set()
        for permutation in itertools.permutations(rows):
            with self.subTest(values=[item["value_kg_m3"] for item in permutation]):
                catalog = with_rows(load_catalog(), DENSITY, list(permutation))
                error = self.assert_rejected(catalog, DENSITY)
                messages.add(str(error))
        self.assertEqual(len(messages), 1, "diagnostics must not depend on record order")


class UniqueApplicabilityTests(unittest.TestCase):
    """R24-03 to R24-07: one qualifying record, or the documented fallback."""

    def test_r24_03_unique_modulus_record_is_used(self) -> None:
        catalog = with_rows(load_catalog(), MODULUS, [row(MODULUS, 100.0)])
        evaluation = evaluate_case(case_at(4.0), catalog=catalog)
        self.assertEqual(evaluation.status, STATUS_FEASIBLE)
        selected = evaluation.selected
        self.assertIsNotNone(selected)
        self.assertAlmostEqual(
            selected.tip_deflection_m, expected_deflection_m(100e9, 0.004), places=15
        )
        self.assertAlmostEqual(selected.mass_kg, expected_mass_kg(2700.0, 0.004), places=15)

    def test_r24_04_unique_density_record_is_used(self) -> None:
        catalog = with_rows(load_catalog(), DENSITY, [row(DENSITY, 3000.0)])
        evaluation = evaluate_case(case_at(4.0), catalog=catalog)
        selected = evaluation.selected
        self.assertIsNotNone(selected)
        self.assertAlmostEqual(selected.mass_kg, expected_mass_kg(3000.0, 0.004), places=15)
        self.assertAlmostEqual(
            selected.tip_deflection_m, expected_deflection_m(70e9, 0.004), places=15
        )

    def test_r24_05_missing_modulus_uses_the_documented_inline_fallback(self) -> None:
        catalog = load_catalog()
        record = catalog_record(catalog)
        record["properties"] = [
            prop for prop in record["properties"] if prop["property"] != MODULUS
        ]
        selected = evaluate_case(case_at(4.0), catalog=catalog).selected
        self.assertIsNotNone(selected)
        self.assertAlmostEqual(
            selected.tip_deflection_m, expected_deflection_m(70e9, 0.004), places=15
        )

    def test_r24_06_missing_density_uses_the_documented_inline_fallback(self) -> None:
        catalog = load_catalog()
        record = catalog_record(catalog)
        record["properties"] = [
            prop for prop in record["properties"] if prop["property"] != DENSITY
        ]
        selected = evaluate_case(case_at(4.0), catalog=catalog).selected
        self.assertIsNotNone(selected)
        self.assertAlmostEqual(selected.mass_kg, expected_mass_kg(2700.0, 0.004), places=15)

    def test_null_modulus_and_density_values_are_rejected(self) -> None:
        for property_name, field in VALUE_FIELDS.items():
            with self.subTest(property=property_name):
                # A null value is missing, not the template's "unknown" marker.
                catalog = with_rows(
                    load_catalog(), property_name, [row(property_name, None)]
                )
                with self.assertRaises(CatalogResolutionError) as context:
                    evaluate_case(case_at(4.0), catalog=catalog)
                self.assertEqual(context.exception.code, CODE_INVALID_RECORD)
                self.assertIn(field, str(context.exception))
                self.assertIn("null", str(context.exception))
                self.assertIn("missing", str(context.exception))


class ThicknessIntervalTests(unittest.TestCase):
    """R24-08 to R24-11: disjoint bands, overlaps and shared boundaries."""

    def test_r24_07_non_overlapping_intervals_resolve_by_thickness(self) -> None:
        catalog = with_rows(
            load_catalog(),
            MODULUS,
            [row(MODULUS, 35.0, "(0, 4)"), row(MODULUS, 70.0, "[4, 10]")],
        )
        evaluation = evaluate_case(case_at(3.0, 4.0, 5.0), catalog=catalog)
        self.assertEqual(evaluation.status, STATUS_FEASIBLE)
        for thickness_mm, modulus_pa in ((3.0, 35e9), (4.0, 70e9), (5.0, 70e9)):
            with self.subTest(thickness_mm=thickness_mm):
                self.assertAlmostEqual(
                    candidate_at(evaluation, thickness_mm).tip_deflection_m,
                    expected_deflection_m(modulus_pa, thickness_mm / 1000.0),
                    places=15,
                )

    def test_r24_08_overlapping_intervals_are_rejected(self) -> None:
        catalog = with_rows(
            load_catalog(),
            MODULUS,
            [row(MODULUS, 35.0, "(0, 6]"), row(MODULUS, 70.0, "[4, 10]")],
        )
        with self.assertRaises(CatalogResolutionError) as context:
            evaluate_case(case_at(4.0), catalog=catalog)
        self.assertEqual(context.exception.code, CODE_AMBIGUOUS_RECORD)
        self.assertIn("(0, 6]", str(context.exception))
        self.assertIn("[4, 10]", str(context.exception))

    def test_r24_09_inclusive_shared_boundary_is_ambiguous(self) -> None:
        catalog = with_rows(
            load_catalog(),
            MODULUS,
            [row(MODULUS, 35.0, "(0, 3]"), row(MODULUS, 70.0, "[3, 6]")],
        )
        with self.assertRaises(CatalogResolutionError) as context:
            evaluate_case(case_at(3.0), catalog=catalog)
        self.assertEqual(context.exception.code, CODE_AMBIGUOUS_RECORD)
        self.assertIn("3 mm", str(context.exception))

    def test_r24_10_exclusive_shared_boundary_is_unambiguous(self) -> None:
        catalog = with_rows(
            load_catalog(),
            MODULUS,
            [row(MODULUS, 35.0, "(0, 3]"), row(MODULUS, 70.0, "(3, 6]")],
        )
        thin = candidate_at(evaluate_case(case_at(3.0), catalog=catalog), 3.0)
        self.assertAlmostEqual(
            thin.tip_deflection_m, expected_deflection_m(35e9, 0.003), places=15
        )
        thick = candidate_at(evaluate_case(case_at(3.001), catalog=catalog), 3.001)
        self.assertAlmostEqual(
            thick.tip_deflection_m, expected_deflection_m(70e9, 0.003001), places=15
        )

    def test_r24_11_broad_plus_thickness_specific_is_ambiguous(self) -> None:
        catalog = with_rows(
            load_catalog(),
            MODULUS,
            [row(MODULUS, 35.0, None), row(MODULUS, 70.0, "[2, 6]")],
        )
        with self.assertRaises(CatalogResolutionError) as context:
            evaluate_case(case_at(4.0), catalog=catalog)
        self.assertEqual(context.exception.code, CODE_AMBIGUOUS_RECORD)
        self.assertIn("all thicknesses", str(context.exception))
        self.assertIn("[2, 6]", str(context.exception))


class OrderIndependenceTests(unittest.TestCase):
    """R24-13 and the permutation test: ordering never changes the outcome."""

    def test_r24_13_equal_value_duplicate_records_are_ambiguous(self) -> None:
        catalog = with_rows(
            load_catalog(), DENSITY, [row(DENSITY, 2700.0), row(DENSITY, 2700.0)]
        )
        with self.assertRaises(CatalogResolutionError) as context:
            evaluate_case(case_at(4.0), catalog=catalog)
        self.assertEqual(context.exception.code, CODE_AMBIGUOUS_RECORD)

    def test_r24_12_reversed_record_order_produces_identical_diagnostics(self) -> None:
        rows = [row(MODULUS, 35.0, "(0, 5]"), row(MODULUS, 70.0, "[2, 6]"),
                row(MODULUS, 105.0, "[4, 8]")]
        messages = set()
        for permutation in itertools.permutations(rows):
            with self.subTest(order=[item["value_gpa"] for item in permutation]):
                catalog = with_rows(load_catalog(), MODULUS, list(permutation))
                with self.assertRaises(CatalogResolutionError) as context:
                    evaluate_case(case_at(4.0), catalog=catalog)
                messages.add((context.exception.code, str(context.exception)))
        self.assertEqual(len(messages), 1)

    def test_reordering_every_property_row_keeps_the_full_report(self) -> None:
        catalog = load_catalog()
        record = catalog_record(catalog)
        rows = [
            copy.deepcopy(next(p for p in record["properties"] if p["property"] == MODULUS)),
            copy.deepcopy(next(p for p in record["properties"] if p["property"] == DENSITY)),
            copy.deepcopy(next(p for p in record["properties"] if p["property"] == "yield_strength_mpa")),
            row(DENSITY, 2800.0, "[6.3, 12]"),
        ]
        from metron.report import report_dict

        baseline = None
        for permutation in itertools.permutations(range(len(rows))):
            with self.subTest(order=permutation):
                candidate_catalog = load_catalog()
                catalog_record(candidate_catalog)["properties"] = [
                    copy.deepcopy(rows[index]) for index in permutation
                ]
                report = report_dict(
                    evaluate_case(case_at(3.0, 4.0, 5.0), catalog=candidate_catalog)
                )
                if baseline is None:
                    baseline = report
                else:
                    self.assertEqual(report, baseline)
        self.assertIsNotNone(baseline)
        assert baseline is not None
        self.assertEqual(baseline["status"], STATUS_FEASIBLE)
        self.assertEqual(baseline["selection"]["selected"]["mass_g_display"], "21.6")


class MalformedRecordTests(unittest.TestCase):
    def test_multiple_invalid_rows_have_stable_diagnostics(self) -> None:
        for prop in (MODULUS, DENSITY):
            rows = [row(prop, None), row(prop, -2), row(prop, 1, "bad")]
            messages = set()
            for order in itertools.permutations(rows):
                catalog = with_rows(load_catalog(), prop, list(order))
                with self.assertRaises(CaseValidationError) as caught:
                    Metron(case_at(4), catalog).report()
                self.assertEqual(caught.exception.issues[0].code, "invalid_catalog")
                messages.add(str(caught.exception))
            self.assertEqual(len(messages), 1)

    def test_modulus_must_remain_finite_in_pascals(self) -> None:
        catalog = with_rows(load_catalog(), MODULUS, [row(MODULUS, 1e308)])
        with self.assertRaises(CaseValidationError) as caught:
            Metron(case_at(4), catalog).report()
        self.assertEqual(caught.exception.issues[0].code, "invalid_catalog")
        self.assertIn(MODULUS, caught.exception.issues[0].path)

    """R24-15 and R24-16: unusable records cannot become engineering input."""

    def test_r24_14_malformed_modulus_values_are_rejected(self) -> None:
        for value in ("70", True, 0.0, -70.0, float("nan"), float("inf"), [70.0]):
            with self.subTest(value=value):
                catalog = with_rows(load_catalog(), MODULUS, [row(MODULUS, value)])
                with self.assertRaises(CatalogResolutionError) as context:
                    evaluate_case(case_at(4.0), catalog=catalog)
                self.assertEqual(context.exception.code, CODE_INVALID_RECORD)
                self.assertIn("value_gpa", str(context.exception))

    def test_r24_15_malformed_density_values_are_rejected(self) -> None:
        for value in ("2700", True, 0.0, -1.0, float("nan"), float("inf"), {}):
            with self.subTest(value=value):
                catalog = with_rows(load_catalog(), DENSITY, [row(DENSITY, value)])
                with self.assertRaises(CatalogResolutionError) as context:
                    evaluate_case(case_at(4.0), catalog=catalog)
                self.assertEqual(context.exception.code, CODE_INVALID_RECORD)
                self.assertIn("value_kg_m3", str(context.exception))

    def test_missing_authoritative_field_is_rejected(self) -> None:
        for property_name, field in VALUE_FIELDS.items():
            with self.subTest(property=property_name):
                built = row(property_name, 1.0)
                del built[field]
                catalog = with_rows(load_catalog(), property_name, [built])
                with self.assertRaises(CatalogResolutionError) as context:
                    evaluate_case(case_at(4.0), catalog=catalog)
                self.assertEqual(context.exception.code, CODE_INVALID_RECORD)
                self.assertIn(field, str(context.exception))

    def test_r24_16_malformed_intervals_are_rejected(self) -> None:
        for interval in ("(0-3]", "", "0,3", "(3, 0]", "(-1, 3]", "(0, inf]", 3.0, True):
            with self.subTest(interval=interval):
                catalog = with_rows(load_catalog(), MODULUS, [row(MODULUS, 70.0, interval)])
                with self.assertRaises(CatalogResolutionError) as context:
                    evaluate_case(case_at(4.0), catalog=catalog)
                self.assertEqual(context.exception.code, CODE_INVALID_RECORD)
                self.assertIn("thickness_interval_mm", str(context.exception))

    def test_non_applicable_malformed_value_is_ignored(self) -> None:
        # The record cannot cover 4 mm, so its value never enters the design.
        catalog = with_rows(
            load_catalog(),
            MODULUS,
            [row(MODULUS, "not-a-number", "(6, 8]"), row(MODULUS, 70.0, "(0, 6]")],
        )
        selected = evaluate_case(case_at(4.0), catalog=catalog).selected
        self.assertIsNotNone(selected)
        self.assertAlmostEqual(
            selected.tip_deflection_m, expected_deflection_m(70e9, 0.004), places=15
        )

    def test_duplicate_catalog_material_ids_are_rejected(self) -> None:
        document = load_catalog()
        document["materials"].append(copy.deepcopy(catalog_record(document)))
        with self.assertRaises(ValueError) as context:
            validate_catalog(document)
        self.assertIn("Duplicate", str(context.exception))

        # A catalog mapping passed straight to the solver is rejected too.
        with self.assertRaises(CatalogResolutionError) as direct:
            evaluate_case(case_at(4.0), catalog=document)
        self.assertEqual(direct.exception.code, CODE_DUPLICATE_MATERIAL)

    def test_primary_value_field_is_authoritative(self) -> None:
        modulus_row = row(MODULUS, 100.0)
        modulus_row["value_pa"] = 70e9  # stale convenience value is not read
        density_row = row(DENSITY, 3000.0)
        density_row["value_g_cm3"] = 2.7
        catalog = with_rows(load_catalog(), MODULUS, [modulus_row])
        with_rows(catalog, DENSITY, [density_row])
        selected = evaluate_case(case_at(4.0), catalog=catalog).selected
        self.assertIsNotNone(selected)
        self.assertAlmostEqual(
            selected.tip_deflection_m, expected_deflection_m(100e9, 0.004), places=15
        )
        self.assertAlmostEqual(selected.mass_kg, expected_mass_kg(3000.0, 0.004), places=15)


class YieldEvidenceUnchangedTests(unittest.TestCase):
    """R24-19: catalog ambiguity for modulus must not change yield evidence."""

    def test_r24_17_existing_yield_evidence_rejection_is_unchanged(self) -> None:
        catalog = load_catalog()
        record = catalog_record(catalog)
        yield_row = next(
            prop for prop in record["properties"] if prop["property"] == "yield_strength_mpa"
        )
        record["properties"].append(copy.deepcopy(yield_row))
        evaluation = evaluate_case(case_at(4.0), catalog=catalog)
        self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
        self.assertIsNone(evaluation.selected)
        candidate, = evaluation.candidates
        self.assertEqual(candidate.rejection_codes, (EVIDENCE_REJECTION,))
        self.assertIsNotNone(candidate.yield_evidence)
        self.assertEqual(candidate.yield_evidence.missing, "ambiguous_record")
        self.assertFalse(candidate.yield_evidence.applies)


class ErrorSurfaceTests(unittest.TestCase):
    """R24-20 and R24-21: CLI and Python API report the same structured error."""

    def setUp(self) -> None:
        self.catalog = with_rows(
            load_catalog(), MODULUS, [row(MODULUS, 35.0), row(MODULUS, 70.0)]
        )
        self.expected_path = (
            f"$.catalog.materials[{MATERIAL_ID}].properties[{MODULUS}]"
        )

    def _run_cli(self, case_path: Path, catalog_path: Path) -> subprocess.CompletedProcess:
        environment = os.environ.copy()
        environment["PYTHONUTF8"] = "1"
        return subprocess.run(
            [sys.executable, "-m", "metron", str(case_path), "--catalog", str(catalog_path)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=environment,
            check=False,
        )

    def test_r24_18_cli_reports_invalid_catalog_and_exit_two(self) -> None:
        case_path = temporary_path(suffix=".json")
        catalog_path = temporary_path(suffix=".json")
        try:
            document = json.loads(EXTRUSION_CASE.read_text(encoding="utf-8"))
            document["stock_thicknesses_mm"] = [4.0]
            case_path.write_text(json.dumps(document), encoding="utf-8")
            catalog_path.write_text(json.dumps(self.catalog), encoding="utf-8")
            completed = self._run_cli(case_path, catalog_path)
        finally:
            case_path.unlink(missing_ok=True)
            catalog_path.unlink(missing_ok=True)

        self.assertEqual(completed.returncode, 2, completed.stderr)
        self.assertEqual(completed.stderr, "")
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["status"], "invalid_input")
        error, = payload["errors"]
        self.assertEqual(error["code"], "invalid_catalog")
        self.assertEqual(error["path"], self.expected_path)
        self.assertIn(MATERIAL_ID, error["message"])
        self.assertIn(MODULUS, error["message"])
        self.assertIn("4 mm", error["message"])

    def test_r24_19_python_api_reports_the_same_structured_error(self) -> None:
        client = Metron.from_file(EXTRUSION_CASE, catalog=self.catalog)
        for call in (client.evaluate, client.report, client.select):
            with self.subTest(call=call.__name__):
                with self.assertRaises(CaseValidationError) as context:
                    call()
                issue, = context.exception.issues
                self.assertEqual(issue.code, "invalid_catalog")
                self.assertEqual(issue.path, self.expected_path)
                self.assertIn(MODULUS, issue.message)

    def test_ambiguous_catalog_cannot_return_a_selection(self) -> None:
        for property_name, values in ((MODULUS, (35.0, 70.0)), (DENSITY, (2700.0, 3000.0))):
            with self.subTest(property=property_name):
                catalog = with_rows(
                    load_catalog(), property_name, [row(property_name, value) for value in values]
                )
                with self.assertRaises(CatalogResolutionError):
                    evaluate_case(load_case_file(EXTRUSION_CASE), catalog=catalog)


class DensitySelectionTests(unittest.TestCase):
    """Why a wrong density changes the minimum-mass decision."""

    def build_catalog(self, competitor_density_rows: list[dict]) -> dict:
        catalog = load_catalog()
        light = copy.deepcopy(catalog_record(catalog))
        light["id"] = "SYN-AL-B-LIGHT"
        light["name"] = "Synthetic lighter competitor (teaching)"
        catalog["materials"].append(light)
        with_rows(catalog, DENSITY, competitor_density_rows, "SYN-AL-B-LIGHT")
        return catalog

    def build_case(self) -> Case:
        document = json.loads(EXTRUSION_CASE.read_text(encoding="utf-8"))
        document["case_id"] = "r24-density-competition"
        first = document["materials"][0]
        second = copy.deepcopy(first)
        second["id"] = "SYN-AL-B-LIGHT"
        second["catalog_id"] = "SYN-AL-B-LIGHT"
        second["name"] = "Synthetic lighter competitor (teaching)"
        document["materials"] = [first, second]
        document["stock_thicknesses_mm"] = [4.0]
        return parse_case_document(document)

    def test_lower_unique_density_wins_the_selection(self) -> None:
        catalog = self.build_catalog([row(DENSITY, 2400.0)])
        selected = evaluate_case(self.build_case(), catalog=catalog).selected
        self.assertIsNotNone(selected)
        self.assertEqual(selected.material.material_id, "SYN-AL-B-LIGHT")
        self.assertAlmostEqual(selected.mass_kg, expected_mass_kg(2400.0, 0.004), places=15)

    def test_ambiguous_density_rejects_instead_of_picking_the_lighter_value(self) -> None:
        catalog = self.build_catalog([row(DENSITY, 2400.0), row(DENSITY, 3000.0)])
        with self.assertRaises(CatalogResolutionError) as context:
            evaluate_case(self.build_case(), catalog=catalog)
        self.assertEqual(context.exception.code, CODE_AMBIGUOUS_RECORD)
        self.assertEqual(context.exception.catalog_id, "SYN-AL-B-LIGHT")
        self.assertEqual(context.exception.property_name, DENSITY)


class BundledCompatibilityTests(unittest.TestCase):
    """R24-23: the shipped synthetic cases keep their published results."""

    def test_bundled_catalog_passes_validation(self) -> None:
        validate_catalog(load_catalog())

    def test_r24_20_existing_bundled_case_compatibility(self) -> None:
        catalog = load_catalog()
        expectations = (
            ("support_arm_reference.json", None, "4", "21.6"),
            ("support_arm_material_choice.json", None, "5", "18"),
            ("support_arm_synthetic_extrusion.json", catalog, "4", "21.6"),
            ("support_arm_synthetic_sheet.json", catalog, "4.7625", "25.527"),
        )
        for name, supplied, thickness, mass in expectations:
            with self.subTest(case=name):
                evaluation = evaluate_case(
                    load_case_file(ROOT / "cases" / name), catalog=supplied
                )
                self.assertEqual(evaluation.status, STATUS_FEASIBLE)
                selected = evaluation.selected
                self.assertIsNotNone(selected)
                self.assertEqual(format(selected.thickness_m * 1e3, ".6g"), thickness)
                self.assertEqual(format(selected.mass_kg * 1e3, ".6g"), mass)

    def test_withheld_10mm_case_still_lacks_applicable_evidence(self) -> None:
        evaluation = evaluate_case(
            load_case_file(ROOT / "cases" / "support_arm_withheld_10mm.json"),
            catalog=load_catalog(),
        )
        self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
        self.assertIsNone(evaluation.selected)
        candidate, = evaluation.candidates
        self.assertEqual(candidate.rejection_codes, (EVIDENCE_REJECTION,))

    def test_reference_acceptance_values_are_unchanged(self) -> None:
        evaluation = evaluate_case(load_case_file(REFERENCE_CASE))
        selected = evaluation.selected
        self.assertIsNotNone(selected)
        self.assertAlmostEqual(selected.second_moment_m4, 1.0666666666666667e-10, places=22)
        self.assertAlmostEqual(selected.tip_deflection_m, 0.00044642857142857147, places=17)
        self.assertAlmostEqual(selected.max_bending_stress_pa, 18750000.0, places=6)
        self.assertAlmostEqual(selected.yield_safety_factor, 8.0, places=12)
        self.assertAlmostEqual(selected.mass_kg, 0.0216, places=15)


if __name__ == "__main__":
    unittest.main()
