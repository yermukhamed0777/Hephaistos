"""Independent checks for the portfolio selection charts and comparison figure."""

from __future__ import annotations

import math
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "docs" / "portfolio" / "selection_charts.py"
CHART_DIR = ROOT / "docs" / "portfolio"

# Cited screening values used by the charts; see docs/portfolio/selection-charts.md.
MATERIALS = {
    "6061-T6": {"E": 68.9e9, "rho": 2700.0, "Sy": 276e6},
    "5052-H32": {"E": 70.3e9, "rho": 2680.0, "Sy": 193e6},
    "A36": {"E": 200e9, "rho": 7850.0, "Sy": 250e6},
}
LENGTH_M = 0.100
WIDTH_M = 0.020
FORCE_N = 10.0
MAX_DEFLECTION_M = 0.00050
MIN_SAFETY_FACTOR = 2.0


def _load_script():
    import importlib.util

    spec = importlib.util.spec_from_file_location("selection_charts", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PortfolioChartCalculationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.charts = _load_script()

    def test_minimum_thicknesses_match_independent_closed_form(self) -> None:
        for material_id, props in MATERIALS.items():
            t_def = (
                4.0 * FORCE_N * LENGTH_M**3 / (props["E"] * WIDTH_M * MAX_DEFLECTION_M)
            ) ** (1.0 / 3.0)
            t_yield = math.sqrt(
                6.0 * FORCE_N * LENGTH_M * MIN_SAFETY_FACTOR / (WIDTH_M * props["Sy"])
            )
            self.assertAlmostEqual(
                self.charts.min_thickness_deflection_m(props["E"]), t_def, places=12
            )
            self.assertAlmostEqual(
                self.charts.min_thickness_yield_m(props["Sy"]), t_yield, places=12
            )
            self.assertGreater(t_def, t_yield, material_id)

    def test_teaching_stock_selection_matches_hand_check(self) -> None:
        expected = {
            "6061-T6": (4.0, 21.6, False),
            "5052-H32": (4.0, 21.44, False),
            "A36": (3.0, 47.1, True),
        }
        summaries = {
            summary["material"]["id"]: summary
            for summary in (self.charts.material_summary(material) for material in self.charts.MATERIALS)
        }
        for material_id, (thickness, mass, three_mm_ok) in expected.items():
            summary = summaries[material_id]
            selected = summary["selected_teaching"]
            self.assertIsNotNone(selected)
            self.assertEqual(selected["thickness_mm"], thickness)
            self.assertAlmostEqual(selected["mass_g"], mass, places=6)
            three_mm = next(row for row in summary["teaching"] if row["thickness_mm"] == 3.0)
            self.assertEqual(three_mm["feasible"], three_mm_ok)
            self.assertEqual(three_mm["governing"], "deflection")

        # 6061-T6 at 4 mm, cited 68.9 GPa and 276 MPa.
        inertia = WIDTH_M * 0.004**3 / 12.0
        deflection_mm = 1000.0 * FORCE_N * LENGTH_M**3 / (3.0 * 68.9e9 * inertia)
        safety = 276e6 / (6.0 * FORCE_N * LENGTH_M / (WIDTH_M * 0.004**2))
        row = next(
            item
            for item in summaries["6061-T6"]["teaching"]
            if item["thickness_mm"] == 4.0
        )
        self.assertAlmostEqual(row["deflection_mm"], deflection_mm, places=9)
        self.assertAlmostEqual(row["safety_factor"], safety, places=9)
        self.assertAlmostEqual(deflection_mm, 0.4536, places=4)

    def test_crossover_thickness_matches_equal_load_limits(self) -> None:
        for material_id, props in MATERIALS.items():
            t_cross = (2.0 * props["Sy"] * LENGTH_M**2) / (
                3.0 * MIN_SAFETY_FACTOR * MAX_DEFLECTION_M * props["E"]
            )
            self.assertAlmostEqual(
                self.charts.crossover_thickness_m(props["E"], props["Sy"]),
                t_cross,
                places=12,
            )
            f_def = self.charts.deflection_load_limit_n(props["E"], t_cross)
            f_yield = self.charts.yield_load_limit_n(props["Sy"], t_cross)
            self.assertAlmostEqual(f_def, f_yield, places=9)
            self.assertGreater(f_def, FORCE_N, material_id)


class PortfolioChartArtifactTests(unittest.TestCase):
    def test_committed_figures_are_labeled_and_omit_a_real_curve(self) -> None:
        mass = (CHART_DIR / "mass-vs-thickness.svg").read_text(encoding="utf-8")
        regions = (CHART_DIR / "governing-regions.svg").read_text(encoding="utf-8")
        comparison = (CHART_DIR / "real-vs-synthetic.svg").read_text(encoding="utf-8")
        for text in (mass, regions, comparison):
            ET.fromstring(text)
        self.assertIn("6061-T6", mass)
        self.assertIn("5052-H32", mass)
        self.assertIn("Mild steel (ASTM A36)", mass)
        self.assertIn("Cited public screening values", mass)
        self.assertIn("deflection governs", regions)
        self.assertIn("yield governs", regions)
        self.assertIn("Synthetic specimen (invented)", comparison)
        self.assertIn("No real curve is plotted.", comparison)
        self.assertIn("Issue #5 readings are not in the repository.", comparison)
        self.assertNotIn("measured Hephaistos", comparison.lower())

    def test_script_reproduces_the_committed_figures(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            output = Path(raw)
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "--output-dir", str(output)],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            for name in (
                "mass-vs-thickness.svg",
                "governing-regions.svg",
                "real-vs-synthetic.svg",
            ):
                generated = (output / name).read_text(encoding="utf-8")
                committed = (CHART_DIR / name).read_text(encoding="utf-8")
                self.assertEqual(generated, committed, name)

    def test_report_states_that_real_measurements_are_missing(self) -> None:
        report = (CHART_DIR / "real-vs-synthetic.md").read_text(encoding="utf-8")
        charts = (CHART_DIR / "selection-charts.md").read_text(encoding="utf-8")
        self.assertIn("cannot be made honestly", report)
        self.assertIn("No real curve is plotted", report)
        self.assertIn("invented", report)
        self.assertIn("ASTM A36", charts)
        self.assertIn("design allowables", charts)
        self.assertNotIn("physical validation complete", report.lower())
