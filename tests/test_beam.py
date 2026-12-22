"""Independent checks of the closed-form beam equations."""

from __future__ import annotations

import unittest

from metron.beam import (
    MAX_SMALL_DEFLECTION_RATIO,
    MIN_SLENDERNESS_RATIO,
    STANDARD_GRAVITY_M_S2,
    beam_mass,
    deflection_to_length_ratio,
    equivalent_tip_load_for_self_weight,
    is_slender_beam,
    is_small_deflection,
    max_tip_load_for_yield,
    maximum_bending_stress,
    second_moment_of_area,
    self_weight_force,
    self_weight_tip_deflection,
    slenderness_ratio,
    tip_deflection,
    yield_safety_factor,
)


class ReferenceCalculationTests(unittest.TestCase):
    """Hand-checkable reference values from the milestone brief."""

    def test_reference_second_moment(self) -> None:
        inertia = second_moment_of_area(width_m=0.020, thickness_m=0.004)
        self.assertAlmostEqual(inertia, 1.0666666666666667e-10, places=22)

    def test_reference_stress_is_18_75_mpa(self) -> None:
        stress = maximum_bending_stress(
            force_n=10.0,
            length_m=0.100,
            width_m=0.020,
            thickness_m=0.004,
        )
        self.assertAlmostEqual(stress, 18.75e6, places=6)

    def test_reference_deflection_is_0_446429_mm(self) -> None:
        deflection = tip_deflection(
            force_n=10.0,
            length_m=0.100,
            width_m=0.020,
            thickness_m=0.004,
            elastic_modulus_pa=70.0e9,
        )
        self.assertAlmostEqual(deflection * 1000.0, 0.4464285714285715, places=12)

    def test_reference_mass_is_21_6_g(self) -> None:
        mass = beam_mass(
            density_kg_m3=2700.0,
            width_m=0.020,
            thickness_m=0.004,
            length_m=0.100,
        )
        self.assertAlmostEqual(mass * 1000.0, 21.6, places=12)

    def test_reference_safety_factor_is_8(self) -> None:
        safety = yield_safety_factor(
            yield_strength_pa=150.0e6,
            bending_stress_pa=18.75e6,
        )
        self.assertAlmostEqual(safety, 8.0, places=12)


class ScalingLawTests(unittest.TestCase):
    def test_doubling_force_doubles_stress_and_deflection(self) -> None:
        stress_10n = maximum_bending_stress(10.0, 0.100, 0.020, 0.004)
        stress_20n = maximum_bending_stress(20.0, 0.100, 0.020, 0.004)
        deflection_10n = tip_deflection(10.0, 0.100, 0.020, 0.004, 70.0e9)
        deflection_20n = tip_deflection(20.0, 0.100, 0.020, 0.004, 70.0e9)

        self.assertAlmostEqual(stress_20n / stress_10n, 2.0, places=12)
        self.assertAlmostEqual(deflection_20n / deflection_10n, 2.0, places=12)

    def test_doubling_thickness_reduces_stress_by_four(self) -> None:
        stress_2mm = maximum_bending_stress(10.0, 0.100, 0.020, 0.002)
        stress_4mm = maximum_bending_stress(10.0, 0.100, 0.020, 0.004)

        self.assertAlmostEqual(stress_2mm / stress_4mm, 4.0, places=12)

    def test_doubling_thickness_reduces_deflection_by_eight(self) -> None:
        deflection_2mm = tip_deflection(10.0, 0.100, 0.020, 0.002, 70.0e9)
        deflection_4mm = tip_deflection(10.0, 0.100, 0.020, 0.004, 70.0e9)

        self.assertAlmostEqual(deflection_2mm / deflection_4mm, 8.0, places=12)

    def test_mass_scales_linearly_with_thickness(self) -> None:
        mass_2mm = beam_mass(2700.0, 0.020, 0.002, 0.100)
        mass_4mm = beam_mass(2700.0, 0.020, 0.004, 0.100)

        self.assertAlmostEqual(mass_4mm / mass_2mm, 2.0, places=12)


class FunctionGuardTests(unittest.TestCase):
    def test_non_positive_dimension_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            second_moment_of_area(0.020, 0.0)

    def test_non_finite_property_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            tip_deflection(10.0, 0.100, 0.020, 0.004, float("inf"))


class DiagnosticsTests(unittest.TestCase):
    """Model-validity helpers. They describe the model; they never gate it."""

    def test_slenderness_ratio_is_span_over_thickness(self) -> None:
        self.assertAlmostEqual(slenderness_ratio(0.100, 0.004), 25.0)
        self.assertEqual(MIN_SLENDERNESS_RATIO, 10.0)

    def test_slenderness_boundary_passes_on_equality(self) -> None:
        self.assertTrue(is_slender_beam(10.0, 1.0))
        self.assertFalse(is_slender_beam(9.99, 1.0))

    def test_slenderness_threshold_can_be_overridden(self) -> None:
        self.assertFalse(is_slender_beam(10.0, 1.0, min_ratio=10.5))
        self.assertTrue(is_slender_beam(10.0, 1.0, min_ratio=9.5))

    def test_deflection_ratio_is_deflection_over_span(self) -> None:
        self.assertAlmostEqual(deflection_to_length_ratio(0.0005, 0.100), 0.005)

    def test_deflection_boundary_passes_on_equality(self) -> None:
        self.assertEqual(MAX_SMALL_DEFLECTION_RATIO, 0.05)
        self.assertTrue(is_small_deflection(0.05, 1.0))
        self.assertFalse(is_small_deflection(0.0501, 1.0))

    def test_self_weight_force_is_mass_times_gravity(self) -> None:
        self.assertAlmostEqual(
            self_weight_force(0.0216), 0.0216 * STANDARD_GRAVITY_M_S2
        )
        self.assertAlmostEqual(STANDARD_GRAVITY_M_S2, 9.80665)

    def test_self_weight_uses_custom_gravity(self) -> None:
        self.assertAlmostEqual(self_weight_force(2.0, gravity_m_s2=10.0), 20.0)

    def test_equivalent_tip_load_is_three_eighths_of_the_weight(self) -> None:
        weight = self_weight_force(0.0216)
        self.assertAlmostEqual(equivalent_tip_load_for_self_weight(0.0216), 0.375 * weight)

    def test_uniform_self_weight_deflects_like_three_eighths_tip_load(self) -> None:
        mass, length, width, thickness, modulus = 0.0216, 0.100, 0.020, 0.004, 70e9
        distributed = self_weight_tip_deflection(mass, length, width, thickness, modulus)
        equivalent = tip_deflection(
            0.375 * self_weight_force(mass), length, width, thickness, modulus
        )
        self.assertAlmostEqual(distributed, equivalent, places=15)

    def test_uniform_self_weight_is_eight_thirds_of_the_tip_load_case(self) -> None:
        inertia = second_moment_of_area(width_m=0.020, thickness_m=0.004)
        weight = self_weight_force(0.0216)
        self.assertAlmostEqual(
            self_weight_tip_deflection(0.0216, 0.100, 0.020, 0.004, 70e9),
            weight * 0.100**3 / (8 * 70e9 * inertia),
            places=15,
        )

    def test_zero_mass_is_rejected_as_non_positive(self) -> None:
        with self.assertRaises(ValueError):
            self_weight_force(0.0)
        with self.assertRaises(ValueError):
            self_weight_tip_deflection(0.0, 0.1, 0.02, 0.004, 70e9)

    def test_max_tip_load_for_yield_leaves_exactly_the_minimum_safety(self) -> None:
        load = max_tip_load_for_yield(150e6, 2.0, 0.100, 0.020, 0.004)
        stress = maximum_bending_stress(load, 0.100, 0.020, 0.004)
        self.assertAlmostEqual(yield_safety_factor(150e6, stress), 2.0)
        self.assertAlmostEqual(load, 40.0, places=9)

    def test_max_tip_load_scales_linearly_with_strength(self) -> None:
        single = max_tip_load_for_yield(150e6, 2.0, 0.100, 0.020, 0.004)
        double = max_tip_load_for_yield(300e6, 2.0, 0.100, 0.020, 0.004)
        self.assertAlmostEqual(double, 2 * single)

    def test_diagnostics_reject_non_positive_inputs(self) -> None:
        for call in (
            lambda: slenderness_ratio(0.0, 0.004),
            lambda: slenderness_ratio(0.100, 0.0),
            lambda: deflection_to_length_ratio(-1e-3, 0.100),
            lambda: self_weight_force(0.0),
            lambda: self_weight_force(0.001, gravity_m_s2=0.0),
            lambda: is_slender_beam(0.100, 0.004, min_ratio=0.0),
            lambda: is_small_deflection(1e-3, 1.0, max_ratio=0.0),
            lambda: max_tip_load_for_yield(150e6, 0.0, 0.100, 0.020, 0.004),
        ):
            with self.subTest(call=call):
                with self.assertRaises(ValueError):
                    call()


if __name__ == "__main__":
    unittest.main()
