"""JSON contract and display-value tests."""

from __future__ import annotations

import unittest
from dataclasses import replace
from pathlib import Path

from metron.case import Constraints, load_case_file
from metron.report import report_dict
from metron.solver import evaluate_case

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_CASE = ROOT / "cases" / "support_arm_reference.json"


class ReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.evaluation = evaluate_case(load_case_file(REFERENCE_CASE))
        self.report = report_dict(self.evaluation)

    def test_contract_contains_inputs_units_and_candidate_reasons(self) -> None:
        for key in (
            "schema_version",
            "status",
            "case_id",
            "assumptions",
            "units",
            "inputs",
            "materials",
            "candidates",
            "selection",
        ):
            self.assertIn(key, self.report)

        self.assertEqual(self.report["status"], "feasible")
        self.assertEqual(self.report["materials"][0]["id"], "SYN-AL-01")
        self.assertIn("load_convention", self.report["assumptions"])
        self.assertEqual(
            self.report["units"]["case_file"]["elastic_modulus_gpa"], "gigapascal"
        )

    def test_candidate_rejection_is_structured_and_display_is_rounded(self) -> None:
        three_mm = next(
            candidate
            for candidate in self.report["candidates"]
            if candidate["thickness_m"] == 0.003
        )
        self.assertFalse(three_mm["meets_all_constraints"])
        self.assertEqual(
            [reason["code"] for reason in three_mm["rejection_reasons"]],
            ["tip_deflection_exceeds_limit"],
        )
        self.assertEqual(three_mm["max_bending_stress_pa"], 33333333.333333336)
        self.assertEqual(three_mm["max_bending_stress_mpa_display"], "33.3333")
        self.assertEqual(three_mm["tip_deflection_mm_display"], "1.0582")

    def test_selection_uses_unrounded_mass_and_reports_display(self) -> None:
        selected = self.report["selection"]["selected"]
        self.assertIsNotNone(selected)
        assert selected is not None
        self.assertEqual(selected["material_id"], "SYN-AL-01")
        self.assertEqual(selected["thickness_m"], 0.004)
        self.assertEqual(selected["mass_kg"], 0.0216)
        self.assertEqual(selected["mass_g_display"], "21.6")
        self.assertEqual(self.report["selection"]["feasible_count"], 2)

    def test_no_feasible_report_identifies_failed_constraints(self) -> None:
        case = replace(
            self.evaluation.case,
            constraints=Constraints(
                max_tip_deflection_m=0.0001,
                min_yield_safety_factor=20.0,
            ),
        )
        report = report_dict(evaluate_case(case))
        self.assertEqual(report["status"], "no_feasible_candidate")
        self.assertIsNone(report["selection"]["selected"])
        self.assertEqual(
            report["selection"]["failed_constraints"],
            ["tip_deflection", "yield_safety"],
        )
        self.assertEqual(report["selection"]["failure_counts"]["either_constraint"], 3)
        self.assertIsNotNone(report["selection"]["reason"])


class DiagnosticsReportTests(unittest.TestCase):
    """The diagnostics block is additive: same schema, same selection."""

    def setUp(self) -> None:
        self.report = report_dict(evaluate_case(load_case_file(REFERENCE_CASE)))

    def candidate(self, thickness_m: float) -> dict:
        return next(
            entry
            for entry in self.report["candidates"]
            if entry["thickness_m"] == thickness_m
        )

    def test_every_candidate_carries_a_diagnostics_block(self) -> None:
        self.assertEqual(len(self.report["candidates"]), 3)
        for entry in self.report["candidates"]:
            self.assertEqual(
                set(entry["diagnostics"]),
                {
                    "slenderness_ratio",
                    "slender_beam_applicable",
                    "deflection_to_length_ratio",
                    "yield_limit_small_deflection_valid",
                    "max_tip_load_yield_n",
                    "self_weight_n",
                    "self_weight_tip_deflection_m",
                    "self_weight_tip_deflection_mm_display",
                },
            )

    def test_reference_4mm_diagnostics_read_from_the_geometry(self) -> None:
        diagnostics = self.candidate(0.004)["diagnostics"]
        self.assertAlmostEqual(diagnostics["slenderness_ratio"], 25.0)
        self.assertTrue(diagnostics["slender_beam_applicable"])
        self.assertAlmostEqual(
            diagnostics["deflection_to_length_ratio"],
            0.446428571 / 100,
            delta=1e-9,
        )
        self.assertTrue(diagnostics["yield_limit_small_deflection_valid"])
        self.assertAlmostEqual(diagnostics["max_tip_load_yield_n"], 40.0)
        self.assertAlmostEqual(diagnostics["self_weight_n"], 0.0216 * 9.80665)
        self.assertAlmostEqual(
            diagnostics["self_weight_tip_deflection_m"], 3.54615e-06, places=9
        )
        self.assertEqual(diagnostics["self_weight_tip_deflection_mm_display"], "0.00354615")

    def test_thinner_stock_is_more_slender_but_still_euler_bernoulli(self) -> None:
        diagnostics = self.candidate(0.003)["diagnostics"]
        self.assertAlmostEqual(diagnostics["slenderness_ratio"], 100 / 3, places=9)
        self.assertTrue(diagnostics["slender_beam_applicable"])
        diagnostics = self.candidate(0.004)["diagnostics"]
        self.assertAlmostEqual(diagnostics["slenderness_ratio"], 25.0)
        self.assertTrue(diagnostics["slender_beam_applicable"])

    def test_schema_version_and_selection_are_unchanged(self) -> None:
        self.assertEqual(self.report["schema_version"], "1.0")
        self.assertEqual(self.report["status"], "feasible")
        self.assertEqual(
            set(self.report["selection"]),
            {
                "selected",
                "rule",
                "evaluated_count",
                "feasible_count",
                "failure_counts",
                "failed_constraints",
                "reason",
            },
        )
        self.assertEqual(self.report["selection"]["selected"]["thickness_m"], 0.004)

    def test_diagnostics_units_and_assumptions_are_documented(self) -> None:
        raw_units = self.report["units"]["raw_output"]
        self.assertEqual(raw_units["slenderness_ratio"], "dimensionless")
        self.assertEqual(raw_units["deflection_to_length_ratio"], "dimensionless")
        self.assertEqual(raw_units["max_tip_load_yield_n"], "newton")
        self.assertEqual(raw_units["self_weight_n"], "newton")
        self.assertEqual(raw_units["self_weight_tip_deflection_m"], "metre")
        self.assertIn("L/t", self.report["assumptions"]["diagnostics"])
        self.assertIn("0.05", self.report["assumptions"]["diagnostics"])
        self.assertIn("9.80665", self.report["assumptions"]["self_weight"])

    def test_diagnostics_never_flip_a_rejected_candidate(self) -> None:
        rejected = self.candidate(0.003)
        self.assertFalse(rejected["meets_all_constraints"])
        self.assertIsNotNone(rejected["rejection_reasons"])
        self.assertTrue(rejected["diagnostics"]["slender_beam_applicable"])


if __name__ == "__main__":
    unittest.main()
