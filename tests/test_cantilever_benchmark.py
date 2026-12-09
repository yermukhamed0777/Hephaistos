"""Regression checks for the recorded cantilever stiffness benchmarks.

These checks use deflection only. Yield strength does not enter either the
closed-form prediction or the synthetic comparison.
"""

from __future__ import annotations

import csv
import math
import unittest
from pathlib import Path

from metron.beam import tip_deflection

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "benchmarks" / "cantilever"

# Invented data; see benchmarks/cantilever/synthetic-comparison.md.
LOADS_N = (1.0, 2.0, 3.0, 4.0, 5.0)
INDICATOR_MM = (3.37, 4.18, 5.07, 5.90, 6.77)
BASELINE_MM = 2.50
SPAN_M = 0.200
WIDTH_M = 0.020
THICKNESS_M = 0.003
MODULUS_PA = 70e9
SYNTHETIC_PREDICTION_MM = (0.847, 1.693, 2.540, 3.386, 4.233)
SYNTHETIC_RESIDUAL_MM = (0.023, -0.013, 0.030, 0.014, 0.037)


class SyntheticCantileverTests(unittest.TestCase):
    def test_predictions_agree_with_independent_closed_form(self) -> None:
        for load, expected_mm in zip(LOADS_N, SYNTHETIC_PREDICTION_MM):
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
        for residual, expected in zip(residuals_mm, SYNTHETIC_RESIDUAL_MM):
            self.assertAlmostEqual(residual, expected, places=3)

        rmse_mm = math.sqrt(sum(value**2 for value in residuals_mm) / len(residuals_mm))
        self.assertAlmostEqual(rmse_mm, 0.0254, delta=0.001)
        measured_slope = sum(
            load * value for load, value in zip(LOADS_N, measured_mm)
        ) / sum(load**2 for load in LOADS_N)
        predicted_slope = predicted_mm[-1] / LOADS_N[-1]
        self.assertAlmostEqual(measured_slope, 0.85255, delta=0.001)
        self.assertAlmostEqual(predicted_slope, 0.84656, delta=0.001)
        self.assertAlmostEqual(100 * (measured_slope / predicted_slope - 1), 0.707, delta=0.01)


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
