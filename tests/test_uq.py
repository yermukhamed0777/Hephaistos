"""Regression values from the six synthetic Hephaistos cantilever studies."""
import json
import math
import random
import unittest
from dataclasses import replace
from pathlib import Path

from hephaistos import Metron
from hephaistos.uq import Variation, designs, select_stock, sobol, thickness_trials

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "cases"
JOINT = Variation(thickness=.05, modulus=.05, load=.10)


class TestUncertainty(unittest.TestCase):
    def setUp(self):
        self.model = Metron.from_file(CASES / "support_arm_material_choice.json")
        self.al, self.ld = [d for d in designs(self.model) if
                            (d.material_id, d.thickness_mm) in
                            {("SYN-AL-01", 4), ("SYN-LD-02", 5)}]

    def test_deterministic_parity(self):
        before = self.model.report()
        d = select_stock(self.model, Variation(), 1)
        self.assertEqual(d, self.ld)
        self.assertAlmostEqual(d.mass_g, 18)
        self.assertEqual(self.model.report(), before)
        for item, candidate in zip(designs(self.model), self.model.evaluate().candidates):
            self.assertEqual(item.reliability(Variation()), candidate.meets_all_constraints)

    def test_uq1_reference_and_material_choice(self):
        ref = Metron.from_file(CASES / "support_arm_reference.json")
        for model, expected in [(ref, self.al), (self.model, self.ld)]:
            self.assertEqual(thickness_trials(model, .02, trials=200, seed=1), {expected: 200})
        self.assertAlmostEqual(self.al.deflection_mm / .98**3, .474323, places=6)

    def test_uq2_sweep(self):
        for width, p in [(.03, 0), (.04, .03660491), (.10, .314641964)]:
            self.assertAlmostEqual(1-self.al.reliability(Variation(thickness=width)), p)
        self.assertAlmostEqual(1-self.ld.reliability(Variation(thickness=.10)), .141588834)
        counts = thickness_trials(self.model, .10, trials=100000, seed=20261212)
        self.assertEqual((counts[self.ld], counts[self.al]), (85832, 9665))
        self.assertEqual(sum(counts.values()), 100000)

    def test_uq3_one_input(self):
        self.assertAlmostEqual(1-self.al.reliability(Variation(thickness=.05)), .129283928)
        for v in (Variation(load=.1), Variation(modulus=.05)):
            self.assertEqual(self.al.reliability(v), 1)
            self.assertEqual(self.ld.reliability(v), 1)
        self.assertAlmostEqual(self.al.reliability(Variation(load=.20)), .80)

    def test_uq4_combined_and_reproducible(self):
        state = random.getstate()
        for d, p in [(self.al, .16367612766), (self.ld, .01284341961)]:
            self.assertAlmostEqual(1-d.reliability(JOINT), p, places=9)
            result = d.simulate(JOINT, trials=10000, seed=4272026)
            self.assertEqual(result, d.simulate(JOINT, trials=10000, seed=4272026))
            self.assertLess(abs(result.failure_probability-p), 5*math.sqrt(p*(1-p)/10000))
            self.assertEqual(result.yield_failures, 0)
            self.assertLess(result.p025_mm, result.mean_mm)
            self.assertLess(result.mean_mm, result.p975_mm)
            self.assertLess(result.wilson95[0], result.failure_probability)
            self.assertGreater(result.wilson95[1], result.failure_probability)
        self.assertEqual(random.getstate(), state)

    def test_uq5_sobol(self):
        for name, first, total in [
            ("thickness", .64150361094, .64417939969),
            ("modulus", .07123062281, .07200550160),
            ("load", .28435254209, .28673010840),
        ]:
            index = sobol(JOINT)[name]
            self.assertAlmostEqual(index.first, first, places=10)
            self.assertAlmostEqual(index.total, total, places=10)
        self.assertEqual(sobol(Variation(load=.2))["load"].first, 1)
        with self.assertRaises(ValueError):
            sobol(Variation())

    def test_uq6_size_and_stock(self):
        for target, al, ld in [
            (.90, 4.04239925, 4.87137864),
            (.95, 4.08816715, 4.92653221),
            (.99, 4.15768350, 5.01030437),
            (.999, 4.21081594, 5.07433273),
            (.9999, 4.23574963, 5.10437960),
        ]:
            for d, thickness in [(self.al, al), (self.ld, ld)]:
                optimum = d.minimum_size(JOINT, target)
                self.assertAlmostEqual(optimum.thickness_mm, thickness, places=7)
                self.assertAlmostEqual(optimum.mass_g, d.mass_g*thickness/d.thickness_mm)
                self.assertGreaterEqual(optimum.reliability(JOINT), target)
            winner = select_stock(self.model, JOINT, target)
            self.assertAlmostEqual(winner.mass_g, 18 if target <= .95 else 27)
        robust = self.ld.minimum_size(JOINT, 1)
        self.assertEqual(robust.reliability(JOINT), 1)
        self.assertAlmostEqual(robust.thickness_mm, 5*(.540204571788/.5)**(1/3))

    def test_yield_governs_and_no_stock_passes(self):
        doc = json.loads((CASES / "support_arm_reference.json").read_bytes())
        doc["constraints"]["max_tip_deflection_mm"] = 10
        doc["materials"][0]["yield_strength_mpa"] = 37.5
        doc["stock_thicknesses_mm"] = [4]
        model = Metron.from_dict(doc)
        d, = designs(model)
        self.assertAlmostEqual(d.reliability(Variation(load=.1)), .5)
        self.assertAlmostEqual(d.minimum_size(Variation(load=.1), .95).thickness_mm,
                               4 * math.sqrt(1.09))
        self.assertIsNone(select_stock(model, JOINT, .99))
        doc["materials"][0]["yield_strength_mpa"] = 10
        self.assertEqual(thickness_trials(Metron.from_dict(doc), .05, trials=50, seed=5),
                         {None: 50})

    def test_equality_at_load_quantile_is_feasible(self):
        doc = json.loads((CASES / "support_arm_reference.json").read_bytes())
        doc["stock_thicknesses_mm"] = [4]
        for capacity, width, target in [(1, .10, .5), (1.045, .05, .95)]:
            doc["materials"][0]["yield_strength_mpa"] = 37.5 * capacity
            model = Metron.from_dict(doc)
            design, = designs(model)
            v = Variation(load=width)
            self.assertEqual(select_stock(model, v, target), design)
            self.assertIsNone(select_stock(model, v, target + 1e-8))
            self.assertEqual(design.reliability(v), target)
            if target == .5:
                self.assertEqual(design.reliability(Variation(load=1e-8)), .5)

    def test_zero_probability_cannot_meet_a_positive_target(self):
        doc = json.loads((CASES / "support_arm_reference.json").read_bytes())
        doc["stock_thicknesses_mm"] = [4]
        doc["materials"][0]["yield_strength_mpa"] = 18.75
        model = Metron.from_dict(doc)
        v = Variation(load=.5)
        self.assertEqual(designs(model)[0].reliability(v), 0)
        self.assertIsNone(select_stock(model, v, 1e-18))

    def test_wilson_endpoints(self):
        for d in designs(self.model):
            result = d.simulate(Variation(), trials=10, seed=0)
            if result.failures == 0:
                self.assertEqual(result.wilson95[0], 0)
            else:
                self.assertEqual(result.wilson95[1], 1)

    def test_shared_load_and_mixed_limits(self):
        d = replace(self.al, stiffness_margin=1, yield_margin=1)
        self.assertAlmostEqual(d.reliability(Variation(load=.1, modulus=.1)), .375)
        for v in [Variation(load=.1), Variation(thickness=.1, modulus=.2), JOINT]:
            mc = d.simulate(v, trials=20000, seed=772)
            self.assertAlmostEqual(d.reliability(v), 1-mc.failure_probability, delta=.012)
            self.assertLess(mc.failures, mc.deflection_failures + mc.yield_failures)

    def test_catalog_never_falls_back_to_inline(self):
        for case in ["withheld_10mm", "synthetic_extrusion"]:
            model = Metron.from_file(CASES / f"support_arm_{case}.json",
                                     catalog=ROOT / "metron/data/materials_catalog.json")
            with self.assertRaisesRegex(ValueError, "catalog"):
                designs(model)

    def test_optional_import_and_worked_example(self):
        import subprocess
        import sys

        probe = (
            "import sys, hephaistos; "
            "assert 'hephaistos.uq' not in sys.modules; "
            "import hephaistos.uq; "
            "assert 'numpy' not in sys.modules and 'scipy' not in sys.modules"
        )
        subprocess.run([sys.executable, "-S", "-c", probe], cwd=ROOT, check=True)
        # Execute the same example against the checkout, including in the sdist.
        output = subprocess.check_output(
            [sys.executable, "-B", "-m", "docs.examples.uq_study"], cwd=ROOT, text=True
        )
        self.assertIn("SYN-LD-02  5.010304 mm", output)
        self.assertEqual(output.count("Stock: SYN-LD-02  5 mm  18 g"), 2)
        self.assertEqual(output.count("Stock: SYN-AL-01  5 mm  27 g"), 3)

    def test_invalid_inputs(self):
        for value in [-.1, 1, True, math.inf, math.nan, "5%"]:
            with self.assertRaises(ValueError):
                Variation(modulus=value)
        for value in [0, 99, True, math.nan]:
            with self.assertRaises(ValueError):
                self.al.minimum_size(JOINT, value)
        for n, seed in [(1, 0), (1.5, 1), (10, None)]:
            with self.assertRaises(ValueError):
                self.ld.simulate(JOINT, trials=n, seed=seed)
