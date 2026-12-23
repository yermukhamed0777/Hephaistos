"""Independent checks for the teaching envelope and its catalog-aware input policy."""

import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from metron.beam import (
    maximum_bending_stress,
    self_weight_force,
    self_weight_tip_deflection,
    tip_deflection,
    yield_safety_factor,
)
from metron.case import load_case_file
from metron.envelope import (
    ENVELOPE_SCHEMA_VERSION,
    EnvelopeError,
    diagnostics_envelope,
    envelope_dict,
    load_envelope,
)
from metron.solver import evaluate_case

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "metron" / "data" / "materials_catalog.json"


class EnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.case = load_case_file(ROOT / "cases" / "support_arm_reference.json")

    def test_reference_limits_use_stiffness_and_yield_equations(self):
        rows = load_envelope(self.case)
        self.assertEqual(len(rows), 3)
        row = rows[1]
        self.assertAlmostEqual(row.thickness_mm, 4)
        self.assertAlmostEqual(row.mass_g, 21.6)
        self.assertAlmostEqual(row.deflection_limit_n, 11.2)
        self.assertAlmostEqual(row.yield_limit_n, 40)
        self.assertAlmostEqual(row.load_reserve_ratio, 1.12)
        self.assertEqual(row.governing_constraint, "deflection")
        self.assertLess(rows[0].load_reserve_ratio, 1)

    def test_yield_governs_when_deflection_limit_is_relaxed(self):
        case = replace(self.case, constraints=replace(self.case.constraints, max_tip_deflection_m=0.010))
        row = load_envelope(case)[1]
        self.assertEqual(row.governing_constraint, "yield")
        self.assertAlmostEqual(row.governing_limit_n, 40)

    def test_catalog_reference_is_not_an_inline_teaching_input(self):
        case = load_case_file(ROOT / "cases" / "support_arm_withheld_10mm.json")
        with self.assertRaises(EnvelopeError) as caught:
            load_envelope(case)
        self.assertEqual(caught.exception.code, "catalog_required")
        rows = load_envelope(case, CATALOG)
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0].yield_limit_n)
        self.assertEqual(rows[0].governing_constraint, "lacks_applicable_evidence")
        self.assertFalse(rows[0].passes)
        self.assertEqual(rows[0].evidence_status, "withheld")

    def test_doubling_force_preserves_limits_and_halves_reserve(self):
        original = load_envelope(self.case)[1]
        beam = replace(self.case.beam, tip_force_n=2 * self.case.beam.tip_force_n)
        doubled = load_envelope(replace(self.case, beam=beam))[1]
        self.assertAlmostEqual(doubled.deflection_limit_n, original.deflection_limit_n)
        self.assertAlmostEqual(doubled.yield_limit_n, original.yield_limit_n)
        self.assertAlmostEqual(doubled.load_reserve_ratio, original.load_reserve_ratio / 2)

    def test_tied_limits(self):
        limits = self.case.constraints
        tied = limits.max_tip_deflection_m * 40 / 11.2
        for scale, expected in ((1, "both"), (1 + 5e-13, "both"), (1 + 2e-12, "yield")):
            with self.subTest(scale=scale):
                changed = replace(limits, max_tip_deflection_m=tied * scale)
                row = load_envelope(replace(self.case, constraints=changed))[1]
                self.assertEqual(row.governing_constraint, expected)
                self.assertAlmostEqual(row.governing_limit_n, 40)

    def test_mixed_case_rejects_catalog_even_after_an_inline_material(self):
        catalog_case = load_case_file(ROOT / "cases" / "support_arm_withheld_10mm.json")
        mixed = replace(self.case, materials=self.case.materials + catalog_case.materials)
        with self.assertRaises(EnvelopeError) as caught:
            load_envelope(mixed)
        self.assertEqual(caught.exception.code, "catalog_required")
        rows = load_envelope(mixed, CATALOG)
        self.assertEqual(len(rows), len(mixed.materials) * len(mixed.stock_thicknesses_m))
        for row in rows:
            expected = "withheld" if row.material_id == "SYN-AL-A" else "inline"
            self.assertEqual(row.evidence_status, expected)

    def test_nonrepresentable_load_is_rejected(self):
        limits = replace(self.case.constraints, max_tip_deflection_m=1e306)
        with self.assertRaisesRegex(ValueError, "numerical range"):
            load_envelope(replace(self.case, constraints=limits))

    def test_boundary_against_forward_solver(self):
        for row in load_envelope(self.case):
            for factor, expected in ((0.999, True), (1.001, False)):
                with self.subTest(thickness=row.thickness_mm, factor=factor):
                    beam = replace(self.case.beam, tip_force_n=row.governing_limit_n * factor)
                    case = replace(self.case, beam=beam,
                                   stock_thicknesses_m=(row.thickness_mm / 1000,))
                    self.assertEqual(evaluate_case(case).selected is not None, expected)

    def run_cli(self, filename, *options):
        return subprocess.run(
            [sys.executable, "-m", "metron.envelope", str(ROOT / "cases" / filename), *options],
            cwd=ROOT, text=True, capture_output=True, check=False,
        )

    def test_cli_redirected_csv_preserves_unicode_and_embedded_newlines(self):
        data = json.loads((ROOT / "cases/support_arm_reference.json").read_text(encoding="utf-8"))
        material_id = '\u6750\u6599,"A"\r\nB'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "case.json"
            data["materials"][0]["id"] = material_id
            path.write_text(json.dumps(data), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "metron.envelope", str(path)],
                cwd=ROOT, capture_output=True, env=dict(os.environ, PYTHONIOENCODING="ascii"),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = list(csv.DictReader(io.StringIO(result.stdout.decode("utf-8"), newline="")))
            self.assertEqual([r["material_id"] for r in rows], [material_id] * 3)

            for invalid in ('{"broken":', json.dumps(data).replace(r"\u6750", r"\ud800")):
                path.write_text(invalid, encoding="utf-8")
                rejected = self.run_cli(path)
                self.assertEqual(rejected.returncode, 2)
                self.assertEqual(rejected.stdout, "")
                self.assertNotIn("Traceback", rejected.stderr)

    def test_cli_csv_covers_all_pairs(self):
        filename = "support_arm_material_choice.json"
        case = load_case_file(ROOT / "cases" / filename)
        result = self.run_cli(filename)
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(csv.DictReader(result.stdout.splitlines()))
        self.assertEqual(len(rows), len(case.materials) * len(case.stock_thicknesses_m))
        self.assertCountEqual(
            [(row["material_id"], float(row["thickness_mm"])) for row in rows],
            [(m.material_id, t * 1000) for m in case.materials for t in case.stock_thicknesses_m],
        )
        for row in rows:
            limit = min(float(row["deflection_limit_n"]), float(row["yield_limit_n"]))
            self.assertAlmostEqual(float(row["governing_limit_n"]), limit)
            self.assertAlmostEqual(float(row["load_reserve_ratio"]), limit / case.beam.tip_force_n)

    def test_cli_refuses_catalog_and_missing_input_without_partial_csv(self):
        refused = (
            ("support_arm_withheld_10mm.json", (), "catalog"),
            (
                "support_arm_withheld_10mm.json",
                ("--catalog", str(CATALOG)),
                "no applicable yield evidence",
            ),
            ("missing-file.json", (), ""),
        )
        for filename, options, message in refused:
            with self.subTest(filename=filename, options=options):
                result = self.run_cli(filename, *options)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)
                if message:
                    self.assertIn(message, result.stderr)

    def test_cli_json_matches_envelope_dict_for_an_inline_case(self):
        filename = "support_arm_reference.json"
        case = load_case_file(ROOT / "cases" / filename)
        expected = envelope_dict(case)
        result = self.run_cli(filename, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload, expected)
        self.assertEqual(payload["mode"], "load_envelope")
        self.assertEqual(len(payload["limits"]), len(case.materials) * len(case.stock_thicknesses_m))
        for row in payload["limits"]:
            self.assertIn("yield_limit_small_deflection_valid", row["diagnostics"])

    def test_cli_json_withheld_catalog_case_exits_zero_with_null_limits(self):
        filename = "support_arm_withheld_10mm.json"
        case = load_case_file(ROOT / "cases" / filename)
        expected = envelope_dict(case, CATALOG)
        result = self.run_cli(filename, "--catalog", str(CATALOG), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload, expected)
        self.assertEqual(payload["summary"]["withheld_pair_count"], 1)
        withheld, = [row for row in payload["limits"] if row["evidence_status"] == "withheld"]
        self.assertIsNone(withheld["yield_limit_n"])
        self.assertIsNone(withheld["governing_limit_n"])
        self.assertIsNone(withheld["load_reserve_ratio"])
        self.assertEqual(withheld["governing_constraint"], "lacks_applicable_evidence")
        self.assertFalse(withheld["passes"])

    def test_cli_json_catalog_required_exits_two_without_payload(self):
        result = self.run_cli("support_arm_withheld_10mm.json", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("catalog", result.stderr)


class EnvelopeDiagnosticsTests(unittest.TestCase):
    """The envelope reports model validity; it never changes a limit."""

    def setUp(self):
        self.case = load_case_file(ROOT / "cases" / "support_arm_reference.json")
        self.limits = load_envelope(self.case)
        self.diagnostics = diagnostics_envelope(self.case)

    def test_diagnostics_align_one_to_one_with_limits(self):
        self.assertEqual(len(self.diagnostics), len(self.limits))
        self.assertEqual(
            [(d.material_id, d.thickness_mm) for d in self.diagnostics],
            [(row.material_id, row.thickness_mm) for row in self.limits],
        )

    def test_reference_4mm_pair_reads_slender_and_small_deflection(self):
        row = self.diagnostics[1]
        self.assertAlmostEqual(row.thickness_mm, 4)
        self.assertAlmostEqual(row.slenderness_ratio, 25.0)
        self.assertTrue(row.slender_beam_applicable)
        self.assertAlmostEqual(row.deflection_to_length_ratio, 0.004464286, places=9)
        self.assertTrue(row.yield_limit_small_deflection_valid)

    def test_deflection_ratio_is_published_tip_deflection_over_span(self):
        selected = evaluate_case(self.case).selected
        row = next(r for r in self.diagnostics if r.thickness_mm == 4)
        self.assertAlmostEqual(
            row.deflection_to_length_ratio,
            selected.tip_deflection_m / self.case.beam.length_m,
            places=12,
        )

    def test_yield_diagnostic_matches_the_envelope_yield_limit(self):
        yield_row = next(r for r in self.limits if r.thickness_mm == 4)
        diagnostic = next(r for r in self.diagnostics if r.thickness_mm == 4)
        self.assertAlmostEqual(diagnostic.max_tip_load_yield_n, yield_row.yield_limit_n)

    def test_yield_load_reaches_exactly_the_minimum_safety_factor(self):
        diagnostic = next(r for r in self.diagnostics if r.thickness_mm == 4)
        stress = maximum_bending_stress(
            diagnostic.max_tip_load_yield_n,
            self.case.beam.length_m,
            self.case.beam.width_m,
            0.004,
        )
        self.assertAlmostEqual(
            yield_safety_factor(
                self.case.materials[0].yield_strength_pa, stress
            ),
            self.case.constraints.min_yield_safety_factor,
            places=12,
        )

    def test_self_weight_tip_deflection_equals_the_equivalent_tip_load(self):
        diagnostic = next(r for r in self.diagnostics if r.thickness_mm == 4)
        mass_kg = next(r for r in self.limits if r.thickness_mm == 4).mass_g / 1000
        expected_m = self_weight_tip_deflection(
            mass_kg,
            self.case.beam.length_m,
            self.case.beam.width_m,
            0.004,
            self.case.materials[0].elastic_modulus_pa,
        )
        self.assertAlmostEqual(
            diagnostic.self_weight_tip_deflection_mm, expected_m * 1000, places=12
        )
        self.assertAlmostEqual(
            diagnostic.self_weight_tip_deflection_mm,
            tip_deflection(
                0.375 * self_weight_force(mass_kg),
                self.case.beam.length_m,
                self.case.beam.width_m,
                0.004,
                self.case.materials[0].elastic_modulus_pa,
            )
            * 1000,
            places=12,
        )

    def test_self_weight_is_reported_but_not_applied_to_the_limits(self):
        diagnostic = next(r for r in self.diagnostics if r.thickness_mm == 4)
        row = next(r for r in self.limits if r.thickness_mm == 4)
        self.assertAlmostEqual(diagnostic.self_weight_n, 0.0216 * 9.80665)
        self.assertAlmostEqual(row.deflection_limit_n, 11.2)
        self.assertAlmostEqual(row.load_reserve_ratio, 1.12)

    def test_thin_pair_is_flagged_as_no_longer_slender(self):
        case = replace(self.case, stock_thicknesses_m=(0.020,))
        diagnostic = diagnostics_envelope(case)[0]
        self.assertAlmostEqual(diagnostic.slenderness_ratio, 5.0)
        self.assertFalse(diagnostic.slender_beam_applicable)

    def test_flexible_yield_governed_pair_fails_the_small_deflection_check(self):
        material = replace(self.case.materials[0], yield_strength_pa=300e6)
        case = replace(
            self.case,
            materials=(material,),
            stock_thicknesses_m=(0.001,),
            constraints=replace(self.case.constraints, max_tip_deflection_m=0.050),
        )
        row = load_envelope(case)[0]
        diagnostic = diagnostics_envelope(case)[0]
        self.assertEqual(row.governing_constraint, "yield")
        self.assertTrue(diagnostic.slender_beam_applicable)
        self.assertFalse(diagnostic.yield_limit_small_deflection_valid)
        self.assertGreater(diagnostic.deflection_to_length_ratio, 0.05)

    def test_diagnostics_reject_catalog_backed_cases(self):
        case = load_case_file(ROOT / "cases" / "support_arm_withheld_10mm.json")
        with self.assertRaises(EnvelopeError) as caught:
            diagnostics_envelope(case)
        self.assertEqual(caught.exception.code, "catalog_required")
        diagnostics = diagnostics_envelope(case, CATALOG)
        self.assertEqual(len(diagnostics), 1)
        self.assertAlmostEqual(diagnostics[0].thickness_mm, 10.0)
        self.assertTrue(diagnostics[0].slender_beam_applicable)
        self.assertTrue(diagnostics[0].yield_limit_small_deflection_valid)


class EnvelopeJsonTests(unittest.TestCase):
    """`python -m metron --envelope` is the same payload as `envelope_dict`."""

    def setUp(self):
        self.case = load_case_file(ROOT / "cases" / "support_arm_reference.json")
        self.payload = envelope_dict(self.case)

    def run_metron(self, *args):
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
        return subprocess.run(
            [sys.executable, "-m", "metron", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    def test_payload_declares_schema_mode_and_policy(self):
        self.assertEqual(self.payload["schema_version"], ENVELOPE_SCHEMA_VERSION)
        self.assertEqual(ENVELOPE_SCHEMA_VERSION, "1.0")
        self.assertEqual(self.payload["mode"], "load_envelope")
        self.assertIn("catalog IDs", self.payload["input_policy"])
        self.assertEqual(self.payload["case_id"], "support-arm-reference")

    def test_payload_carries_one_limit_and_diagnostic_per_pair(self):
        limits = self.payload["limits"]
        self.assertEqual(len(limits), 3)
        for entry in limits:
            self.assertEqual(
                set(entry),
                {
                    "material_id",
                    "thickness_mm",
                    "mass_g",
                    "deflection_limit_n",
                    "yield_limit_n",
                    "governing_limit_n",
                    "governing_limit_n_display",
                    "governing_constraint",
                    "load_reserve_ratio",
                    "load_reserve_ratio_display",
                    "load_reserve_passes",
                    "passes",
                    "evidence_status",
                    "failed_constraints",
                    "diagnostics",
                },
            )
            self.assertEqual(
                set(entry["diagnostics"]),
                {
                    "slenderness_ratio",
                    "slender_beam_applicable",
                    "deflection_to_length_ratio",
                    "yield_limit_small_deflection_valid",
                    "max_tip_load_yield_n",
                    "self_weight_n",
                    "self_weight_tip_deflection_mm",
                },
            )
            self.assertEqual(
                float(entry["governing_limit_n_display"]),
                float(format(entry["governing_limit_n"], ".6g")),
            )
            self.assertAlmostEqual(
                entry["governing_limit_n"],
                min(entry["deflection_limit_n"], entry["yield_limit_n"]),
            )

    def test_summary_counts_every_evaluated_pair(self):
        summary = self.payload["summary"]
        self.assertEqual(summary["evaluated_count"], len(self.payload["limits"]))
        self.assertEqual(
            sum(summary["governing_constraint_counts"].values()),
            summary["evaluated_count"],
        )
        self.assertLessEqual(summary["passing_pair_count"], summary["evaluated_count"])
        self.assertLessEqual(
            summary["min_load_reserve_ratio"], summary["max_load_reserve_ratio"]
        )

    def test_cli_envelope_matches_the_builder(self):
        result = self.run_metron("--envelope", "cases/support_arm_reference.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), self.payload)

    def test_cli_envelope_rejects_catalog_cases_with_exit_2(self):
        result = self.run_metron(
            "--envelope", "cases/support_arm_withheld_10mm.json"
        )
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("limits", result.stdout)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "invalid_input")
        self.assertEqual(
            [issue["code"] for issue in payload["errors"]],
            ["catalog_required"],
        )
        self.assertIn("catalog", payload["errors"][0]["message"])

    def test_cli_envelope_accepts_a_supplied_catalog(self):
        result = self.run_metron(
            "--envelope",
            "cases/support_arm_withheld_10mm.json",
            "--catalog",
            "metron/data/materials_catalog.json",
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["case_id"], "support-arm-withheld-10mm")
        self.assertEqual(payload["summary"]["passing_pair_count"], 0)
        self.assertEqual(payload["summary"]["withheld_pair_count"], 1)
        limit, = payload["limits"]
        self.assertEqual(limit["governing_constraint"], "lacks_applicable_evidence")
        self.assertIsNone(limit["yield_limit_n"])


class CatalogEnvelopeTests(unittest.TestCase):
    """Catalog-backed cases evaluate against the supplied catalog."""

    def setUp(self):
        self.extrusion = load_case_file(ROOT / "cases" / "support_arm_synthetic_extrusion.json")
        self.sheet = load_case_file(ROOT / "cases" / "support_arm_synthetic_sheet.json")
        self.withheld = load_case_file(ROOT / "cases" / "support_arm_withheld_10mm.json")

    def run_metron(self, *args):
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
        return subprocess.run(
            [sys.executable, "-m", "metron", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    def test_extrusion_envelope_passes_for_its_feasible_pairs(self):
        payload = envelope_dict(self.extrusion, CATALOG)
        rows = payload["limits"]
        self.assertEqual([row["thickness_mm"] for row in rows], [3.0, 4.0, 5.0])
        self.assertEqual([row["passes"] for row in rows], [False, True, True])
        self.assertEqual({row["evidence_status"] for row in rows}, {"catalog"})
        self.assertEqual(rows[0]["failed_constraints"], ["tip_deflection"])
        self.assertEqual(rows[1]["failed_constraints"], [])
        self.assertEqual(payload["summary"]["passing_pair_count"], 2)
        self.assertEqual(payload["summary"]["withheld_pair_count"], 0)
        result = self.run_metron(
            "--envelope",
            "cases/support_arm_synthetic_extrusion.json",
            "--catalog",
            "metron/data/materials_catalog.json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), payload)

    def test_sheet_envelope_withholds_the_out_of_band_pair(self):
        payload = envelope_dict(self.sheet, CATALOG)
        rows = payload["limits"]
        self.assertEqual(
            [row["thickness_mm"] for row in rows], [2.54, 3.175, 4.7625, 6.35]
        )
        self.assertEqual([row["passes"] for row in rows], [False, False, True, False])
        withheld = rows[3]
        self.assertEqual(withheld["governing_constraint"], "lacks_applicable_evidence")
        self.assertIsNone(withheld["yield_limit_n"])
        self.assertIsNone(withheld["governing_limit_n"])
        self.assertIsNone(withheld["governing_limit_n_display"])
        self.assertIsNone(withheld["load_reserve_ratio"])
        self.assertIsNone(withheld["load_reserve_ratio_display"])
        self.assertEqual(withheld["evidence_status"], "withheld")
        self.assertEqual(withheld["failed_constraints"], ["lacks_applicable_evidence"])
        self.assertTrue(withheld["diagnostics"]["yield_limit_small_deflection_valid"])
        self.assertAlmostEqual(withheld["deflection_limit_n"], 44.80837812499999)
        summary = payload["summary"]
        self.assertEqual(summary["passing_pair_count"], 1)
        self.assertEqual(summary["withheld_pair_count"], 1)
        self.assertEqual(summary["governing_constraint_counts"]["lacks_applicable_evidence"], 1)
        self.assertEqual(
            summary["min_load_reserve_ratio"], min(row["load_reserve_ratio"] for row in rows[:3])
        )
        result = self.run_metron(
            "--envelope",
            "cases/support_arm_synthetic_sheet.json",
            "--catalog",
            "metron/data/materials_catalog.json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), payload)

    def test_withheld_envelope_is_null_and_never_passes(self):
        payload = envelope_dict(self.withheld, CATALOG)
        row, = payload["limits"]
        self.assertEqual(row["material_id"], "SYN-AL-A")
        self.assertEqual(row["thickness_mm"], 10.0)
        self.assertAlmostEqual(row["deflection_limit_n"], 700.0)
        self.assertAlmostEqual(row["mass_g"], 54.0)
        for key in (
            "yield_limit_n",
            "governing_limit_n",
            "governing_limit_n_display",
            "load_reserve_ratio",
            "load_reserve_ratio_display",
        ):
            self.assertIsNone(row[key])
        self.assertEqual(row["governing_constraint"], "lacks_applicable_evidence")
        self.assertIs(row["passes"], False)
        self.assertIs(row["load_reserve_passes"], False)
        self.assertEqual(row["evidence_status"], "withheld")
        self.assertEqual(row["failed_constraints"], ["lacks_applicable_evidence"])
        self.assertTrue(row["diagnostics"]["yield_limit_small_deflection_valid"])
        summary = payload["summary"]
        self.assertEqual(summary["evaluated_count"], 1)
        self.assertEqual(summary["passing_pair_count"], 0)
        self.assertEqual(summary["withheld_pair_count"], 1)
        self.assertEqual(summary["governing_constraint_counts"]["lacks_applicable_evidence"], 1)
        self.assertIsNone(summary["min_load_reserve_ratio"])
        self.assertIsNone(summary["max_load_reserve_ratio"])
        result = self.run_metron(
            "--envelope",
            "cases/support_arm_withheld_10mm.json",
            "--catalog",
            "metron/data/materials_catalog.json",
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout), payload)

    def test_catalog_backed_envelope_requires_the_catalog(self):
        result = self.run_metron("--envelope", "cases/support_arm_synthetic_sheet.json")
        self.assertEqual(result.returncode, 2)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "invalid_input")
        self.assertEqual(payload["errors"][0]["code"], "catalog_required")
        self.assertEqual(payload["errors"][0]["path"], "$.catalog")
