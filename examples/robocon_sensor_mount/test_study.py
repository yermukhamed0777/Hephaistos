"""Regression tests for the standalone Robocon sensor-mount study.

Run with the example's virtual environment:

    python -m unittest -v test_study.py

The tests exercise the public downstream API, the generated CSVs/report/plots,
and the independent analytical beam equations. They do not retest the Metron
solver itself.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import math
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

EXAMPLE_DIR = Path(__file__).resolve().parent
STUDY_PY = EXAMPLE_DIR / "study.py"
CASE_JSON = EXAMPLE_DIR / "case.json"

SELECTION_FIELDS = [
    "scenario_load_n",
    "status",
    "material_id",
    "material_name",
    "thickness_mm",
    "nominal_mass_g",
    "predicted_tip_deflection_mm",
    "maximum_bending_stress_mpa",
    "yield_safety_factor",
    "governing_constraint",
    "deflection_utilization",
    "yield_utilization",
    "reliability_of_selected_nominal_design",
    "failure_probability",
    "note",
]

RELIABILITY_FIELDS = [
    "scenario_load_n",
    "reliability_target",
    "status",
    "material_id",
    "material_name",
    "thickness_mm",
    "nominal_mass_g",
    "calculated_reliability",
    "deterministic_mass_g",
    "absolute_mass_increase_g",
    "mass_penalty_percent",
    "note",
]


def _load_study_module():
    spec = importlib.util.spec_from_file_location("robocon_study", STUDY_PY)
    if spec is None or spec.loader is None:
        raise unittest.SkipTest("study.py is not importable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def _csv_rows(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Render computed rows with the same formatting the CSV writer uses."""
    rendered: list[dict[str, str]] = []
    for row in rows:
        item: dict[str, str] = {}
        for key, value in row.items():
            if value is None:
                item[key] = ""
            elif isinstance(value, bool):
                item[key] = "true" if value else "false"
            elif isinstance(value, float):
                item[key] = format(value, ".17g")
            else:
                item[key] = str(value)
        rendered.append(item)
    return rendered


def _row(rows: list[dict[str, str]], **expected: str) -> dict[str, str]:
    matches = [
        row
        for row in rows
        if all(row.get(key) == value for key, value in expected.items())
    ]
    if len(matches) != 1:
        raise AssertionError(f"expected one row for {expected}, found {len(matches)}")
    return matches[0]


def _row_for_load(rows: list[dict[str, str]], load_n: float) -> dict[str, str]:
    return _row(rows, scenario_load_n=f"{load_n:g}")


def run_cli(
    output_dir: Path,
    case_path: Path,
    loads: list[float] | None = None,
    targets: list[float] | None = None,
    timeout: int = 120,
) -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable,
        "-I",
        str(STUDY_PY),
        "--case",
        str(case_path),
        "--output",
        str(output_dir),
    ]
    if loads is not None:
        command.extend(["--loads", *(str(value) for value in loads)])
    if targets is not None:
        command.extend(["--targets", *(str(value) for value in targets)])
    return subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_custom_case(
    root: Path,
    *,
    material_id: str,
    material_name: str,
    material_index: int = 1,
    beam: dict[str, float] | None = None,
    constraints: dict[str, float] | None = None,
    thicknesses: list[float] | None = None,
) -> Path:
    case = json.loads(CASE_JSON.read_text(encoding="utf-8"))
    material = dict(case["materials"][material_index])
    material["id"] = material_id
    material["name"] = material_name
    case["materials"] = [material]
    if beam is not None:
        case["beam"].update(beam)
    if constraints is not None:
        case["constraints"].update(constraints)
    if thicknesses is not None:
        case["stock_thicknesses_mm"] = list(thicknesses)
    path = root / "case.json"
    path.write_text(json.dumps(case, indent=2) + "\n", encoding="utf-8")
    return path


def _beam_check(case: dict[str, Any], load_n: float) -> dict[str, Any] | None:
    """Independent Euler-Bernoulli enumeration: minimum mass that satisfies both limits."""
    beam = case["beam"]
    length_m = float(beam["length_mm"]) / 1000.0
    width_m = float(beam["width_mm"]) / 1000.0
    force = float(load_n)
    max_deflection = float(case["constraints"]["max_tip_deflection_mm"])
    min_safety_factor = float(case["constraints"]["min_yield_safety_factor"])
    best: dict[str, Any] | None = None
    for material in case["materials"]:
        elastic_modulus = float(material["elastic_modulus_gpa"]) * 1e9
        density = float(material["density_kg_m3"])
        yield_strength = float(material["yield_strength_mpa"]) * 1e6
        for thickness_mm in case["stock_thicknesses_mm"]:
            thickness_m = float(thickness_mm) / 1000.0
            inertia = width_m * thickness_m**3 / 12.0
            deflection = force * length_m**3 / (3.0 * elastic_modulus * inertia) * 1000.0
            stress = 6.0 * force * length_m / (width_m * thickness_m**2)
            safety_factor = yield_strength / stress
            if deflection > max_deflection or safety_factor < min_safety_factor:
                continue
            mass_g = density * length_m * width_m * thickness_m * 1000.0
            candidate = {
                "material_id": material["id"],
                "thickness_mm": thickness_mm,
                "mass_g": mass_g,
                "deflection_mm": deflection,
                "stress_mpa": stress / 1e6,
                "safety_factor": safety_factor,
            }
            if best is None or mass_g < best["mass_g"]:
                best = candidate
    return best


class StudyRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.study = _load_study_module()
        cls.case = json.loads(CASE_JSON.read_text(encoding="utf-8"))
        cls.det, cls.rel, cls.screens, cls.fixed = cls.study.analyze_study(
            cls.case,
            [6.0, 10.0, 14.0, 22.0],
            [0.90, 0.95, 0.99, 0.999],
        )
        cls.det = _csv_rows(cls.det)
        cls.rel = _csv_rows(cls.rel)

    def run_study(
        self, output_dir: Path, case_path: Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        command = [
            sys.executable,
            "-I",
            str(STUDY_PY),
            "--case",
            str(case_path or CASE_JSON),
            "--output",
            str(output_dir),
        ]
        return subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
        )



    # 1. Reference case loading -------------------------------------------------
    def test_01_reference_case_loading(self) -> None:
        loaded = self.study.load_case(CASE_JSON)
        self.study.validate_case(loaded)
        self.assertEqual(loaded["case_id"], "robocon-sensor-mount")
        self.assertEqual(loaded["beam"]["length_mm"], 100.0)
        self.assertEqual(loaded["beam"]["width_mm"], 20.0)
        self.assertEqual(loaded["stock_thicknesses_mm"], [3.0, 4.0, 5.0])
        self.assertEqual(
            {item["id"] for item in loaded["materials"]},
            {"SYN-AL-01", "SYN-LD-02"},
        )
        for material in loaded["materials"]:
            self.assertIn("synthetic", material["name"].lower())
            self.assertIn("synthetic", material["provenance"].lower())

    # 2. Independent scenario generation ---------------------------------------
    def test_02_independent_scenario_generation(self) -> None:
        base = json.loads(CASE_JSON.read_text(encoding="utf-8"))
        model_6 = self.study.build_model(base, 6.0)
        model_10 = self.study.build_model(base, 10.0)
        self.assertEqual(model_6.case.beam.tip_force_n, 6.0)
        self.assertEqual(model_10.case.beam.tip_force_n, 10.0)
        self.assertEqual(base["beam"]["tip_force_n"], 10.0)
        self.assertIsNot(model_6, base)
        self.assertIsNot(model_10, base)

    def test_03_original_case_remains_unchanged(self) -> None:
        before = json.dumps(json.loads(CASE_JSON.read_text(encoding="utf-8")), sort_keys=True)
        self.study.analyze_study(
            self.case,
            [6.0, 10.0, 14.0, 22.0],
            [0.90, 0.95, 0.99, 0.999],
        )
        after = json.dumps(json.loads(CASE_JSON.read_text(encoding="utf-8")), sort_keys=True)
        self.assertEqual(before, after)

    # 4-7. Deterministic selection -----------------------------------------
    def _det(self, load_n: float) -> dict[str, str]:
        return _row_for_load(self.det, load_n)

    def test_04_deterministic_6n(self) -> None:
        row = self._det(6.0)
        self.assertEqual(row["status"], "feasible")
        self.assertEqual(row["material_id"], "SYN-LD-02")
        self.assertAlmostEqual(float(row["thickness_mm"]), 4.0, places=9)
        self.assertAlmostEqual(float(row["nominal_mass_g"]), 14.4, places=9)
        self.assertLessEqual(float(row["predicted_tip_deflection_mm"]), 0.50)
        self.assertGreaterEqual(float(row["yield_safety_factor"]), 2.0)

    def test_05_deterministic_10n(self) -> None:
        row = self._det(10.0)
        self.assertEqual(row["status"], "feasible")
        self.assertEqual(row["material_id"], "SYN-LD-02")
        self.assertAlmostEqual(float(row["thickness_mm"]), 5.0, places=9)
        self.assertAlmostEqual(float(row["nominal_mass_g"]), 18.0, places=9)

    def test_06_deterministic_14n(self) -> None:
        row = self._det(14.0)
        self.assertEqual(row["status"], "feasible")
        self.assertEqual(row["material_id"], "SYN-AL-01")
        self.assertAlmostEqual(float(row["thickness_mm"]), 5.0, places=9)
        self.assertAlmostEqual(float(row["nominal_mass_g"]), 27.0, places=9)

    def test_07_deterministic_22n_infeasible(self) -> None:
        row = self._det(22.0)
        self.assertEqual(row["status"], "no_feasible_candidate")
        self.assertEqual(row["material_id"], "")
        self.assertEqual(row["thickness_mm"], "")
        self.assertEqual(row["nominal_mass_g"], "")
        self.assertEqual(row["predicted_tip_deflection_mm"], "")
        self.assertIn("No supplied material", row["note"])

    # 8-9. Reliability selection -----------------------------------------
    def _rel(self, load_n: float, target: float) -> dict[str, str]:
        matches = [
            row
            for row in self.rel
            if float(row["scenario_load_n"]) == load_n
            and float(row["reliability_target"]) == target
        ]
        self.assertEqual(len(matches), 1, (load_n, target))
        return matches[0]

    def test_08_95pct_selections(self) -> None:
        expected = {
            6.0: ("SYN-LD-02", 5.0),
            10.0: ("SYN-LD-02", 5.0),
            14.0: ("SYN-AL-01", 5.0),
            22.0: None,
        }
        for load_n, item in expected.items():
            row = self._rel(load_n, 0.95)
            if item is None:
                self.assertEqual(row["status"], "no_qualifying_stock")
                self.assertEqual(row["nominal_mass_g"], "")
                continue
            material_id, thickness_mm = item
            self.assertEqual(row["status"], "selected")
            self.assertEqual(row["material_id"], material_id)
            self.assertAlmostEqual(float(row["thickness_mm"]), thickness_mm, places=9)

    def test_09_99pct_selections(self) -> None:
        expected = {
            6.0: ("SYN-LD-02", 5.0),
            10.0: ("SYN-AL-01", 5.0),
            14.0: ("SYN-AL-01", 5.0),
            22.0: None,
        }
        for load_n, item in expected.items():
            row = self._rel(load_n, 0.99)
            if item is None:
                self.assertEqual(row["status"], "no_qualifying_stock")
                self.assertEqual(row["nominal_mass_g"], "")
                continue
            material_id, thickness_mm = item
            self.assertEqual(row["status"], "selected")
            self.assertEqual(row["material_id"], material_id)
            self.assertAlmostEqual(float(row["thickness_mm"]), thickness_mm, places=9)

    # 10. 10 N mass penalty -------------------------------------------------
    def test_10_10n_mass_penalty(self) -> None:
        deterministic = self._rel(10.0, 0.99)
        # Deterministic mass is supplied on the reliability row.
        self.assertAlmostEqual(float(deterministic["deterministic_mass_g"]), 18.0, places=9)
        self.assertAlmostEqual(float(deterministic["nominal_mass_g"]), 27.0, places=9)
        self.assertAlmostEqual(float(deterministic["absolute_mass_increase_g"]), 9.0, places=9)
        self.assertAlmostEqual(float(deterministic["mass_penalty_percent"]), 50.0, places=9)

    # 11. Unavailable stock -------------------------------------------------
    def test_11_handling_of_unavailable_stock(self) -> None:
        for target in (0.90, 0.95, 0.99, 0.999):
            row = self._rel(22.0, target)
            self.assertEqual(row["status"], "no_qualifying_stock")
            self.assertEqual(row["material_id"], "")
            self.assertEqual(row["thickness_mm"], "")
            self.assertEqual(row["nominal_mass_g"], "")
            self.assertEqual(row["absolute_mass_increase_g"], "not_applicable")
            self.assertEqual(row["mass_penalty_percent"], "not_applicable")
            self.assertNotEqual(row["note"], "")
            self.assertIn("no supplied stock", row["note"].lower())
            self.assertNotIn("nan", row["note"].lower())

    # 12-13. Independent analytical cross-check ---------------------------------
    def _material(self, material_id: str) -> dict[str, Any]:
        return next(
            item
            for item in self.case["materials"]
            if item["id"] == material_id
        )

    def _analytical(
        self,
        load_n: float,
        material_id: str,
        thickness_mm: float,
    ) -> dict[str, float]:
        material = self._material(material_id)
        length_m = self.case["beam"]["length_mm"] * 1e-3
        width_m = self.case["beam"]["width_mm"] * 1e-3
        thickness_m = thickness_mm * 1e-3
        modulus_pa = material["elastic_modulus_gpa"] * 1e9
        density = material["density_kg_m3"]
        yield_pa = material["yield_strength_mpa"] * 1e6
        second_moment = width_m * thickness_m**3 / 12.0
        deflection_m = load_n * length_m**3 / (3.0 * modulus_pa * second_moment)
        stress_pa = 6.0 * load_n * length_m / (width_m * thickness_m**2)
        safety_factor = yield_pa / stress_pa
        mass_g = density * length_m * width_m * thickness_m * 1000.0
        return {
            "deflection_mm": deflection_m * 1e3,
            "stress_mpa": stress_pa / 1e6,
            "safety_factor": safety_factor,
            "mass_g": mass_g,
        }

    def test_12_analytical_deflection_cross_check(self) -> None:
        # 6 N, 4 mm low-density stock: 0.46875 mm expected from the closed form.
        analytical = self._analytical(6.0, "SYN-LD-02", 4.0)
        row = self._det(6.0)
        self.assertAlmostEqual(
            analytical["deflection_mm"],
            float(row["predicted_tip_deflection_mm"]),
            places=12,
        )
        self.assertAlmostEqual(analytical["deflection_mm"], 0.46875, places=12)

    def test_13_analytical_mass_and_stress_cross_check(self) -> None:
        analytical = self._analytical(10.0, "SYN-LD-02", 5.0)
        row = self._det(10.0)
        self.assertAlmostEqual(analytical["mass_g"], float(row["nominal_mass_g"]), places=9)
        self.assertAlmostEqual(analytical["stress_mpa"], float(row["maximum_bending_stress_mpa"]), places=9)
        self.assertAlmostEqual(analytical["safety_factor"], float(row["yield_safety_factor"]), places=9)
        self.assertAlmostEqual(analytical["mass_g"], 18.0, places=9)
        self.assertAlmostEqual(analytical["stress_mpa"], 12.0, places=9)
        self.assertAlmostEqual(analytical["safety_factor"], 10.0, places=9)

    # 14. Report generation -------------------------------------------------
    def test_14_report_generation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            result = self.run_study(output)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = output / "engineering-report.md"
            self.assertTrue(report.is_file())
            text = report.read_text(encoding="utf-8")
            for heading in (
                "## 1. Engineering question",
                "## 2. Geometry and input requirements",
                "## 3. Synthetic material properties",
                "## 4. Governing equations",
                "## 5. Uncertainty assumptions",
                "## 6. Deterministic selection table",
                "## 7. Reliability-based selection table",
                "## 8. Figures",
                "## 9. Engineering interpretation",
                "## 10. Limitations",
                "## 11. Reproduction instructions",
            ):
                self.assertIn(heading, text)
            self.assertIn("50%", text)
            self.assertIn("no feasible candidate", text.lower())
            self.assertIn("physical validation remains pending", text.lower())
            for figure in ("mass-vs-load.svg", "reliability-vs-load.svg"):
                ET.parse(output / figure)

    # 15. CSV schema and row counts -----------------------------------------
    def test_15_csv_schema_and_row_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            result = self.run_study(output)
            self.assertEqual(result.returncode, 0, result.stderr)
            selection_header, selection_rows = _read_csv(
                output / "selection-summary.csv"
            )
            reliability_header, reliability_rows = _read_csv(
                output / "reliability-summary.csv"
            )
            self.assertEqual(selection_header, SELECTION_FIELDS)
            self.assertEqual(reliability_header, RELIABILITY_FIELDS)
            self.assertEqual(len(selection_rows), 4)
            self.assertEqual(len(reliability_rows), 16)
            self.assertEqual(
                {float(row["scenario_load_n"]) for row in selection_rows},
                {6.0, 10.0, 14.0, 22.0},
            )
            self.assertEqual(
                len({(float(row["scenario_load_n"]), float(row["reliability_target"])) for row in reliability_rows}),
                16,
            )

    # 16. Reproducible numerical output -----------------------------------------
    def test_16_reproducible_numerical_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "first"
            second = Path(tmp) / "second"
            self.assertEqual(self.run_study(first).returncode, 0)
            self.assertEqual(self.run_study(second).returncode, 0)
            for name in (
                "selection-summary.csv",
                "reliability-summary.csv",
                "engineering-report.md",
                "mass-vs-load.svg",
                "reliability-vs-load.svg",
            ):
                self.assertEqual(
                    (first / name).read_bytes(),
                    (second / name).read_bytes(),
                    name,
                )

    # 17. Paths containing spaces -------------------------------------------------
    def test_17_paths_containing_spaces(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "case with spaces"
            root.mkdir()
            case_path = root / "input case.json"
            case_path.write_bytes(CASE_JSON.read_bytes())
            output = root / "output with spaces"
            result = self.run_study(output, case_path=case_path)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((output / "engineering-report.md").is_file())
            self.assertTrue((output / "selection-summary.csv").is_file())
            self.assertTrue((output / "reliability-summary.csv").is_file())
            self.assertTrue((output / "mass-vs-load.svg").is_file())
            self.assertTrue((output / "reliability-vs-load.svg").is_file())

    # 18. Preservation of unrelated output files ---------------------------------
    def test_18_preservation_of_unrelated_output_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            output.mkdir()
            keep = output / "keep-me.txt"
            keep.write_text("do not delete", encoding="utf-8")
            result = self.run_study(output)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(keep.is_file())
            self.assertEqual(keep.read_text(encoding="utf-8"), "do not delete")
            self.assertTrue((output / "selection-summary.csv").is_file())

    # 19. Invalid input must fail cleanly, not silently.
    def test_19_invalid_input_raises_clean_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text('{"beam": {}}', encoding="utf-8")
            with self.assertRaises(self.study.StudyInputError):
                self.study.validate_case(self.study.load_case(bad))


class CustomInputRegressionTests(unittest.TestCase):
    """R22-01 through R22-08 custom-input and precision regressions."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _case(
        self,
        *,
        material_id: str = "SYN-LD-02",
        material_name: str = "Synthetic low-density teaching material 02",
        material_index: int = 1,
        beam: dict[str, float] | None = None,
        constraints: dict[str, float] | None = None,
        thicknesses: list[float] | None = None,
    ) -> Path:
        return _write_custom_case(
            self.root,
            material_id=material_id,
            material_name=material_name,
            material_index=material_index,
            beam=beam,
            constraints=constraints,
            thicknesses=thicknesses,
        )

    def _run(
        self,
        output: Path,
        case: Path,
        loads: list[float],
        targets: list[float],
    ) -> subprocess.CompletedProcess[str]:
        return run_cli(output, case, loads=loads, targets=targets)

    def _assert_valid_outputs(self, output: Path) -> None:
        expected = {
            "selection-summary.csv",
            "reliability-summary.csv",
            "engineering-report.md",
            "mass-vs-load.svg",
            "reliability-vs-load.svg",
        }
        self.assertEqual({path.name for path in output.iterdir()}, expected)
        for figure in ("mass-vs-load.svg", "reliability-vs-load.svg"):
            ET.parse(output / figure)
        report = (output / "engineering-report.md").read_text(encoding="utf-8")
        self.assertNotRegex(report, r"(?i)\b(nan|infinity|-inf)\b")
        for name in ("selection-summary.csv", "reliability-summary.csv"):
            self.assertTrue((output / name).read_text(encoding="utf-8").strip())

    # R22-01: material identity and descriptive labels --------------------------
    def test_r22_01_material_identity_and_descriptive_labels(self) -> None:
        case = json.loads(CASE_JSON.read_text(encoding="utf-8"))
        names = {item["id"]: item["name"] for item in case["materials"]}
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "default"
            result = self._run(output, CASE_JSON, [6, 10, 14, 22], [0.95, 0.99])
            self.assertEqual(result.returncode, 0, result.stderr)
            det = _read_rows(output / "selection-summary.csv")
            rel = _read_rows(output / "reliability-summary.csv")
            for row in det + rel:
                if row["status"] in {"feasible", "selected"}:
                    self.assertEqual(row["material_name"], names[row["material_id"]])
                else:
                    self.assertEqual((row["material_id"], row["material_name"]), ("", ""))
            report = (output / "engineering-report.md").read_text(encoding="utf-8")
            self.assertIn("SYN-LD-02 (Synthetic low-density teaching material 02)", report)
            self.assertIn("SYN-LD-02", report)
            self.assertIn("Synthetic low-density teaching material 02", report)
            self._assert_valid_outputs(output)

    # R22-02: alternative material identity --------------------------------------
    def test_r22_02_alternative_material_identity(self) -> None:
        case = self._case(
            material_id="CUSTOM-LD-99",
            material_name="Custom low-density teaching fixture",
        )
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "custom-material"
            result = self._run(output, case, [10, 20], [0.90, 0.99])
            self.assertEqual(result.returncode, 0, result.stderr)
            det = _read_rows(output / "selection-summary.csv")
            rel = _read_rows(output / "reliability-summary.csv")
            for row in det + rel:
                if row["material_id"]:
                    self.assertEqual(row["material_id"], "CUSTOM-LD-99")
                    self.assertEqual(
                        row["material_name"], "Custom low-density teaching fixture"
                    )
            report = (output / "engineering-report.md").read_text(encoding="utf-8")
            self.assertIn("CUSTOM-LD-99", report)
            self.assertIn("Custom low-density teaching fixture", report)
            self._assert_valid_outputs(output)

    # R22-03: custom loading scenarios -------------------------------------------
    def test_r22_03_custom_loading_scenarios(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "custom-loads"
            result = self._run(output, CASE_JSON, [8, 12, 16], [0.92, 0.975])
            self.assertEqual(result.returncode, 0, result.stderr)
            det = _read_rows(output / "selection-summary.csv")
            rel = _read_rows(output / "reliability-summary.csv")
            self.assertEqual(len(det), 3)
            self.assertEqual(len(rel), 6)
            self.assertEqual(
                [float(row["scenario_load_n"]) for row in det], [8.0, 12.0, 16.0]
            )
            self.assertEqual(
                [(float(r["scenario_load_n"]), float(r["reliability_target"])) for r in rel],
                [(load, target) for load in (8, 12, 16) for target in (0.92, 0.975)],
            )
            report = (output / "engineering-report.md").read_text(encoding="utf-8")
            self.assertIn("| Evaluated scenarios | 8 N, 12 N, 16 N |", report)
            for load in ("8", "12", "16"):
                self.assertIn(f"At {load} N the deterministic winner", report)
            self.assertNotIn("At 14 N the deterministic winner", report)
            self.assertNotIn("At 22 N the deterministic winner", report)
            self._assert_valid_outputs(output)

    # R22-04: custom geometry and stock set --------------------------------------
    def test_r22_04_custom_geometry_and_stock_set(self) -> None:
        case = self._case(
            material_id="CUSTOM-AL-01",
            material_name="Custom aluminium teaching fixture",
            material_index=0,
            beam={"length_mm": 120.0, "width_mm": 25.0, "tip_force_n": 10.0},
            constraints={
                "max_tip_deflection_mm": 0.65,
                "min_yield_safety_factor": 3.0,
            },
            thicknesses=[3.5, 4.5, 5.5],
        )
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "custom-geometry"
            result = self._run(output, case, [10, 20], [0.90, 0.99])
            self.assertEqual(result.returncode, 0, result.stderr)
            det = _read_rows(output / "selection-summary.csv")
            rel = _read_rows(output / "reliability-summary.csv")
            by_load = {float(row["scenario_load_n"]): row for row in det}
            for load in (10.0, 20.0):
                expected = _beam_check(json.loads(case.read_text(encoding="utf-8")), load)
                row = by_load[load]
                if expected is None:
                    self.assertEqual(row["status"], "no_feasible_candidate")
                    self.assertEqual(row["material_id"], "")
                else:
                    self.assertEqual(row["status"], "feasible")
                    self.assertEqual(row["material_id"], expected["material_id"])
                    self.assertAlmostEqual(float(row["thickness_mm"]), expected["thickness_mm"], places=9)
                    self.assertAlmostEqual(float(row["nominal_mass_g"]), expected["mass_g"], places=9)
                    self.assertAlmostEqual(float(row["predicted_tip_deflection_mm"]), expected["deflection_mm"], places=9)
                    self.assertAlmostEqual(float(row["maximum_bending_stress_mpa"]), expected["stress_mpa"], places=9)
                    self.assertAlmostEqual(float(row["yield_safety_factor"]), expected["safety_factor"], places=9)
            for row in rel:
                if row["status"] != "selected":
                    self.assertEqual(row["status"], "no_qualifying_stock")
                    continue
                self.assertEqual(row["material_id"], "CUSTOM-AL-01")
                # Recompute the selected stock, which may differ from the nominal winner.
                source = json.loads(case.read_text(encoding="utf-8"))
                thickness = float(row["thickness_mm"])
                self.assertTrue(any(math.isclose(thickness, t, rel_tol=1e-12)
                                    for t in source["stock_thicknesses_mm"]))
                source["stock_thicknesses_mm"] = [thickness]
                check = _beam_check(source, float(row["scenario_load_n"]))
                self.assertIsNotNone(check)
                self.assertAlmostEqual(float(row["nominal_mass_g"]), check["mass_g"], places=9)
                self.assertLessEqual(check["deflection_mm"], 0.65)
                self.assertGreaterEqual(check["safety_factor"], 3.0)
                self.assertGreaterEqual(float(row["calculated_reliability"]), float(row["reliability_target"]))
            report = (output / "engineering-report.md").read_text(encoding="utf-8")
            self.assertIn("CUSTOM-AL-01", report)
            self._assert_valid_outputs(output)

    # R22-05: all scenarios infeasible ------------------------------------------
    def test_r22_05_all_scenarios_infeasible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "infeasible"
            result = self._run(output, CASE_JSON, [80, 100], [0.975])
            self.assertEqual(result.returncode, 0, result.stderr)
            det = _read_rows(output / "selection-summary.csv")
            rel = _read_rows(output / "reliability-summary.csv")
            self.assertEqual(len(det), 2)
            self.assertEqual(len(rel), 2)
            for row in det:
                self.assertEqual(row["status"], "no_feasible_candidate")
                self.assertEqual(row["material_id"], "")
                self.assertEqual(row["nominal_mass_g"], "")
            for row in rel:
                self.assertEqual(row["status"], "no_qualifying_stock")
                self.assertEqual(row["material_id"], "")
                self.assertEqual(row["nominal_mass_g"], "")
            report = (output / "engineering-report.md").read_text(encoding="utf-8")
            self.assertIn("At 80 N there is no deterministic candidate.", report)
            self.assertIn("At 100 N there is no deterministic candidate.", report)
            self.assertIn("no qualifying stock", report.lower())
            self.assertNotIn("0.0 g", report)
            self.assertNotRegex(report, r"(?i)\b(nan|infinity|-inf)\b")
            for figure in ("mass-vs-load.svg", "reliability-vs-load.svg"):
                ET.parse(output / figure)
            self._assert_valid_outputs(output)

    # R22-06: reliability-qualified stock without a deterministic baseline -----
    def test_r22_06_reliability_without_deterministic_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "qualified-without-baseline"
            result = self._run(output, CASE_JSON, [22], [0.1])
            self.assertEqual(result.returncode, 0, result.stderr)
            det = _read_rows(output / "selection-summary.csv")
            rel = _read_rows(output / "reliability-summary.csv")
            self.assertEqual(len(det), 1)
            self.assertEqual(len(rel), 1)
            self.assertEqual(det[0]["status"], "no_feasible_candidate")
            self.assertEqual(rel[0]["status"], "selected")
            self.assertEqual(rel[0]["material_id"], "SYN-AL-01")
            self.assertEqual(rel[0]["thickness_mm"], "5")
            self.assertAlmostEqual(float(rel[0]["calculated_reliability"]), 0.48285744494843308, places=12)
            self.assertGreater(float(rel[0]["calculated_reliability"]), 0.1)
            self.assertEqual(rel[0]["deterministic_mass_g"], "not_applicable")
            self.assertEqual(rel[0]["absolute_mass_increase_g"], "not_applicable")
            self.assertEqual(rel[0]["mass_penalty_percent"], "not_applicable")
            self.assertIn("not applicable", rel[0]["note"].lower())
            self.assertIn("mass comparisons are not applicable", rel[0]["note"].lower())
            report = (output / "engineering-report.md").read_text(encoding="utf-8")
            self.assertIn("mass comparisons are not applicable", report.lower())
            self.assertIn("A reliability-qualified stock exists", report)
            self.assertNotRegex(report, r"(?i)\b(nan|infinity|-inf)\b")
            self.assertIn("no deterministic baseline", report)
            self.assertAlmostEqual(float(rel[0]["calculated_reliability"]), 0.48285744494843308)
            labels = list(ET.parse(output / "mass-vs-load.svg").getroot().itertext())
            self.assertIn("No stock", labels)
            self.assertIn("27 g", labels)
            self._assert_valid_outputs(output)

    # R22-07: invalid and duplicate inputs --------------------------------------
    def test_r22_07_invalid_and_duplicate_inputs(self) -> None:
        invalid = [
            ("--loads 6 6 --targets 0.95 0.95", "duplicate loads"),
            ("--loads 6 6.0 --targets 0.95", "duplicate loads"),
            ("--loads 6 --targets 0.95 0.95", "duplicate reliability targets"),
            ("--loads 6 --targets 0.950 0.95", "duplicate reliability targets"),
            ("--loads 0 --targets 0.95", "finite and positive"),
            ("--loads -3 --targets 0.95", "finite and positive"),
            ("--loads 1e999 --targets 0.95", "finite and positive"),
            ("--loads 6 --targets 0 0.95", "in (0, 1)"),
            ("--loads 6 --targets 1 0.95", "in (0, 1)"),
            ("--loads 6 --targets 0.95 1e999", "in (0, 1)"),
            ("--loads 6 --targets NaN 0.95", "in (0, 1)"),
        ]
        for args, expected in invalid:
            with self.subTest(args=args):
                output = self.root / "invalid-out"
                if output.exists():
                    shutil.rmtree(output)
                result = subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        str(STUDY_PY),
                        *args.split(),
                        "--output",
                        str(output),
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("error:", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertIn(expected, result.stderr.lower())
                self.assertFalse(output.exists())

        catalog = json.loads(CASE_JSON.read_text(encoding="utf-8"))
        catalog["materials"][0]["catalog_id"] = "NOT-IN-CATALOG"
        bad_case = self.root / "catalog.json"
        bad_case.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
        output = self.root / "catalog-out"
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                str(STUDY_PY),
                "--case",
                str(bad_case),
                "--output",
                str(output),
                "--loads",
                "6",
                "--targets",
                "0.95",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("UQ requires inline materials", result.stderr)
        self.assertFalse(output.exists())

    # R22-08: reproducibility and precision --------------------------------------
    def test_r22_08_reproducibility_and_precision(self) -> None:
        files = (
            "selection-summary.csv",
            "reliability-summary.csv",
            "engineering-report.md",
            "mass-vs-load.svg",
            "reliability-vs-load.svg",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # High-precision load and distinct near-unity targets.
            precision_a = root / "precision a"
            precision_b = root / "precision b"
            first = self._run(precision_a, CASE_JSON, [10.12345678], [0.9999, 0.99999])
            second = self._run(precision_b, CASE_JSON, [10.12345678], [0.9999, 0.99999])
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(second.returncode, 0, second.stderr)
            for name in files:
                self.assertEqual(
                    (precision_a / name).read_bytes(),
                    (precision_b / name).read_bytes(),
                    msg=name,
                )
            report = (precision_a / "engineering-report.md").read_text(encoding="utf-8")
            self.assertIn("10.12345678", report)
            self.assertIn("0.9999", report)
            self.assertIn("0.99999", report)
            self.assertNotIn("1.000", report)
            rel = _read_rows(precision_a / "reliability-summary.csv")
            targets = {float(row["reliability_target"]) for row in rel}
            self.assertEqual(targets, {0.9999, 0.99999})
            self.assertNotIn(1.0, targets)
            self.assertEqual(len(rel), 2)

            # Markdown-sensitive material name and a path containing spaces.
            pipe_case = self._case(
                material_id="CUSTOM-PIPE-01",
                material_name="Mock A & B | Label",
            )
            spaced = root / "output with spaces"
            spaced.mkdir()
            keep = spaced / "keep-me.txt"
            keep.write_text("preserve me", encoding="utf-8")
            repeated_a = root / "repeated a"
            repeated_b = root / "repeated b"
            first = self._run(spaced, pipe_case, [10, 20], [0.9, 0.99])
            self.assertEqual(first.returncode, 0, first.stderr)
            second = self._run(spaced, pipe_case, [10, 20], [0.9, 0.99])
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(keep.read_text(encoding="utf-8"), "preserve me")
            # Re-run into a fresh directory for a true byte comparison.
            first = self._run(repeated_a, pipe_case, [10, 20], [0.9, 0.99])
            second = self._run(repeated_b, pipe_case, [10, 20], [0.9, 0.99])
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(second.returncode, 0, second.stderr)
            for name in files:
                self.assertEqual(
                    (repeated_a / name).read_bytes(),
                    (repeated_b / name).read_bytes(),
                    msg=name,
                )
            report = (repeated_a / "engineering-report.md").read_text(encoding="utf-8")
            rel = _read_rows(repeated_a / "reliability-summary.csv")
            for row in rel:
                if row["material_id"]:
                    self.assertEqual(row["material_name"], "Mock A & B | Label")
            self.assertIn("\\|", report)
            self.assertIn(r"Mock A & B \| Label", report)
            self._assert_valid_outputs(repeated_a)

            # Canonical ascending scenario ordering on reversed input.
            reordered = root / "reordered"
            result = self._run(reordered, CASE_JSON, [16, 8, 12], [0.975, 0.92])
            self.assertEqual(result.returncode, 0, result.stderr)
            report = (reordered / "engineering-report.md").read_text(encoding="utf-8")
            self.assertIn("| Evaluated scenarios | 8 N, 12 N, 16 N |", report)
            self.assertIn("ascending numerical order", report.lower())
            rel = _read_rows(reordered / "reliability-summary.csv")
            pairs = [(float(row["scenario_load_n"]), float(row["reliability_target"])) for row in rel]
            self.assertEqual(pairs, sorted(pairs))


if __name__ == "__main__":
    unittest.main()