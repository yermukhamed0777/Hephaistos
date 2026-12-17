#!/usr/bin/env python3
"""Verify the standalone robotics example against the published PyPI package.

The example is a downstream consumer of ``hephaistos-metron``. This helper
rebuilds an isolated environment, installs the exact version pinned by the
example's ``requirements.txt``, runs all standalone regression tests in isolated
mode, generates the outputs twice, and compares the results with the committed
references. It never modifies tracked files or committed reference outputs.

Examples
--------
From any directory::

    python /path/to/Hephaistos/scripts/verify_standalone_example.py

Compare an already generated output directory with the committed references
(useful for negative controls)::

    python scripts/verify_standalone_example.py \
        --compare-only /tmp/out1 --repeat-dir /tmp/out2
"""

from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from os import PathLike
from pathlib import Path
from typing import Iterable, Sequence

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXAMPLE = REPO_ROOT / "examples" / "robocon_sensor_mount"
OUTPUT_NAMES = (
    "selection-summary.csv",
    "reliability-summary.csv",
    "engineering-report.md",
    "mass-vs-load.svg",
    "reliability-vs-load.svg",
)
SVG_NAMES = ("mass-vs-load.svg", "reliability-vs-load.svg")
CSV_NAMES = ("selection-summary.csv", "reliability-summary.csv")

NUMERIC_TOLERANCE = {"rel_tol": 1e-12, "abs_tol": 1e-12}
MISSING_SENTINELS = {"", "not_applicable"}

SELECTION_NUMERIC = {
    "scenario_load_n",
    "thickness_mm",
    "nominal_mass_g",
    "predicted_tip_deflection_mm",
    "maximum_bending_stress_mpa",
    "yield_safety_factor",
    "deflection_utilization",
    "yield_utilization",
    "reliability_of_selected_nominal_design",
    "failure_probability",
}
RELIABILITY_NUMERIC = {
    "scenario_load_n",
    "reliability_target",
    "thickness_mm",
    "nominal_mass_g",
    "calculated_reliability",
    "deterministic_mass_g",
    "absolute_mass_increase_g",
    "mass_penalty_percent",
}
SELECTION_KEY = ("scenario_load_n",)
RELIABILITY_KEY = ("scenario_load_n", "reliability_target")

EXPECTED_CLASSES = (
    (
        "StudyRegressionTests",
        19,
        (
            "test_01_reference_case_loading",
            "test_02_independent_scenario_generation",
            "test_03_original_case_remains_unchanged",
            "test_04_deterministic_6n",
            "test_05_deterministic_10n",
            "test_06_deterministic_14n",
            "test_07_deterministic_22n_infeasible",
            "test_08_95pct_selections",
            "test_09_99pct_selections",
            "test_10_10n_mass_penalty",
            "test_11_handling_of_unavailable_stock",
            "test_12_analytical_deflection_cross_check",
            "test_13_analytical_mass_and_stress_cross_check",
            "test_14_report_generation",
            "test_15_csv_schema_and_row_counts",
            "test_16_reproducible_numerical_output",
            "test_17_paths_containing_spaces",
            "test_18_preservation_of_unrelated_output_files",
            "test_19_invalid_input_raises_clean_error",
        ),
    ),
    (
        "CustomInputRegressionTests",
        8,
        (
            "test_r22_01_material_identity_and_descriptive_labels",
            "test_r22_02_alternative_material_identity",
            "test_r22_03_custom_loading_scenarios",
            "test_r22_04_custom_geometry_and_stock_set",
            "test_r22_05_all_scenarios_infeasible",
            "test_r22_06_reliability_without_deterministic_baseline",
            "test_r22_07_invalid_and_duplicate_inputs",
            "test_r22_08_reproducibility_and_precision",
        ),
    ),
)

TEST_RUNNER = r"""
import json
import sys
import unittest
from pathlib import Path


class ExecutionResult(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.test_ids = []

    def startTest(self, test):
        super().startTest(test)
        self.test_ids.append(test.id())


def main():
    module_path, output_path = sys.argv[1], sys.argv[2]
    result_payload = {
        "tests_run": 0,
        "failures": [],
        "errors": [],
        "skipped": [],
        "unexpected_successes": [],
        "test_ids": [],
        "fatal": None,
    }
    try:
        spec = __import__("importlib.util").util.spec_from_file_location(
            "standalone_test_study", module_path
        )
        module = __import__("importlib.util").util.module_from_spec(spec)
        spec.loader.exec_module(module)
        suite = unittest.defaultTestLoader.loadTestsFromModule(module)
        result = ExecutionResult()
        suite.run(result)
        result_payload["test_ids"] = result.test_ids
        result_payload["tests_run"] = result.testsRun
        result_payload["failures"] = [
            {"test": test.id(), "traceback": traceback}
            for test, traceback in result.failures + result.expectedFailures
        ]
        result_payload["errors"] = [
            {"test": test.id(), "traceback": traceback}
            for test, traceback in result.errors
        ]
        result_payload["skipped"] = [
            {"test": test.id(), "reason": reason}
            for test, reason in result.skipped
        ]
        result_payload["unexpected_successes"] = [
            {"test": test.id()}
            for test in result.unexpectedSuccesses
        ]
    except BaseException as exc:  # noqa: BLE001 - report import/setup failures
        result_payload["fatal"] = f"{type(exc).__name__}: {exc}"
    Path(output_path).write_text(
        json.dumps(result_payload, indent=2, sort_keys=True), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
"""


class HarnessError(RuntimeError):
    """Raised when the verifier itself cannot run."""


@dataclass(frozen=True)
class Problem:
    file: str
    message: str

    def __str__(self) -> str:
        return f"{self.file}: {self.message}"


def print_step(message: str) -> None:
    print(f"[verify] {message}", flush=True)


def run_command(
    command: Sequence[str | PathLike[str]],
    *,
    cwd: Path | None = None,
    timeout: int = 300,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            [str(part) for part in command],
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise HarnessError(f"could not run {' '.join(map(str, command))}: {exc}") from exc


def require_success(proc: subprocess.CompletedProcess[str], description: str) -> None:
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise HarnessError(f"{description} failed (exit {proc.returncode}):\n{detail}")


def parse_pin(requirements: Path) -> str:
    text = requirements.read_text(encoding="utf-8")
    pins = [line.split("#", 1)[0].strip() for line in text.splitlines()]
    if list(filter(None, pins)) != ["hephaistos-metron==0.2.0"]:
        raise HarnessError(f"{requirements} must pin only hephaistos-metron==0.2.0")
    return "0.2.0"


def is_under(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def venv_python(venv: Path) -> Path:
    candidate = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not candidate.is_file():
        raise HarnessError(f"virtual environment interpreter not found: {candidate}")
    return candidate


def verify_installed_package(
    python: Path,
    *,
    workspace: Path,
    pin: str,
    example_dir: Path,
) -> dict[str, object]:
    """Check version, import provenance and the absence of a dev-only API."""
    script = r"""
import importlib.metadata as metadata
import importlib.util
import json
import os
import sys

import hephaistos
import metron

prefix = os.path.realpath(sys.prefix)


print(json.dumps({
    "version": metadata.version("hephaistos-metron"),
    "hephaistos": os.path.realpath(hephaistos.__file__),
    "metron": os.path.realpath(metron.__file__),
    "prefix": prefix,
    "has_envelope": importlib.util.find_spec("metron.envelope") is not None,
    "isolated": sys.prefix != sys.base_prefix,
}))
"""
    proc = run_command(
        [python, "-I", "-c", script],
        cwd=workspace,
        timeout=120,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise HarnessError(
            "installed package imports failed outside the repository:\n"
            f"{detail}"
        )
    try:
        info = json.loads(proc.stdout.strip().splitlines()[-1])
    except json.JSONDecodeError as exc:
        raise HarnessError(f"could not parse package provenance output: {exc}") from exc

    problems: list[Problem] = []
    if str(info["version"]) != pin:
        problems.append(
            Problem(
                "installed-package",
                f"expected hephaistos-metron=={pin}, found {info['version']}",
            )
        )
    prefix = Path(str(info["prefix"]))
    for key in ("hephaistos", "metron"):
        path = Path(str(info[key]))
        if not is_under(path, prefix):
            problems.append(
                Problem(
                    "import-provenance",
                    f"{key} resolved outside the isolated environment: {path}",
                )
            )
        if is_under(path, REPO_ROOT) or is_under(path, example_dir):
            problems.append(
                Problem(
                    "import-provenance",
                    f"{key} resolved inside the repository/example checkout: {path}",
                )
            )
    if not info["isolated"]:
        problems.append(Problem("installed-package", "expected a virtual environment"))
    if bool(info["has_envelope"]):
        problems.append(
            Problem(
                "installed-package",
                "published 0.2.0 unexpectedly provides metron.envelope; "
                "the example must consume the published distribution only",
            )
        )

    pip_check = run_command([python, "-I", "-m", "pip", "check"], cwd=workspace, timeout=120)
    require_success(pip_check, "pip check")
    if problems:
        raise HarnessError("\n".join(str(problem) for problem in problems))
    print_step(
        "installed package "
        f"{info['version']}; imports resolve under {prefix}; "
        "metron.envelope absent"
    )
    return info


def create_venv(workspace: Path, requirements: Path, pin: str) -> Path:
    venv = workspace / "venv"
    print_step(f"creating isolated virtual environment under {venv}")
    proc = run_command(
        [sys.executable, "-I", "-m", "venv", str(venv)],
        timeout=300,
    )
    require_success(proc, "virtual environment creation")
    python = venv_python(venv)
    print_step(f"installing hephaistos-metron=={pin} from PyPI")
    proc = run_command(
        [
            python,
            "-I", "-m", "pip", "--isolated", "install",
            "--index-url", "https://pypi.org/simple",
            "--only-binary=:all:",
            "--no-cache-dir",
            "-r",
            str(requirements),
        ],
        cwd=workspace,
        timeout=300,
    )
    require_success(proc, "PyPI installation")
    return python


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def numeric_value(value: str) -> float | None:
    text = (value or "").strip()
    if text.lower() in MISSING_SENTINELS:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def compare_csv(
    name: str,
    generated_path: Path,
    reference_path: Path,
) -> list[Problem]:
    problems: list[Problem] = []
    generated_headers, generated_rows = read_csv(generated_path)
    reference_headers, reference_rows = read_csv(reference_path)

    if generated_headers != reference_headers:
        problems.append(
            Problem(
                name,
                f"header mismatch: generated {generated_headers!r}, "
                f"reference {reference_headers!r}",
            )
        )
        return problems

    numeric_fields = (
        SELECTION_NUMERIC if name == "selection-summary.csv" else RELIABILITY_NUMERIC
    )
    key_fields = SELECTION_KEY if name == "selection-summary.csv" else RELIABILITY_KEY

    for side, rows in (("generated", generated_rows), ("reference", reference_rows)):
        for index, row in enumerate(rows, 2):
            if None in row or None in row.values():
                problems.append(Problem(name, f"{side} row {index} has wrong field count"))
    if problems:
        return problems

    def key_for(row: dict[str, str]) -> tuple[str, ...]:
        values = []
        for field in key_fields:
            raw = (row.get(field) or "").strip()
            if field in numeric_fields:
                number = numeric_value(raw)
                values.append(repr(number) if number is not None else raw)
            else:
                values.append(raw)
        return tuple(values)

    generated_index: dict[tuple[str, ...], dict[str, str]] = {}
    for row in generated_rows:
        key = key_for(row)
        if key in generated_index:
            problems.append(Problem(name, f"duplicate generated row key {key!r}"))
        generated_index[key] = row
    reference_index: dict[tuple[str, ...], dict[str, str]] = {}
    for row in reference_rows:
        key = key_for(row)
        if key in reference_index:
            problems.append(Problem(name, f"duplicate reference row key {key!r}"))
        reference_index[key] = row

    for key in sorted(set(generated_index) - set(reference_index)):
        problems.append(Problem(name, f"generated row absent from reference: {key!r}"))
    for key in sorted(set(reference_index) - set(generated_index)):
        problems.append(Problem(name, f"reference row absent from generated output: {key!r}"))

    for key in sorted(set(generated_index) & set(reference_index)):
        generated_row = generated_index[key]
        reference_row = reference_index[key]
        for field in generated_headers:
            expected = reference_row.get(field, "")
            actual = generated_row.get(field, "")
            if field in numeric_fields:
                expected_number = numeric_value(expected)
                actual_number = numeric_value(actual)
                if expected_number is None and actual_number is None:
                    if expected != actual or expected not in MISSING_SENTINELS:
                        problems.append(Problem(name, f"row {key!r} invalid or mismatched "
                                                f"{field}: {expected!r} vs {actual!r}"))
                    continue
                if expected_number is None or actual_number is None:
                    problems.append(
                        Problem(
                            name,
                            f"row {key!r} missing-value semantics for {field}: "
                            f"reference {expected!r}, generated {actual!r}",
                        )
                    )
                    continue
                if not math.isfinite(actual_number) or not math.isfinite(expected_number):
                    problems.append(Problem(name, f"row {key!r} non-finite {field}"))
                elif not math.isclose(
                    expected_number,
                    actual_number,
                    **NUMERIC_TOLERANCE,
                ):
                    problems.append(
                        Problem(
                            name,
                            f"row {key!r} field {field}: "
                            f"reference {expected_number!r}, "
                            f"generated {actual_number!r}, "
                            f"delta {actual_number - expected_number!r}",
                        )
                    )
            elif expected != actual:
                problems.append(
                    Problem(
                        name,
                        f"row {key!r} field {field}: "
                        f"reference {expected!r}, generated {actual!r}",
                    )
                )
    return problems


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compare_text(
    name: str,
    generated_path: Path,
    reference_path: Path,
) -> tuple[list[Problem], list[str]]:
    if generated_path.read_bytes() == reference_path.read_bytes():
        return [], []
    try:
        generated_text = generated_path.read_text(encoding="utf-8")
        reference_text = reference_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return [Problem(name, "file is not valid UTF-8")], []
    if generated_text.replace("\r\n", "\n") == reference_text.replace("\r\n", "\n"):
        return [], [f"{name}: differs only by line endings"]
    diff = list(
        difflib.unified_diff(
            reference_text.splitlines(),
            generated_text.splitlines(),
            fromfile="reference",
            tofile="generated",
            n=1,
        )
    )
    excerpt = "\n".join(diff[:40])
    return [Problem(name, f"content differs:\n{excerpt}")], []


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def finite_numbers(value: str) -> list[float]:
    return [
        float(token)
        for token in re.findall(
            r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?", value
        )
    ]


def validate_svg(path: Path) -> list[Problem]:
    problems: list[Problem] = []
    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        return [Problem(path.name, f"invalid XML: {exc}")]
    root = tree.getroot()
    if local_name(root.tag) != "svg":
        problems.append(Problem(path.name, f"root element is {root.tag!r}, not SVG"))
        return problems
    view_box = root.get("viewBox") or root.get("viewbox")
    if not view_box:
        problems.append(Problem(path.name, "missing viewBox attribute"))
    else:
        values = finite_numbers(view_box)
        if len(values) != 4:
            problems.append(Problem(path.name, f"viewBox is not four numbers: {view_box!r}"))
        elif values[2] <= 0 or values[3] <= 0:
            problems.append(
                Problem(
                    path.name,
                    f"viewBox has non-positive dimensions: {view_box!r}",
                )
            )
    numeric_attributes = {
        "x",
        "y",
        "x1",
        "y1",
        "x2",
        "y2",
        "cx",
        "cy",
        "r",
        "rx",
        "ry",
        "width",
        "height",
        "dx",
        "dy",
        "stroke-width",
        "font-size",
        "opacity",
        "stroke-opacity",
        "fill-opacity",
    }
    for element in root.iter():
        for attribute, value in element.attrib.items():
            name = local_name(attribute)
            if name in numeric_attributes:
                number = numeric_value(value)
                if number is not None and not math.isfinite(number):
                    problems.append(
                        Problem(path.name, f"non-finite {name} on <{local_name(element.tag)}>")
                    )
            elif name in {"d", "points"}:
                for number in finite_numbers(value):
                    if not math.isfinite(number):
                        problems.append(
                            Problem(path.name, f"non-finite coordinate in {name!r}")
                        )
    text = " ".join(part.strip() for part in root.itertext() if part.strip())
    labels = {part.strip() for part in root.itertext()}
    for load in ("6 N", "10 N", "14 N", "22 N"):
        if load not in labels:
            problems.append(Problem(path.name, f"missing scenario label {load!r}"))
    if path.name == "mass-vs-load.svg":
        if "No stock" not in text:
            problems.append(
                Problem(path.name, "missing unavailable stock wording (No stock)")
            )
        if re.search(
            r"(?<![\d.])0(?:\.0+)?\s*g\b", text, flags=re.IGNORECASE
        ):
            problems.append(
                Problem(
                    path.name,
                    "fabricated zero-mass selection found in mass chart",
                )
            )
    else:
        # The reliability chart reports calculated stock reliabilities, not a
        # selection. It must show both the 22 N calculated value and genuine
        # zero-probability candidates so unavailable stock is not mistaken for
        # a zero probability selection.
        if "48.28574449" not in text:
            problems.append(
                Problem(
                    path.name,
                    "missing 22 N calculated reliability (48.28574449%)",
                )
            )
        if "0 %" not in labels:
            problems.append(
                Problem(path.name, "missing genuine zero-probability candidates")
            )
    return problems


def compare_svg(
    name: str,
    generated_path: Path,
    reference_path: Path,
) -> list[Problem]:
    problems = validate_svg(generated_path)
    problems.extend(validate_svg(reference_path))
    try:
        generated_canonical = ET.canonicalize(
            generated_path.read_text(encoding="utf-8"), strip_text=False
        )
        reference_canonical = ET.canonicalize(
            reference_path.read_text(encoding="utf-8"), strip_text=False
        )
    except (ET.ParseError, ValueError) as exc:
        return problems + [Problem(name, f"could not canonicalize SVG: {exc}")]
    if generated_canonical != reference_canonical:
        problems.append(
            Problem(
                name,
                "SVG content differs from the committed reference "
                "(canonical XML); semantic checks above are not sufficient",
            )
        )
    return problems


def semantic_problems(generated: Path) -> list[Problem]:
    problems: list[Problem] = []
    selection_path = generated / "selection-summary.csv"
    reliability_path = generated / "reliability-summary.csv"
    report_path = generated / "engineering-report.md"

    selection_headers, selection_rows = read_csv(selection_path)
    required_selection_headers = [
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
    if selection_headers != required_selection_headers:
        problems.append(
            Problem(
                "selection-summary.csv",
                f"unexpected columns: {selection_headers!r}",
            )
        )
    if len(selection_rows) != 4:
        problems.append(
            Problem(
                "selection-summary.csv",
                f"expected 4 default load rows, found {len(selection_rows)}",
            )
        )
    loads = {row.get("scenario_load_n", "") for row in selection_rows}
    if loads != {"6", "10", "14", "22"}:
        problems.append(Problem("selection-summary.csv", f"unexpected loads: {sorted(loads)!r}"))
    for row in selection_rows:
        load = row.get("scenario_load_n", "")
        if load == "22":
            if row.get("status") != "no_feasible_candidate":
                problems.append(
                    Problem(
                        "selection-summary.csv",
                        "22 N must be no_feasible_candidate, "
                        f"found {row.get('status')!r}",
                    )
                )
            if any((row.get(field) or "").strip() for field in (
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
            )):
                problems.append(
                    Problem(
                        "selection-summary.csv",
                        "22 N row contains placeholder/mass values; "
                        "infeasible rows must leave them empty",
                    )
                )
        else:
            if row.get("status") != "feasible":
                problems.append(
                    Problem(
                        "selection-summary.csv",
                        f"{load} N must be feasible, found {row.get('status')!r}",
                    )
                )
            if not (row.get("material_id") or "").strip():
                problems.append(
                    Problem("selection-summary.csv", f"{load} N row has no material_id")
                )
            mass = numeric_value(row.get("nominal_mass_g", ""))
            if mass is None or mass <= 0:
                problems.append(
                    Problem(
                        "selection-summary.csv",
                        f"{load} N row has non-positive nominal_mass_g",
                    )
                )

    reliability_headers, reliability_rows = read_csv(reliability_path)
    required_reliability_headers = [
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
    if reliability_headers != required_reliability_headers:
        problems.append(
            Problem(
                "reliability-summary.csv",
                f"unexpected columns: {reliability_headers!r}",
            )
        )
    if len(reliability_rows) != 16:
        problems.append(
            Problem(
                "reliability-summary.csv",
                f"expected 16 load/target rows, found {len(reliability_rows)}",
            )
        )
    seen = set()
    for row in reliability_rows:
        load = row.get("scenario_load_n", "")
        target = row.get("reliability_target", "")
        key = (load, target)
        if key in seen:
            problems.append(
                Problem("reliability-summary.csv", f"duplicate load/target row {key!r}")
            )
        seen.add(key)
        if load == "22":
            if row.get("status") != "no_qualifying_stock":
                problems.append(
                    Problem(
                        "reliability-summary.csv",
                        f"22 N at {target} must be no_qualifying_stock, "
                        f"found {row.get('status')!r}",
                    )
                )
            for field in (
                "material_id",
                "material_name",
                "thickness_mm",
                "nominal_mass_g",
                "calculated_reliability",
            ):
                if (row.get(field) or "").strip():
                    problems.append(
                        Problem(
                            "reliability-summary.csv",
                            f"22 N at {target} contains {field}; "
                            "unavailable rows must not fabricate a selection",
                        )
                    )
            for field in (
                "deterministic_mass_g",
                "absolute_mass_increase_g",
                "mass_penalty_percent",
            ):
                if row.get(field) != "not_applicable":
                    problems.append(
                        Problem(
                            "reliability-summary.csv",
                            f"22 N at {target} has {field}={row.get(field)!r}; "
                            "mass comparisons must be not_applicable",
                        )
                    )
    expected_combinations = {
        (load, target)
        for load in ("6", "10", "14", "22")
        for target in (
            "0.90000000000000002",
            "0.94999999999999996",
            "0.98999999999999999",
            "0.999",
        )
    }
    if seen != expected_combinations:
        problems.append(
            Problem(
                "reliability-summary.csv",
                f"load/target combinations differ: missing "
                f"{sorted(expected_combinations - seen)!r}, "
                f"extra {sorted(seen - expected_combinations)!r}",
            )
        )

    if not report_path.is_file() or report_path.stat().st_size == 0:
        problems.append(Problem("engineering-report.md", "missing or empty report"))
    else:
        report = report_path.read_text(encoding="utf-8")
        lowered = report.lower()
        headings = re.findall(r"^## (\d+)\. .+", report, re.MULTILINE)
        if headings != [str(i) for i in range(1, 12)]:
            problems.append(Problem(report_path.name, "missing or reordered report sections"))
        for image in SVG_NAMES:
            if not re.search(r"!\[[^\]]*\]\(" + re.escape(image) + r"\)", report):
                problems.append(Problem(report_path.name, f"missing figure link {image}"))
        for required in (
            "synthetic",
            "physical validation remains pending",
            "mass-vs-load.svg",
            "reliability-vs-load.svg",
        ):
            if required not in lowered:
                problems.append(
                    Problem("engineering-report.md", f"missing required text {required!r}")
                )
        if "22 n" not in lowered or "10 n" not in lowered:
            problems.append(
                Problem("engineering-report.md", "missing expected scenario discussion")
            )
        for link in re.findall(r"!\[[^\]]*\]\(([^)]+\.svg)\)", report):
            if not (generated / link).is_file():
                problems.append(
                    Problem("engineering-report.md", f"broken local image link {link!r}")
                )
    return problems


def compare_outputs(
    generated: Path,
    reference: Path,
    repeat: Path | None = None,
) -> tuple[list[Problem], list[str]]:
    problems: list[Problem] = []
    warnings: list[str] = []

    for name in OUTPUT_NAMES:
        generated_path = generated / name
        reference_path = reference / name
        if not generated_path.is_file():
            problems.append(Problem(name, "missing from generated outputs"))
        elif generated_path.stat().st_size == 0:
            problems.append(Problem(name, "empty in generated outputs"))
        if not reference_path.is_file():
            problems.append(Problem(name, "missing from committed references"))
        elif reference_path.stat().st_size == 0:
            problems.append(Problem(name, "empty in committed references"))

    if repeat is not None:
        for name in OUTPUT_NAMES:
            generated_path = generated / name
            repeat_path = repeat / name
            if not repeat_path.is_file():
                problems.append(
                    Problem(name, "missing from the repeat generation")
                )
                continue
            if not generated_path.is_file():
                continue
            if generated_path.read_bytes() != repeat_path.read_bytes():
                problems.append(
                    Problem(
                        name,
                        "repeated generations differ: "
                        f"sha256 {sha256(generated_path)} vs {sha256(repeat_path)}",
                    )
                )

    for name in CSV_NAMES:
        generated_path = generated / name
        reference_path = reference / name
        if generated_path.is_file() and reference_path.is_file():
            problems.extend(compare_csv(name, generated_path, reference_path))

    report_generated = generated / "engineering-report.md"
    report_reference = reference / "engineering-report.md"
    if report_generated.is_file() and report_reference.is_file():
        report_problems, report_warnings = compare_text(
            "engineering-report.md", report_generated, report_reference
        )
        problems.extend(report_problems)
        warnings.extend(report_warnings)

    for name in SVG_NAMES:
        generated_path = generated / name
        reference_path = reference / name
        if generated_path.is_file() and reference_path.is_file():
            problems.extend(compare_svg(name, generated_path, reference_path))

    if all((generated / name).is_file() for name in OUTPUT_NAMES):
        problems.extend(semantic_problems(generated))
    return problems, warnings


def validate_suite(payload: dict[str, object]) -> tuple[list[Problem], dict[str, int]]:
    problems: list[Problem] = []
    counts: dict[str, int] = {}
    if payload.get("fatal"):
        problems.append(Problem("test-suite", f"could not load tests: {payload['fatal']}"))
        return problems, counts

    raw_run = payload.get("tests_run", 0)
    tests_run = int(raw_run) if isinstance(raw_run, (int, str)) else 0
    if tests_run == 0:
        problems.append(Problem("test-suite", "zero tests executed"))

    raw_ids = payload.get("test_ids", [])
    ids = [str(test_id) for test_id in raw_ids] if isinstance(raw_ids, list) else []
    if tests_run != len(ids) or len(set(ids)) != tests_run:
        problems.append(Problem("test-suite", "execution count differs from unique test IDs"))
    for class_name, minimum_methods, expected_methods in EXPECTED_CLASSES:
        class_tests = [
            test_id
            for test_id in ids
            if f".{class_name}." in test_id
        ]
        counts[class_name] = len(class_tests)
        if len(class_tests) < minimum_methods:
            problems.append(
                Problem(
                    "test-suite",
                    f"{class_name} has {len(class_tests)} tests; "
                    f"expected at least {minimum_methods}",
                )
            )
        present = {test_id.rsplit(".", 1)[-1] for test_id in class_tests}
        missing = [
            method for method in expected_methods if method not in present
        ]
        if missing:
            problems.append(
                Problem(
                    "test-suite",
                    f"{class_name} is missing named regression tests: {missing!r}",
                )
            )

    for kind, key in (
        ("failure", "failures"),
        ("error", "errors"),
        ("unexpected skip", "skipped"),
        ("unexpected success", "unexpected_successes"),
    ):
        for item in payload.get(key, []):
            if not isinstance(item, dict):
                continue
            test_id = str(item.get("test", "unknown"))
            detail = item.get("traceback") or item.get("reason") or ""
            if isinstance(detail, str):
                detail = "\n".join(detail.strip().splitlines()[-8:])
            else:
                detail = str(detail)
            problems.append(
                Problem(
                    "test-suite",
                    f"{kind} in {test_id}:\n{detail}",
                )
            )
    return problems, counts


def run_suite(
    python: Path,
    test_module: Path,
    workspace: Path,
) -> tuple[list[Problem], dict[str, int], dict[str, object]]:
    runner = workspace / "run_tests.py"
    runner.write_text(TEST_RUNNER, encoding="utf-8")
    results_path = workspace / "test-results.json"
    proc = run_command(
        [python, "-I", str(runner), str(test_module), str(results_path)],
        cwd=workspace,
        timeout=300,
    )
    if proc.returncode != 0:
        raise HarnessError(
            "test runner crashed:\n"
            f"{proc.stdout}\n{proc.stderr}"
        )
    if not results_path.is_file():
        raise HarnessError("test runner did not write structured results")
    payload = json.loads(results_path.read_text(encoding="utf-8"))
    problems, counts = validate_suite(payload)
    return problems, counts, payload


def generate_outputs(
    python: Path,
    study_py: Path,
    case_json: Path,
    output_directory: Path,
    workspace: Path,
) -> None:
    output_directory.mkdir(parents=True, exist_ok=True)
    proc = run_command(
        [
            python,
            "-I",
            str(study_py),
            "--case",
            str(case_json),
            "--output",
            str(output_directory),
        ],
        cwd=workspace,
        timeout=300,
    )
    require_success(proc, f"study.py run into {output_directory}")


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Verify the standalone robotics example with an isolated "
            "hephaistos-metron 0.2.0 environment."
        )
    )
    parser.add_argument(
        "--example-dir",
        type=Path,
        default=DEFAULT_EXAMPLE,
        help="standalone example directory (default: %(default)s)",
    )
    parser.add_argument(
        "--reference-dir",
        type=Path,
        default=None,
        help="committed reference outputs (default: <example>/results)",
    )
    parser.add_argument(
        "--compare-only",
        type=Path,
        default=None,
        metavar="GENERATED",
        help="compare an existing output directory and exit (no install/test)",
    )
    parser.add_argument(
        "--repeat-dir",
        type=Path,
        default=None,
        help="second generated directory for the --compare-only repeat check",
    )
    parser.add_argument(
        "--test-module",
        type=Path,
        default=None,
        help="override the copied test_study.py (negative-control use)",
    )
    parser.add_argument(
        "--python",
        type=Path,
        default=None,
        help="use an existing interpreter instead of creating/installing a venv",
    )
    parser.add_argument(
        "--only",
        choices=("all", "tests", "outputs"),
        default="all",
        help="which phases to run (default: all)",
    )
    parser.add_argument(
        "--keep",
        action="store_true",
        help="keep the temporary workspace and print its path",
    )
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    example_dir = args.example_dir.resolve()
    reference_dir = (args.reference_dir or example_dir / "results").resolve()

    if not example_dir.is_dir():
        print(f"FAIL: example directory not found: {example_dir}", file=sys.stderr)
        return 2
    if not reference_dir.is_dir():
        print(f"FAIL: reference directory not found: {reference_dir}", file=sys.stderr)
        return 2

    if args.compare_only is not None:
        generated = args.compare_only.resolve()
        if not generated.is_dir():
            print(f"FAIL: generated output directory not found: {generated}", file=sys.stderr)
            return 2
        problems, warnings = compare_outputs(
            generated, reference_dir, args.repeat_dir
        )
        for warning in warnings:
            print(f"WARN: {warning}")
        if problems:
            for problem in problems:
                print(f"FAIL: {problem}", file=sys.stderr)
            print(f"OVERALL: FAIL ({len(problems)} problem(s))", file=sys.stderr)
            return 1
        print("OVERALL: PASS")
        return 0

    required_inputs = (
        "study.py",
        "test_study.py",
        "case.json",
        "requirements.txt",
    )
    missing_inputs = [
        name for name in required_inputs if not (example_dir / name).is_file()
    ]
    if missing_inputs:
        print(
            f"FAIL: missing standalone inputs: {', '.join(missing_inputs)}",
            file=sys.stderr,
        )
        return 2

    requirements = example_dir / "requirements.txt"
    pin = parse_pin(requirements)
    workspace = Path(tempfile.mkdtemp(prefix="verify-standalone-"))
    try:
        src = workspace / "src"
        src.mkdir()
        for name in required_inputs:
            shutil.copy2(example_dir / name, src / name)
        if args.test_module is not None:
            if not args.test_module.is_file():
                print(
                    f"FAIL: test module not found: {args.test_module}",
                    file=sys.stderr,
                )
                return 2
            shutil.copy2(args.test_module, src / "test_study.py")
        if args.python is not None:
            python = args.python.absolute()  # Keep POSIX venv symlinks intact.
            if not python.is_file():
                print(f"FAIL: interpreter not found: {python}", file=sys.stderr)
                return 2
            if is_under(python, REPO_ROOT) or is_under(python, example_dir):
                print(
                    "FAIL: --python must not be the repository/example interpreter",
                    file=sys.stderr,
                )
                return 2
        else:
            python = create_venv(workspace, requirements, pin)

        verify_installed_package(
            python,
            workspace=workspace,
            pin=pin,
            example_dir=example_dir,
        )

        if args.only in ("all", "tests"):
            print_step("running standalone regression suite in isolated mode")
            test_problems, counts, payload = run_suite(
                python, src / "test_study.py", workspace
            )
            for problem in test_problems:
                print(f"FAIL: {problem}", file=sys.stderr)
            if test_problems:
                print(
                    f"OVERALL: FAIL ({len(test_problems)} test-suite problem(s))",
                    file=sys.stderr,
                )
                return 1
            print(
                "TESTS: "
                f"{payload.get('tests_run')} run; "
                f"StudyRegressionTests={counts.get('StudyRegressionTests', 0)}, "
                f"CustomInputRegressionTests="
                f"{counts.get('CustomInputRegressionTests', 0)}; "
                "0 failures, 0 errors, 0 skips"
            )

        if args.only in ("all", "outputs"):
            print_step("generating outputs twice in independent empty directories")
            out1 = workspace / "out1"
            out2 = workspace / "out2"
            generate_outputs(python, src / "study.py", src / "case.json", out1, workspace)
            generate_outputs(python, src / "study.py", src / "case.json", out2, workspace)
            missing_outputs = [
                name for name in OUTPUT_NAMES if not (out1 / name).is_file()
            ]
            if missing_outputs:
                print(
                    f"FAIL: missing generated outputs: {', '.join(missing_outputs)}",
                    file=sys.stderr,
                )
                return 1
            empty_outputs = [
                name
                for name in OUTPUT_NAMES
                if (out1 / name).stat().st_size == 0
            ]
            if empty_outputs:
                print(
                    f"FAIL: empty generated outputs: {', '.join(empty_outputs)}",
                    file=sys.stderr,
                )
                return 1
            problems, warnings = compare_outputs(out1, reference_dir, out2)
            for warning in warnings:
                print(f"WARN: {warning}")
            if problems:
                for problem in problems:
                    print(f"FAIL: {problem}", file=sys.stderr)
                print(
                    f"OVERALL: FAIL ({len(problems)} output problem(s))",
                    file=sys.stderr,
                )
                return 1
            print(
                "OUTPUTS: 5/5 nonempty; repeated generations byte-identical; "
                "reference comparison passed (CSV field-wise, report/SVG canonical)"
            )

        print("OVERALL: PASS")
        return 0
    finally:
        if args.keep:
            print(f"KEPT temporary workspace: {workspace}")
        else:
            shutil.rmtree(workspace, ignore_errors=True)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (HarnessError, UnicodeError, csv.Error) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
    except KeyboardInterrupt:
        print("INTERRUPTED", file=sys.stderr)
        raise SystemExit(130)