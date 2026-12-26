"""Selection, rejection, tie-break and boundary tests."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from dataclasses import replace
from pathlib import Path

from metron.case import Case, Constraints, Material, load_case_file, parse_case_document
from metron.envelope import envelope_dict
from metron.report import report_dict
from metron.solver import (
    DEFLECTION_REJECTION,
    EVIDENCE_REJECTION,
    STATUS_FEASIBLE,
    STATUS_NO_FEASIBLE_CANDIDATE,
    NumericalRangeError,
    evaluate_case,
)

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_CASE = ROOT / "cases" / "support_arm_reference.json"
MATERIAL_CASE = ROOT / "cases" / "support_arm_material_choice.json"
TEST_CATALOG = ROOT / "metron" / "data" / "test_catalog.json"


def candidate_at(evaluation, thickness_mm: float):
    matches = [
        candidate
        for candidate in evaluation.candidates
        if abs(candidate.thickness_m - thickness_mm / 1000.0) < 1e-15
    ]
    if len(matches) != 1:
        raise AssertionError(f"Expected one candidate at {thickness_mm} mm; got {len(matches)}")
    return matches[0]


class ReferenceSelectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.evaluation = evaluate_case(load_case_file(REFERENCE_CASE))

    def test_reference_case_selects_4mm(self) -> None:
        self.assertEqual(self.evaluation.status, STATUS_FEASIBLE)
        selected = self.evaluation.selected
        self.assertIsNotNone(selected)
        assert selected is not None
        self.assertEqual(selected.thickness_m, 0.004)
        self.assertAlmostEqual(selected.mass_kg, 0.0216, places=15)
        self.assertEqual(selected.material.material_id, "SYN-AL-01")

    def test_underflow_in_self_weight_does_not_reject_finite_selection(self) -> None:
        document = json.loads(REFERENCE_CASE.read_text(encoding="utf-8"))
        document["materials"][0]["density_kg_m3"] = 1e-315
        case = parse_case_document(document)
        result = evaluate_case(case)
        self.assertEqual(result.status, STATUS_FEASIBLE)
        self.assertEqual(result.selected.thickness_m, 0.004)
        self.assertGreater(result.selected.self_weight_n, 0)
        self.assertIsNone(result.selected.self_weight_tip_deflection_m)
        json.dumps(report_dict(result), allow_nan=False)
        limits = envelope_dict(case)["limits"]
        self.assertIsNone(limits[0]["diagnostics"]["self_weight_tip_deflection_mm"])

    def test_3mm_fails_only_the_deflection_limit(self) -> None:
        candidate = candidate_at(self.evaluation, 3.0)
        self.assertTrue(candidate.yield_passes)
        self.assertFalse(candidate.deflection_passes)
        self.assertEqual(candidate.rejection_codes, (DEFLECTION_REJECTION,))
        self.assertAlmostEqual(candidate.max_bending_stress_pa, 33333333.333333336)
        self.assertAlmostEqual(candidate.tip_deflection_m, 0.0010582010582010585)
        self.assertAlmostEqual(candidate.mass_kg, 0.0162)

    def test_5mm_passes_both_but_is_heavier_than_4mm(self) -> None:
        candidate = candidate_at(self.evaluation, 5.0)
        self.assertTrue(candidate.meets_all_constraints)
        self.assertAlmostEqual(candidate.mass_kg, 0.027)
        selected = self.evaluation.selected
        assert selected is not None
        self.assertLess(selected.mass_kg, candidate.mass_kg)
        self.assertGreater(candidate.yield_safety_factor, selected.yield_safety_factor)

    def test_all_six_pairs_are_evaluated_in_the_two_material_case(self) -> None:
        evaluation = evaluate_case(load_case_file(MATERIAL_CASE))
        self.assertEqual(len(evaluation.candidates), 6)

    def test_two_material_case_selects_b5_at_18_grams(self) -> None:
        evaluation = evaluate_case(load_case_file(MATERIAL_CASE))
        self.assertEqual(evaluation.status, STATUS_FEASIBLE)
        selected = evaluation.selected
        self.assertIsNotNone(selected)
        assert selected is not None
        self.assertEqual(selected.material.material_id, "SYN-LD-02")
        self.assertEqual(selected.thickness_m, 0.005)
        self.assertAlmostEqual(selected.mass_kg, 0.018, places=15)


class BoundaryAndTieTests(unittest.TestCase):
    def test_equality_at_safety_factor_boundary_passes(self) -> None:
        case = load_case_file(REFERENCE_CASE)
        # The 4 mm reference candidate has SF = 150 MPa / 18.75 MPa = 8 exactly.
        case = replace(
            case,
            stock_thicknesses_m=(0.004,),
            constraints=Constraints(max_tip_deflection_m=0.001, min_yield_safety_factor=8.0),
        )
        evaluation = evaluate_case(case)
        self.assertEqual(evaluation.status, STATUS_FEASIBLE)
        self.assertIsNotNone(evaluation.selected)
        assert evaluation.selected is not None
        self.assertEqual(evaluation.selected.yield_safety_factor, 8.0)
        self.assertTrue(evaluation.selected.yield_passes)

    def test_exact_mass_tie_is_broken_by_material_id(self) -> None:
        case = load_case_file(REFERENCE_CASE)
        base = case.materials[0]
        material_b = Material(
            material_id="SYN-TIE-B",
            name="Synthetic tie fixture B",
            provenance="Synthetic test-only fixture.",
            elastic_modulus_pa=base.elastic_modulus_pa,
            density_kg_m3=base.density_kg_m3,
            yield_strength_pa=base.yield_strength_pa,
        )
        material_a = replace(material_b, material_id="SYN-TIE-A")
        case = replace(
            case,
            materials=(material_b, material_a),
            stock_thicknesses_m=(0.004,),
        )
        evaluation = evaluate_case(case)
        self.assertIsNotNone(evaluation.selected)
        assert evaluation.selected is not None
        self.assertEqual(evaluation.selected.material.material_id, "SYN-TIE-A")
        self.assertAlmostEqual(evaluation.selected.mass_kg, 0.0216, places=15)


class NumericalRangeTests(unittest.TestCase):
    def test_extreme_length_raises_a_controlled_numeric_error(self) -> None:
        case = load_case_file(REFERENCE_CASE)
        case = replace(case, beam=replace(case.beam, length_m=1.0e300))
        with self.assertRaises(NumericalRangeError):
            evaluate_case(case)

    def test_underflowing_thickness_raises_a_controlled_numeric_error(self) -> None:
        case = load_case_file(REFERENCE_CASE)
        case = replace(case, stock_thicknesses_m=(1.0e-120,))
        with self.assertRaises(NumericalRangeError):
            evaluate_case(case)


class NoFeasibleCandidateTests(unittest.TestCase):
    def test_none_qualifies_is_a_valid_engineering_result(self) -> None:
        case = load_case_file(REFERENCE_CASE)
        case = replace(
            case,
            constraints=Constraints(
                max_tip_deflection_m=0.0001,
                min_yield_safety_factor=20.0,
            ),
        )
        evaluation = evaluate_case(case)
        self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
        self.assertIsNone(evaluation.selected)
        self.assertEqual(evaluation.feasible_candidates, ())
        for candidate in evaluation.candidates:
            self.assertFalse(candidate.meets_all_constraints)
            self.assertTrue(candidate.rejection_codes)


class CatalogApplicabilityTests(unittest.TestCase):
    """End-to-end tests for catalog-backed material selection."""

    def setUp(self) -> None:
        # ROOT is the project root, same as other test classes
        self.catalog = json.loads(TEST_CATALOG.read_text(encoding="utf-8"))
        self.sys_exe = sys.executable

    def _run_cli(self, case_dict: dict, catalog_path: str) -> subprocess.CompletedProcess:
        import json, tempfile, os
        from pathlib import Path
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(case_dict, f)
            tmppath = f.name
        try:
            return subprocess.run(
                [self.sys_exe, '-m', 'metron', tmppath, '--catalog', catalog_path],
                cwd=str(ROOT),
                capture_output=True, text=True, encoding='utf-8',
                check=False,
            )
        finally:
            os.unlink(tmppath)

    def test_3mm_selectable_with_catalog(self) -> None:
        """3 mm within (0, 3] must win; 3.001 mm, 5 mm and unknown ID must lose."""
        case_dict = {
            'schema_version': '1.0',
            'case_id': 'catalog-test-select-3mm',
            'title': 'Catalog selection test',
            'description': 'Test that 3 mm wins with catalog interval (0, 3]',
            'beam': {'length_mm': 100.0, 'width_mm': 20.0, 'tip_force_n': 10.0},
            'constraints': {
                'max_tip_deflection_mm': 2.0,
                'min_yield_safety_factor': 2.0,
            },
            'stock_thicknesses_mm': [3.0],
            'materials': [
                {
                    'id': 'TEST-SYN-AL',
                    'name': 'Aluminum 5052-H32',
                    'provenance': 'H32 temper',
                    'elastic_modulus_gpa': 70.0,
                    'density_kg_m3': 2680.0,
                    'yield_strength_mpa': 180.0,
                    'catalog_id': 'TEST-SYN-AL',
                }
            ],
        }

        # Test 3 mm: should be selected
        completed = self._run_cli(case_dict, str(TEST_CATALOG))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result['status'], 'feasible')
        selected = result['selection'].get('selected')
        self.assertIsNotNone(selected, '3 mm candidate must be selected')
        self.assertEqual(selected['thickness_mm_display'], '3')

        # Verify outcome category
        self.assertEqual(result['candidates'][0]['outcome_category'],
                         'passes under the stated assumptions')

        # Test 3.001 mm: should be ineligible (exit 1, no selection)
        case_3001 = {
            'schema_version': '1.0',
            'case_id': 'catalog-test-3001',
            'title': 'Catalog test: 3.001 mm',
            'description': 'Test interval not applicable at 3.001 mm',
            'beam': {'length_mm': 100.0, 'width_mm': 20.0, 'tip_force_n': 10.0},
            'constraints': {
                'max_tip_deflection_mm': 2.0,
                'min_yield_safety_factor': 2.0,
            },
            'stock_thicknesses_mm': [3.001],
            'materials': [
                {
                    'id': 'TEST-SYN-AL',
                    'name': 'Aluminum 5052-H32',
                    'provenance': 'H32 temper',
                    'elastic_modulus_gpa': 70.0,
                    'density_kg_m3': 2680.0,
                    'yield_strength_mpa': 180.0,
                    'catalog_id': 'TEST-SYN-AL',
                }
            ],
        }
        completed = self._run_cli(case_3001, str(TEST_CATALOG))
        self.assertEqual(completed.returncode, 1, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result['status'], 'no_feasible_candidate')
        self.assertIsNone(result['selection'].get('selected'))

        # Test 5 mm: should be ineligible (exit 1, no selection)
        case_5mm = {
            'schema_version': '1.0',
            'case_id': 'catalog-test-5mm',
            'title': 'Catalog test: 5 mm',
            'description': 'Test interval not applicable at 5 mm',
            'beam': {'length_mm': 100.0, 'width_mm': 20.0, 'tip_force_n': 10.0},
            'constraints': {
                'max_tip_deflection_mm': 2.0,
                'min_yield_safety_factor': 2.0,
            },
            'stock_thicknesses_mm': [5.0],
            'materials': [
                {
                    'id': 'TEST-SYN-AL',
                    'name': 'Aluminum 5052-H32',
                    'provenance': 'H32 temper',
                    'elastic_modulus_gpa': 70.0,
                    'density_kg_m3': 2680.0,
                    'yield_strength_mpa': 180.0,
                    'catalog_id': 'TEST-SYN-AL',
                }
            ],
        }
        completed = self._run_cli(case_5mm, str(TEST_CATALOG))
        self.assertEqual(completed.returncode, 1, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result['status'], 'no_feasible_candidate')
        self.assertIsNone(result['selection'].get('selected'))

        # Test unknown catalog ID: should be ineligible (exit 1, no selection)
        case_unknown = {
            'schema_version': '1.0',
            'case_id': 'catalog-test-unknown-id',
            'title': 'Catalog test: unknown ID',
            'description': 'Test unknown catalog ID makes candidate ineligible',
            'beam': {'length_mm': 100.0, 'width_mm': 20.0, 'tip_force_n': 10.0},
            'constraints': {
                'max_tip_deflection_mm': 2.0,
                'min_yield_safety_factor': 2.0,
            },
            'stock_thicknesses_mm': [3.0],
            'materials': [
                {
                    'id': 'TEST-SYN-AL',
                    'name': 'Aluminum 5052-H32',
                    'provenance': 'H32 temper',
                    'elastic_modulus_gpa': 70.0,
                    'density_kg_m3': 2680.0,
                    'yield_strength_mpa': 180.0,
                    'catalog_id': 'UNKNOWN-ID',
                }
            ],
        }
        completed = self._run_cli(case_unknown, str(TEST_CATALOG))
        self.assertEqual(completed.returncode, 1, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result['status'], 'no_feasible_candidate')
        self.assertIsNone(result['selection'].get('selected'))

    def test_out_of_range_and_unknown_id_return_ineligible(self) -> None:
        """At 3.001 mm, 5 mm and unknown ID: null selection and exit 1."""
        import json, tempfile, os
        from pathlib import Path

        # Test 3.001 mm: out of range for (0, 3] → exit 1, null selection
        case_3001 = {
            'schema_version': '1.0',
            'case_id': 'oorr-3001',
            'title': 'Out of range: 3.001 mm',
            'description': 'Catalog interval (0, 3] does not include 3.001 mm',
            'beam': {'length_mm': 100.0, 'width_mm': 20.0, 'tip_force_n': 10.0},
            'constraints': {
                'max_tip_deflection_mm': 2.0,
                'min_yield_safety_factor': 2.0,
            },
            'stock_thicknesses_mm': [3.001],
            'materials': [
                {
                    'id': 'TEST-SYN-AL',
                    'name': 'Aluminum 5052-H32',
                    'provenance': 'H32 temper',
                    'elastic_modulus_gpa': 70.0,
                    'density_kg_m3': 2680.0,
                    'yield_strength_mpa': 180.0,
                    'catalog_id': 'TEST-SYN-AL',
                }
            ],
        }
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(case_3001, f)
            tmppath = f.name
        try:
            completed = subprocess.run(
                [self.sys_exe, '-m', 'metron', tmppath, '--catalog', str(TEST_CATALOG)],
                cwd=str(ROOT),
                capture_output=True, text=True, encoding='utf-8',
                check=False,
            )
            self.assertEqual(completed.returncode, 1, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result['status'], 'no_feasible_candidate')
            self.assertIsNone(result['selection'].get('selected'))
        finally:
            os.unlink(tmppath)

        # Test 5 mm: out of range for (0, 3] → exit 1, null selection
        case_5mm = {
            'schema_version': '1.0',
            'case_id': 'oorr-5mm',
            'title': 'Out of range: 5 mm',
            'description': 'Catalog interval (0, 3] does not include 5 mm',
            'beam': {'length_mm': 100.0, 'width_mm': 20.0, 'tip_force_n': 10.0},
            'constraints': {
                'max_tip_deflection_mm': 2.0,
                'min_yield_safety_factor': 2.0,
            },
            'stock_thicknesses_mm': [5.0],
            'materials': [
                {
                    'id': 'TEST-SYN-AL',
                    'name': 'Aluminum 5052-H32',
                    'provenance': 'H32 temper',
                    'elastic_modulus_gpa': 70.0,
                    'density_kg_m3': 2680.0,
                    'yield_strength_mpa': 180.0,
                    'catalog_id': 'TEST-SYN-AL',
                }
            ],
        }
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(case_5mm, f)
            tmppath = f.name
        try:
            completed = subprocess.run(
                [self.sys_exe, '-m', 'metron', tmppath, '--catalog', str(TEST_CATALOG)],
                cwd=str(ROOT),
                capture_output=True, text=True, encoding='utf-8',
                check=False,
            )
            self.assertEqual(completed.returncode, 1, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result['status'], 'no_feasible_candidate')
            self.assertIsNone(result['selection'].get('selected'))
        finally:
            os.unlink(tmppath)

        # Test unknown catalog ID: exit 1, null selection
        case_unknown = {
            'schema_version': '1.0',
            'case_id': 'oorr-unknown-id',
            'title': 'Out of range: unknown ID',
            'description': 'Unknown catalog ID makes candidate ineligible',
            'beam': {'length_mm': 100.0, 'width_mm': 20.0, 'tip_force_n': 10.0},
            'constraints': {
                'max_tip_deflection_mm': 2.0,
                'min_yield_safety_factor': 2.0,
            },
            'stock_thicknesses_mm': [3.0],
            'materials': [
                {
                    'id': 'TEST-SYN-AL',
                    'name': 'Aluminum 5052-H32',
                    'provenance': 'H32 temper',
                    'elastic_modulus_gpa': 70.0,
                    'density_kg_m3': 2680.0,
                    'yield_strength_mpa': 180.0,
                    'catalog_id': 'UNKNOWN-ID',
                }
            ],
        }
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(case_unknown, f)
            tmppath = f.name
        try:
            completed = subprocess.run(
                [self.sys_exe, '-m', 'metron', tmppath, '--catalog', str(TEST_CATALOG)],
                cwd=str(ROOT),
                capture_output=True, text=True, encoding='utf-8',
                check=False,
            )
            self.assertEqual(completed.returncode, 1, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result['status'], 'no_feasible_candidate')
            self.assertIsNone(result['selection'].get('selected'))
        finally:
            os.unlink(tmppath)

    def test_synthetic_modulus_matches_catalog_and_keeps_candidate_ineligible(self) -> None:
        catalog_path = ROOT / "metron" / "data" / "materials_catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        material = next(record for record in catalog["materials"] if record["id"] == "SYN-AL-A")
        modulus = next(
            prop for prop in material["properties"] if prop["property"] == "elastic_modulus_gpa"
        )
        self.assertEqual(modulus["value_gpa"], 70.0)
        self.assertEqual(modulus["value_pa"], 70e9)

        case_path = ROOT / "cases" / "support_arm_withheld_10mm.json"
        case = json.loads(case_path.read_text(encoding="utf-8"))
        self.assertEqual(case["materials"][0]["elastic_modulus_gpa"], 70.0)
        # Force the CLI to use the catalog to reproduce the catalog result.
        case["materials"][0]["elastic_modulus_gpa"] = 60.0
        completed = self._run_cli(case, str(catalog_path))
        self.assertEqual(completed.returncode, 1, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result["status"], "no_feasible_candidate")
        self.assertIsNone(result["selection"]["selected"])
        self.assertEqual(result["selection"]["failed_constraints"], ["lacks_applicable_evidence"])
        candidate, = result["candidates"]
        inertia = 0.020 * 0.010**3 / 12
        expected_deflection = 10.0 * 0.100**3 / (3 * 70e9 * inertia)
        self.assertAlmostEqual(candidate["tip_deflection_m"], expected_deflection, places=14)
        self.assertEqual(candidate["tip_deflection_mm_display"], "0.0285714")
        self.assertTrue(candidate["checks"]["tip_deflection"]["passes"])
        self.assertTrue(candidate["checks"]["yield_safety"]["passes"])
        self.assertAlmostEqual(candidate["yield_safety_factor"], 200.0 / 3.0)
        self.assertEqual(candidate["outcome_category"], "lacks applicable evidence")
        self.assertEqual(
            [reason["code"] for reason in candidate["rejection_reasons"]],
            ["lacks_applicable_evidence"],
        )

    def test_sourced_yield_density_and_modulus_override_conflicting_inline_values(self) -> None:
        case = load_case_file(REFERENCE_CASE)
        catalog_id = "TEST-SYN-AL"
        material = replace(
            case.materials[0],
            elastic_modulus_pa=60e9,
            density_kg_m3=3000.0,
            yield_strength_pa=100e6,
            catalog_id=catalog_id,
            _source_property={"catalog_id": catalog_id},
        )
        case = replace(
            case,
            materials=(material,),
            stock_thicknesses_m=(0.003,),
            constraints=replace(case.constraints, max_tip_deflection_m=0.002),
        )
        properties = self.catalog["materials"][0]["properties"]
        properties[0]["typical_or_minimum"] = "minimum"
        properties.extend([
            {"property": "elastic_modulus_gpa", "value_gpa": 70.0},
            {"property": "density_kg_m3", "value_kg_m3": 2680.0},
        ])
        selected = evaluate_case(case, catalog=self.catalog).selected
        self.assertIsNotNone(selected)
        inertia = 0.020 * 0.003**3 / 12
        bending_stress = 6 * 10.0 * 0.100 / (0.020 * 0.003**2)
        self.assertAlmostEqual(selected.mass_kg, 2680.0 * 0.100 * 0.020 * 0.003, places=12)
        self.assertAlmostEqual(
            selected.tip_deflection_m, 10.0 * 0.100**3 / (3 * 70.0e9 * inertia), places=12
        )
        self.assertAlmostEqual(selected.yield_safety_factor, 180e6 / bending_stress)
        self.assertEqual(selected.governing_property, "tip_deflection")
        self.assertFalse(selected.uses_typical)

        properties[0]["thickness_interval_mm"] = "(0-3]"
        rejected = evaluate_case(case, catalog=self.catalog)
        self.assertIsNone(rejected.selected)
        self.assertIn("lacks_applicable_evidence", rejected.candidates[0].rejection_codes)

    def test_legacy_inline_case_uses_inline_values_with_catalog_loaded(self) -> None:
        case = load_case_file(REFERENCE_CASE)
        self.catalog["materials"][0]["id"] = case.materials[0].material_id
        expected = evaluate_case(case)
        actual = evaluate_case(case, catalog=self.catalog)
        self.assertIsNotNone(actual.selected)
        self.assertEqual(actual, expected)

    def test_deflection_is_the_only_failed_limit_with_applicable_yield(self) -> None:
        case = load_case_file(REFERENCE_CASE)
        catalog_id = "TEST-SYN-AL"
        material = replace(
            case.materials[0],
            catalog_id=catalog_id,
            _source_property={"catalog_id": catalog_id},
        )
        case = replace(case, materials=(material,), stock_thicknesses_m=(0.003,))
        evaluation = evaluate_case(case, catalog=self.catalog)
        self.assertIsNone(evaluation.selected)
        candidate, = evaluation.candidates
        self.assertTrue(candidate.yield_passes)
        self.assertEqual(candidate.rejection_codes, (DEFLECTION_REJECTION,))
        self.assertEqual(candidate.governing_property, "tip_deflection")


class DirectCatalogEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.loaded_case = load_case_file(ROOT / "cases" / "support_arm_withheld_10mm.json")
        source, = self.loaded_case.materials
        self.material = Material(
            material_id=source.material_id,
            name=source.name,
            provenance=source.provenance,
            elastic_modulus_pa=source.elastic_modulus_pa,
            density_kg_m3=source.density_kg_m3,
            yield_strength_pa=source.yield_strength_pa,
            catalog_id=source.catalog_id,
        )
        self.case = replace(self.loaded_case, materials=(self.material,))

    def yield_catalog(self, *, interval: str = "(0, 10]", source: str = "Test yield source") -> dict:
        return {"materials": [{
            "id": self.material.catalog_id,
            "properties": [{
                "property": "yield_strength_mpa",
                "value_mpa": 250.0,
                "typical_or_minimum": "minimum",
                "thickness_interval_mm": interval,
                "source_applicability": source,
            }],
        }]}

    def assert_missing_evidence(self, case: Case, catalog: dict | None) -> None:
        evaluation = evaluate_case(case, catalog=catalog)
        self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
        self.assertIsNone(evaluation.selected)
        candidate = candidate_at(evaluation, 10.0)
        self.assertTrue(candidate.deflection_passes)
        self.assertTrue(candidate.yield_passes)
        self.assertEqual(candidate.rejection_codes, (EVIDENCE_REJECTION,))

    def test_6061_direct_api_rejects_missing_evidence_like_loaded_case(self) -> None:
        catalog_path = ROOT / "metron" / "data" / "materials_catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))

        self.assert_missing_evidence(self.loaded_case, catalog)
        self.assert_missing_evidence(self.case, catalog)

    def test_direct_inline_catalog_id_matches_json_selection(self) -> None:
        case = load_case_file(REFERENCE_CASE)
        material, = case.materials
        document = json.loads(REFERENCE_CASE.read_text(encoding="utf-8"))
        material_json, = document["materials"]

        for catalog_id in (None, "", " \t "):
            with self.subTest(catalog_id=catalog_id):
                if catalog_id is None:
                    material_json.pop("catalog_id", None)
                else:
                    material_json["catalog_id"] = catalog_id
                loaded = evaluate_case(parse_case_document(document))
                direct_material = replace(material, catalog_id=catalog_id)
                direct = evaluate_case(replace(case, materials=(direct_material,)))

                self.assertEqual(loaded.status, STATUS_FEASIBLE)
                self.assertIsNotNone(loaded.selected)
                self.assertEqual(direct.selected, loaded.selected)

    def test_direct_catalog_reference_without_catalog_is_ineligible(self) -> None:
        padded = replace(self.material, catalog_id=f" {self.material.catalog_id} ")
        for material in (self.material, padded):
            with self.subTest(material=material):
                self.assert_missing_evidence(replace(self.case, materials=(material,)), None)

    def test_direct_catalog_reference_rejects_out_of_range_or_unsourced_yield(self) -> None:
        for evidence in (self.yield_catalog(interval="(0, 9]"), self.yield_catalog(source="")):
            with self.subTest(evidence=evidence):
                self.assert_missing_evidence(self.case, evidence)

    def test_direct_catalog_reference_uses_applicable_sourced_properties(self) -> None:
        catalog = self.yield_catalog()
        catalog["materials"][0]["properties"].extend([
            {"property": "elastic_modulus_gpa", "value_gpa": 70.0},
            {"property": "density_kg_m3", "value_kg_m3": 2680.0},
        ])
        loaded = evaluate_case(self.loaded_case, catalog=catalog)
        padded = replace(self.material, catalog_id=f" {self.material.catalog_id} ")
        direct = evaluate_case(replace(self.case, materials=(padded,)), catalog=catalog)

        self.assertEqual(direct.status, STATUS_FEASIBLE)
        self.assertIsNotNone(direct.selected)
        self.assertIsNotNone(loaded.selected)
        self.assertEqual(direct.selected.tip_deflection_m, loaded.selected.tip_deflection_m)
        self.assertEqual(direct.selected.mass_kg, loaded.selected.mass_kg)
        self.assertEqual(direct.selected.yield_safety_factor, loaded.selected.yield_safety_factor)
        self.assertAlmostEqual(
            direct.selected.yield_safety_factor, 250e6 / direct.selected.max_bending_stress_pa
        )
        self.assertFalse(direct.selected.uses_typical)

    def test_direct_inline_material_remains_eligible(self) -> None:
        inline = replace(self.material, catalog_id=None)
        result = evaluate_case(replace(self.case, materials=(inline,)), catalog=self.yield_catalog())
        self.assertEqual(result.status, STATUS_FEASIBLE)
        self.assertIsNotNone(result.selected)
        self.assertEqual(candidate_at(result, 10.0).rejection_codes, ())


EXTRUSION_CASE = ROOT / "cases" / "support_arm_synthetic_extrusion.json"
MATERIALS_CATALOG = ROOT / "metron" / "data" / "materials_catalog.json"


class ExtrudedStockSelectionTests(unittest.TestCase):
    """Synthetic extrusion-like selection: catalog yield evidence end to end."""

    def setUp(self) -> None:
        self.catalog = json.loads(MATERIALS_CATALOG.read_text(encoding="utf-8"))
        self.case = load_case_file(EXTRUSION_CASE)
        self.record = next(
            record for record in self.catalog["materials"]
            if record["id"] == "SYN-AL-B"
        )

    def test_catalog_record_is_scoped_to_thin_extruded_stock(self) -> None:
        yield_rows = [
            prop for prop in self.record["properties"]
            if prop["property"] == "yield_strength_mpa"
        ]
        self.assertEqual(len(yield_rows), 1)
        row, = yield_rows
        self.assertEqual(row["typical_or_minimum"], "minimum")
        self.assertEqual(row["value_mpa"], 220.0)
        self.assertEqual(row["thickness_interval_mm"], "(0, 6.30]")
        self.assertEqual(row["product_form"], "extrusion")
        self.assertIsNone(row["url"])
        self.assertIn("Synthetic", row["source_applicability"])
        self.assertEqual(row["page_table_row"], "Synthetic record; no datasheet")
        self.assertEqual(self.case.materials[0].catalog_id, "SYN-AL-B")
        self.assertEqual(self.case.materials[0].product_form, "extrusion")

    def test_worked_case_selects_lightest_qualifying_stock(self) -> None:
        evaluation = evaluate_case(self.case, catalog=self.catalog)
        self.assertEqual(evaluation.status, STATUS_FEASIBLE)
        self.assertEqual(len(evaluation.candidates), 3)
        selected = evaluation.selected
        self.assertIsNotNone(selected)
        self.assertEqual(selected.thickness_m, 0.004)
        self.assertAlmostEqual(selected.mass_kg, 0.0216, places=12)
        self.assertAlmostEqual(
            selected.tip_deflection_m,
            4 * 10.0 * 0.100**3 / (70e9 * 0.020 * 0.004**3),
            places=14,
        )
        self.assertAlmostEqual(selected.yield_safety_factor, 220e6 / 18.75e6, places=12)
        self.assertFalse(selected.uses_typical)
        self.assertIn("Synthetic", selected.reference_note)
        self.assertEqual(
            [candidate.rejection_codes for candidate in evaluation.candidates],
            [(DEFLECTION_REJECTION,), (), ()],
        )

        thin = candidate_at(evaluation, 3.0)
        self.assertTrue(thin.yield_passes)
        self.assertFalse(thin.deflection_passes)
        thick = candidate_at(evaluation, 5.0)
        self.assertTrue(thick.meets_all_constraints)
        self.assertGreater(thick.mass_kg, selected.mass_kg)

    def test_wrong_product_form_is_rejected(self) -> None:
        material = replace(self.case.materials[0], product_form="plate")
        case = replace(self.case, materials=(material,))
        evaluation = evaluate_case(case, catalog=self.catalog)
        self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
        self.assertIsNone(evaluation.selected)
        for candidate in evaluation.candidates:
            self.assertIn(EVIDENCE_REJECTION, candidate.rejection_codes)
        candidate = candidate_at(evaluation, 4.0)
        self.assertTrue(candidate.deflection_passes)
        self.assertTrue(candidate.yield_passes)
        self.assertEqual(
            candidate.governing_source,
            "catalog yield evidence requires product form extrusion; case declares plate",
        )

    def test_missing_product_form_is_rejected(self) -> None:
        material = replace(self.case.materials[0], product_form=None)
        evaluation = evaluate_case(
            replace(self.case, materials=(material,)), catalog=self.catalog
        )
        self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
        self.assertIn(EVIDENCE_REJECTION, candidate_at(evaluation, 4.0).rejection_codes)

    def test_out_of_range_thickness_is_rejected(self) -> None:
        case = replace(self.case, stock_thicknesses_m=(0.010,))
        evaluation = evaluate_case(case, catalog=self.catalog)
        self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
        candidate, = evaluation.candidates
        self.assertEqual(candidate.rejection_codes, (EVIDENCE_REJECTION,))
        self.assertTrue(candidate.deflection_passes)
        self.assertTrue(candidate.yield_passes)
        self.assertEqual(
            candidate.governing_source,
            "yield from catalog interval not applicable at 10 mm",
        )

    def test_interval_upper_bound_is_inclusive(self) -> None:
        case = replace(self.case, stock_thicknesses_m=(0.0063,))
        evaluation = evaluate_case(case, catalog=self.catalog)
        self.assertEqual(evaluation.status, STATUS_FEASIBLE)
        self.assertIsNotNone(evaluation.selected)
        self.assertEqual(candidate_at(evaluation, 6.3).rejection_codes, ())

    def test_original_10mm_example_remains_a_rejection(self) -> None:
        case = load_case_file(ROOT / "cases" / "support_arm_withheld_10mm.json")
        evaluation = evaluate_case(case, catalog=self.catalog)
        self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
        candidate = candidate_at(evaluation, 10.0)
        self.assertEqual(candidate.rejection_codes, (EVIDENCE_REJECTION,))
        self.assertIsNone(evaluation.selected)
        # The numerical control is reported separately from the eligibility gap.
        self.assertTrue(candidate.deflection_passes)
        self.assertTrue(candidate.yield_passes)
        self.assertEqual(candidate.governing_constraint, "yield_safety_factor")
        self.assertGreater(candidate.yield_utilization, candidate.deflection_utilization)
        # Legacy fields keep their previous values.
        self.assertEqual(
            candidate.governing_property, "yield_safety_factor (extrapolated)"
        )
        self.assertIsNotNone(candidate.yield_evidence)
        self.assertTrue(candidate.yield_evidence.is_nominal)
        self.assertEqual(candidate.yield_evidence.basis, "inline")

    def test_extrusion_evidence_is_structured_and_synthetic(self) -> None:
        evaluation = evaluate_case(self.case, catalog=self.catalog)
        selected = evaluation.selected
        self.assertIsNotNone(selected)
        self.assertEqual(selected.governing_constraint, "tip_deflection")
        evidence = selected.yield_evidence
        self.assertIsNotNone(evidence)
        self.assertEqual(evidence.value_pa, 220e6)
        self.assertEqual(evidence.basis, "minimum")
        self.assertTrue(evidence.applies)
        self.assertIsNone(evidence.source_url)
        self.assertEqual(evidence.source_location, "Synthetic record; no datasheet")
        self.assertIn("Synthetic", evidence.source_note)
        self.assertEqual(evidence.product_form, "extrusion")
        self.assertEqual(evidence.thickness_interval_mm, "(0, 6.30]")

    def test_python_and_cli_agree(self) -> None:
        completed = subprocess.run(
            [sys.executable, "-m", "metron", str(EXTRUSION_CASE),
             "--catalog", str(MATERIALS_CATALOG)],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stderr, "")
        result = json.loads(completed.stdout)
        evaluation = evaluate_case(self.case, catalog=self.catalog)
        self.assertEqual(result["status"], evaluation.status)
        self.assertIsNotNone(evaluation.selected)
        selected = result["selection"]["selected"]
        self.assertEqual(selected["thickness_m"], evaluation.selected.thickness_m)
        self.assertAlmostEqual(selected["mass_kg"], evaluation.selected.mass_kg, places=12)
        for raw, candidate in zip(result["candidates"], evaluation.candidates):
            self.assertEqual(
                [reason["code"] for reason in raw["rejection_reasons"]],
                list(candidate.rejection_codes),
            )
            self.assertEqual(raw["outcome_category"], candidate.outcome_category)
            self.assertEqual(raw["governing_property"], candidate.governing_property)
            self.assertEqual(raw["uses_typical"], candidate.uses_typical)
        self.assertEqual(result["materials"][0]["product_form"], "extrusion")

    def test_synthetic_reference_still_selects_21_6_g(self) -> None:
        evaluation = evaluate_case(load_case_file(REFERENCE_CASE))
        self.assertEqual(evaluation.status, STATUS_FEASIBLE)
        self.assertIsNotNone(evaluation.selected)
        self.assertEqual(evaluation.selected.thickness_m, 0.004)
        self.assertAlmostEqual(evaluation.selected.mass_kg, 0.0216, places=12)


SHEET_CASE = ROOT / "cases" / "support_arm_synthetic_sheet.json"


class RolledSheetEvidenceTests(unittest.TestCase):
    """Synthetic sheet-like stock: banded minimum yield for one product form."""

    def setUp(self) -> None:
        self.catalog = json.loads(MATERIALS_CATALOG.read_text(encoding="utf-8"))
        self.case = load_case_file(SHEET_CASE)
        self.record = next(
            record for record in self.catalog["materials"]
            if record["id"] == "SYN-AL-C"
        )

    def test_catalog_record_has_banded_minimums_for_sheet_stock(self) -> None:
        yield_rows = [
            prop for prop in self.record["properties"]
            if prop["property"] == "yield_strength_mpa"
        ]
        self.assertEqual(
            [row["thickness_interval_mm"] for row in yield_rows],
            ["[0.4, 0.63)", "[0.63, 1.2)", "[1.2, 6.3]"],
        )
        for row in yield_rows:
            self.assertEqual(row["value_mpa"], 150.0)
            self.assertEqual(row["typical_or_minimum"], "minimum")
            self.assertEqual(row["product_form"], "sheet")
            self.assertIsNone(row["url"])
            self.assertIn("Synthetic", row["source_applicability"])
        self.assertEqual(self.case.materials[0].catalog_id, "SYN-AL-C")
        self.assertEqual(self.case.materials[0].product_form, "sheet")

    def test_worked_case_selects_lightest_qualifying_sheet(self) -> None:
        evaluation = evaluate_case(self.case, catalog=self.catalog)
        self.assertEqual(evaluation.status, STATUS_FEASIBLE)
        self.assertIsNotNone(evaluation.selected)
        self.assertEqual(evaluation.selected.thickness_m, 0.0047625)
        self.assertAlmostEqual(evaluation.selected.mass_kg, 0.025527, places=12)
        self.assertAlmostEqual(
            evaluation.selected.tip_deflection_m,
            4 * 10.0 * 0.100**3 / (70e9 * 0.020 * 0.0047625**3),
            places=14,
        )
        bending_stress = 6 * 10.0 * 0.100 / (0.020 * 0.0047625**2)
        self.assertAlmostEqual(
            evaluation.selected.yield_safety_factor, 150e6 / bending_stress, places=12
        )
        self.assertFalse(evaluation.selected.uses_typical)

        self.assertEqual(
            candidate_at(evaluation, 2.54).rejection_codes, (DEFLECTION_REJECTION,)
        )
        self.assertEqual(
            candidate_at(evaluation, 3.175).rejection_codes, (DEFLECTION_REJECTION,)
        )
        self.assertEqual(candidate_at(evaluation, 4.7625).rejection_codes, ())
        thick = candidate_at(evaluation, 6.35)
        self.assertEqual(thick.rejection_codes, (EVIDENCE_REJECTION,))
        self.assertTrue(thick.deflection_passes)
        self.assertTrue(thick.yield_passes)

    def test_wrong_or_missing_product_form_is_rejected(self) -> None:
        for form in ("plate", "extrusion", None):
            with self.subTest(product_form=form):
                material = replace(self.case.materials[0], product_form=form)
                evaluation = evaluate_case(
                    replace(self.case, materials=(material,)), catalog=self.catalog
                )
                self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
                self.assertIn(
                    EVIDENCE_REJECTION, candidate_at(evaluation, 4.7625).rejection_codes
                )

    def test_thickness_outside_every_band_is_rejected(self) -> None:
        for thickness_mm in (0.3, 6.31):
            with self.subTest(thickness_mm=thickness_mm):
                case = replace(self.case, stock_thicknesses_m=(thickness_mm / 1000,))
                evaluation = evaluate_case(case, catalog=self.catalog)
                self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
                self.assertIn(
                    EVIDENCE_REJECTION, evaluation.candidates[0].rejection_codes
                )

    def test_band_boundaries_resolve_to_exactly_one_record(self) -> None:
        for thickness_mm in (0.4, 0.63, 1.2, 6.3):
            with self.subTest(thickness_mm=thickness_mm):
                case = replace(self.case, stock_thicknesses_m=(thickness_mm / 1000,))
                candidate = evaluate_case(case, catalog=self.catalog).candidates[0]
                self.assertNotIn(EVIDENCE_REJECTION, candidate.rejection_codes)

    def test_malformed_or_ambiguous_band_cannot_support_selection(self) -> None:
        yield_row = next(
            prop for prop in self.record["properties"]
            if prop["property"] == "yield_strength_mpa"
            and prop["thickness_interval_mm"] == "[1.2, 6.3]"
        )
        original_interval = yield_row["thickness_interval_mm"]
        yield_row["thickness_interval_mm"] = "[1.2, 4.0]"
        try:
            evaluation = evaluate_case(self.case, catalog=self.catalog)
            self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
            self.assertIn(
                EVIDENCE_REJECTION, candidate_at(evaluation, 4.7625).rejection_codes
            )
        finally:
            yield_row["thickness_interval_mm"] = original_interval

        self.record["properties"].append(dict(yield_row))
        try:
            evaluation = evaluate_case(self.case, catalog=self.catalog)
            self.assertEqual(evaluation.status, STATUS_NO_FEASIBLE_CANDIDATE)
            self.assertIn(
                EVIDENCE_REJECTION, candidate_at(evaluation, 4.7625).rejection_codes
            )
        finally:
            self.record["properties"].pop()

    def test_python_and_cli_agree(self) -> None:
        completed = subprocess.run(
            [sys.executable, "-m", "metron", str(SHEET_CASE),
             "--catalog", str(MATERIALS_CATALOG)],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        evaluation = evaluate_case(self.case, catalog=self.catalog)
        self.assertEqual(result["status"], evaluation.status)
        self.assertEqual(
            result["selection"]["selected"]["thickness_m"],
            evaluation.selected.thickness_m,
        )
        self.assertAlmostEqual(
            result["selection"]["selected"]["mass_kg"],
            evaluation.selected.mass_kg,
            places=12,
        )
        for raw, candidate in zip(result["candidates"], evaluation.candidates):
            self.assertEqual(
                [reason["code"] for reason in raw["rejection_reasons"]],
                list(candidate.rejection_codes),
            )
        self.assertEqual(result["materials"][0]["product_form"], "sheet")


class SyntheticBundledDataTests(unittest.TestCase):
    """The release tree ships only synthetic material data."""

    def test_materials_catalog_is_synthetic(self) -> None:
        catalog = json.loads(MATERIALS_CATALOG.read_text(encoding="utf-8"))
        self.assertTrue(catalog["materials"])
        for record in catalog["materials"]:
            with self.subTest(record=record["id"]):
                self.assertTrue(record["id"].startswith("SYN-"))
                for prop in record["properties"]:
                    self.assertIsNone(prop.get("url"))
                    self.assertIn("Synthetic", prop["source_applicability"])
                    self.assertIn("Synthetic", prop["condition_or_form"])

    def test_boundary_fixture_keeps_its_synthetic_interval(self) -> None:
        catalog = json.loads(TEST_CATALOG.read_text(encoding="utf-8"))
        record, = catalog["materials"]
        row, = record["properties"]
        self.assertEqual(record["id"], "TEST-SYN-AL")
        self.assertEqual(row["value_mpa"], 180.0)
        self.assertEqual(row["thickness_interval_mm"], "(0, 3]")
        self.assertIn("Synthetic", row["source_applicability"])
        self.assertNotIn("VTECH", row["source_applicability"])


if __name__ == "__main__":
    unittest.main()
