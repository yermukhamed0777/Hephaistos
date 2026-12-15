"""Independent checks for the teaching envelope and inline-only input policy."""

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
        case = load_case_file(ROOT / "cases" / "support_arm_withheld_10mm.json")
        with self.assertRaisesRegex(ValueError, "inline properties"):
            load_envelope(case)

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
        catalog = load_case_file(ROOT / "cases" / "support_arm_withheld_10mm.json")
        mixed = replace(self.case, materials=self.case.materials + catalog.materials)
        with self.assertRaisesRegex(ValueError, "inline properties"):
            load_envelope(mixed)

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

    def run_cli(self, filename):
        return subprocess.run(
            [sys.executable, "-m", "metron.envelope", str(ROOT / "cases" / filename)],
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
        for filename in ("support_arm_withheld_10mm.json", "missing-file.json"):
            with self.subTest(filename=filename):
                result = self.run_cli(filename)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)
                if filename.startswith("support_arm"):
                    self.assertIn("inline properties", result.stderr)
