"""Regression checks for the recorded cantilever stiffness benchmarks.

These checks use deflection only. Yield strength does not enter either the
closed-form prediction or the measured comparison.
"""

from __future__ import annotations

import csv
import math
import unittest
from pathlib import Path

from metron.beam import tip_deflection

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "benchmarks" / "cantilever"

LOADS_N = (0.98, 1.96, 2.94, 3.92, 4.90)
INDICATOR_MM = (4.34, 5.14, 6.02, 6.92, 7.69)
BASELINE_MM = 3.48
SPAN_M = 0.200
WIDTH_M = 0.01899
THICKNESS_M = 0.00308
MODULUS_PA = 69e9
PUBLISHED_PREDICTION_MM = (0.819, 1.638, 2.457, 3.276, 4.096)
PUBLISHED_RESIDUAL_MM = (0.041, 0.022, 0.083, 0.164, 0.114)


class PublishedCantileverTests(unittest.TestCase):
    def test_predictions_agree_with_independent_closed_form(self) -> None:
        for load, expected_mm in zip(LOADS_N, PUBLISHED_PREDICTION_MM):
            hand_mm = (
                1000 * 4 * load * SPAN_M**3
                / (MODULUS_PA * WIDTH_M * THICKNESS_M**3)
            )
            metron_mm = 1000 * tip_deflection(
                load, SPAN_M, WIDTH_M, THICKNESS_M, MODULUS_PA
            )
            self.assertAlmostEqual(hand_mm, metron_mm, places=12)
            self.assertAlmostEqual(metron_mm, expected_mm, places=3)

    def test_measured_slope_and_residuals_match_the_record(self) -> None:
        measured_mm = tuple(reading - BASELINE_MM for reading in INDICATOR_MM)
        predicted_mm = tuple(
            1000 * tip_deflection(load, SPAN_M, WIDTH_M, THICKNESS_M, MODULUS_PA)
            for load in LOADS_N
        )
        residuals_mm = tuple(
            measured - predicted for measured, predicted in zip(measured_mm, predicted_mm)
        )
        for residual, expected in zip(residuals_mm, PUBLISHED_RESIDUAL_MM):
            self.assertAlmostEqual(residual, expected, places=3)

        rmse_mm = math.sqrt(sum(value**2 for value in residuals_mm) / len(residuals_mm))
        self.assertAlmostEqual(rmse_mm, 0.099, places=3)
        measured_slope = sum(
            load * value for load, value in zip(LOADS_N, measured_mm)
        ) / sum(load**2 for load in LOADS_N)
        predicted_slope = predicted_mm[-1] / LOADS_N[-1]
        self.assertAlmostEqual(measured_slope, 0.865, places=3)
        self.assertAlmostEqual(predicted_slope, 0.836, places=3)
        self.assertAlmostEqual(100 * (measured_slope / predicted_slope - 1), 3.46, places=2)


class SolidModelMeshStudyTests(unittest.TestCase):
    def test_recorded_fem_runs_bracket_metron_deflection(self) -> None:
        metron_mm = 1000 * tip_deflection(10.0, 0.100, 0.020, 0.004, 70e9)
        self.assertAlmostEqual(metron_mm, 0.446428571, places=6)
        with (BENCHMARK / "mesh-study.csv").open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 3)
        deflections = []
        for row in rows:
            self.assertAlmostEqual(float(row["support_reaction_z_n"]), 10.0, places=6)
            self.assertAlmostEqual(
                float(row["beam_tip_deflection_mm"]), metron_mm, places=6
            )
            deflection = float(row["tip_deflection_mm"])
            self.assertLess(abs(deflection / metron_mm - 1), 0.03)
            deflections.append(deflection)
        self.assertLess(abs((deflections[-1] - deflections[-2]) / deflections[-1]), 0.005)


if __name__ == "__main__":
    unittest.main()
