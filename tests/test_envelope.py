"""Independent checks for the teaching envelope and catalog evidence gate."""

import unittest
from dataclasses import replace
from pathlib import Path

from metron.case import load_case_file
from metron.envelope import load_envelope
from metron.solver import evaluate_case

ROOT = Path(__file__).resolve().parents[1]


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
        case = load_case_file(ROOT / "cases" / "support_arm_6061_t6_10mm.json")
        with self.assertRaisesRegex(ValueError, "inline properties"):
            load_envelope(case)

    def test_missing_malformed_or_overlapping_yield_ranges_prevent_selection(self):
        case = load_case_file(ROOT / "cases" / "support_arm_6061_t6_10mm.json")
        source = {
            "property": "yield_strength_mpa",
            "value_mpa": 276,
            "typical_or_minimum": "typical",
            "source_applicability": "Synthetic regression record",
        }
        valid = dict(source, thickness_interval_mm="(0, 10]")
        for records in (
            [dict(source, thickness_interval_mm=None)],
            [dict(source, thickness_interval_mm="0, 25")],
            [dict(source, thickness_interval_mm="(0, inf)")],
            [valid, dict(valid, value_mpa=210)],
        ):
            with self.subTest(records=records):
                catalog = {"materials": [{"id": "AL-6061-T6", "properties": records}]}
                evaluation = evaluate_case(case, catalog=catalog)
                self.assertIsNone(evaluation.selected)
                self.assertIn("lacks_applicable_evidence", evaluation.candidates[0].rejection_codes)
