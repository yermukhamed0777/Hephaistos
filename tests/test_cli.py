"""End-to-end tests through the documented ``python -m metron`` entry point."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_CASE = ROOT / "cases" / "support_arm_reference.json"
CATALOG = ROOT / "metron" / "data" / "materials_catalog.json"


def run_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["PYTHONUTF8"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "metron", *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=environment,
        check=False,
    )


def run_cli_bytes(module: str, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    environment = os.environ.copy()
    environment["PYTHONUTF8"] = "1"
    return subprocess.run(
        [sys.executable, "-m", module, *arguments],
        cwd=ROOT,
        capture_output=True,
        env=environment,
        check=False,
    )


def temporary_case(document: dict) -> Path:
    handle = tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".json",
        delete=False,
        encoding="utf-8",
    )
    with handle:
        json.dump(document, handle, indent=2)
    return Path(handle.name)


class CommandLineTests(unittest.TestCase):
    def test_catalog_reference_requires_an_explicit_catalog(self) -> None:
        result = run_cli(str(REFERENCE_CASE.with_name("support_arm_withheld_10mm.json")))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stdout)["errors"][0]["code"], "catalog_required")

    def test_unreadable_or_malformed_catalog_returns_structured_error(self) -> None:
        path = temporary_case({"materials": [{"properties": [None]}]})
        try:
            for catalog in (path, path.with_suffix(".missing")):
                with self.subTest(catalog=catalog):
                    result = run_cli(str(REFERENCE_CASE), "--catalog", str(catalog))
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(json.loads(result.stdout)["errors"][0]["code"], "invalid_catalog")
                    self.assertEqual(result.stderr, "")
        finally:
            path.unlink()

    def test_reference_command_exits_zero_and_emits_json(self) -> None:
        completed = run_cli(str(REFERENCE_CASE))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result["status"], "feasible")
        self.assertEqual(result["selection"]["selected"]["thickness_m"], 0.004)
        self.assertEqual(completed.stderr, "")

    def test_no_feasible_candidate_exits_one(self) -> None:
        document = json.loads(REFERENCE_CASE.read_text(encoding="utf-8"))
        document["constraints"] = {
            "max_tip_deflection_mm": 0.1,
            "min_yield_safety_factor": 20.0,
        }
        path = temporary_case(document)
        try:
            completed = run_cli(str(path))
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(completed.returncode, 1, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result["status"], "no_feasible_candidate")
        self.assertIsNone(result["selection"]["selected"])
        self.assertEqual(
            result["selection"]["failed_constraints"],
            ["tip_deflection", "yield_safety"],
        )

    def test_invalid_case_exits_two_with_structured_errors(self) -> None:
        path = temporary_case({})
        try:
            completed = run_cli(str(path))
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(completed.returncode, 2, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result["status"], "invalid_input")
        self.assertTrue(result["errors"])
        self.assertEqual(completed.stderr, "")

    def test_malformed_json_exits_two(self) -> None:
        handle = tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".json",
            delete=False,
            encoding="utf-8",
        )
        with handle:
            handle.write("{not json")
        path = Path(handle.name)
        try:
            completed = run_cli(str(path))
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(completed.returncode, 2, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result["errors"][0]["code"], "invalid_json")

    def test_missing_file_exits_two(self) -> None:
        completed = run_cli(str(ROOT / "cases" / "does_not_exist.json"))
        self.assertEqual(completed.returncode, 2)
        result = json.loads(completed.stdout)
        self.assertEqual(result["errors"][0]["code"], "file_not_found")

    def test_extreme_finite_input_exits_two_with_json(self) -> None:
        document = json.loads(REFERENCE_CASE.read_text(encoding="utf-8"))
        document["beam"]["length_mm"] = 1.0e300
        path = temporary_case(document)
        try:
            completed = run_cli(str(path))
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(completed.returncode, 2, completed.stderr)
        self.assertEqual(completed.stderr, "")
        result = json.loads(completed.stdout)
        self.assertEqual(result["status"], "invalid_input")
        self.assertEqual(result["errors"][0]["code"], "numerical_range")

    def test_bom_case_file_is_accepted(self) -> None:
        handle = tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".json",
            delete=False,
            encoding="utf-8-sig",
        )
        with handle:
            handle.write(REFERENCE_CASE.read_text(encoding="utf-8"))
        path = Path(handle.name)
        try:
            completed = run_cli(str(path))
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result["status"], "feasible")


class EnvelopeFlagTests(unittest.TestCase):
    """``--envelope`` is an extra flag, not a replacement for normal mode."""

    def test_envelope_flag_emits_the_teaching_envelope(self) -> None:
        completed = run_cli("--envelope", str(REFERENCE_CASE))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["mode"], "load_envelope")
        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["case_id"], "support-arm-reference")
        self.assertEqual(len(payload["limits"]), 3)

    def test_envelope_flag_leaves_normal_mode_alone(self) -> None:
        completed = run_cli(str(REFERENCE_CASE))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["status"], "feasible")
        self.assertNotIn("mode", payload)
        self.assertNotIn("limits", payload)

    def test_envelope_flag_rejects_catalog_cases_with_exit_2(self) -> None:
        completed = run_cli(
            "--envelope", str(REFERENCE_CASE.with_name("support_arm_withheld_10mm.json"))
        )
        self.assertEqual(completed.returncode, 2)
        self.assertNotIn("Traceback", completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["status"], "invalid_input")
        self.assertEqual(payload["errors"][0]["code"], "catalog_required")
        self.assertEqual(payload["errors"][0]["path"], "$.catalog")

    def test_envelope_flag_unlocks_catalog_cases_with_an_explicit_catalog(self) -> None:
        completed = run_cli(
            "--envelope",
            str(REFERENCE_CASE.with_name("support_arm_synthetic_extrusion.json")),
            "--catalog",
            str(CATALOG),
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["summary"]["passing_pair_count"], 2)
        self.assertEqual(payload["summary"]["withheld_pair_count"], 0)

    def test_envelope_flag_reports_a_missing_file_without_a_traceback(self) -> None:
        completed = run_cli("--envelope", "cases/does-not-exist.json")
        self.assertEqual(completed.returncode, 2)
        self.assertNotIn("Traceback", completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["errors"][0]["code"], "file_not_found")

    def test_envelope_flag_accepts_a_temporary_inline_case(self) -> None:
        document = json.loads(REFERENCE_CASE.read_text(encoding="utf-8"))
        document["case_id"] = "temporary-envelope"
        path = temporary_case(document)
        try:
            completed = run_cli("--envelope", str(path))
        finally:
            path.unlink(missing_ok=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout)["case_id"], "temporary-envelope")


class JsonStdoutNewlineTests(unittest.TestCase):
    """Every JSON stdout route is UTF-8 with LF newlines and stable bytes."""

    ROUTES = (
        ("metron", (str(REFERENCE_CASE),)),
        ("metron", ("--envelope", str(REFERENCE_CASE))),
        ("metron.envelope", (str(REFERENCE_CASE), "--json")),
    )

    def test_redirected_stdout_is_lf_only_and_byte_identical(self) -> None:
        for module, arguments in self.ROUTES:
            with self.subTest(module=module, arguments=arguments):
                captured = run_cli_bytes(module, *arguments)
                self.assertEqual(captured.returncode, 0, captured.stderr)
                self.assertNotIn(b"\r\n", captured.stdout)
                self.assertTrue(captured.stdout.endswith(b"\n"))
                json.loads(captured.stdout.decode("utf-8"))

                with tempfile.TemporaryDirectory() as directory:
                    redirected = Path(directory) / "out.json"
                    environment = os.environ.copy()
                    environment["PYTHONUTF8"] = "1"
                    with redirected.open("wb") as stream:
                        completed = subprocess.run(
                            [sys.executable, "-m", module, *arguments],
                            cwd=ROOT,
                            stdout=stream,
                            stderr=subprocess.PIPE,
                            env=environment,
                            check=False,
                        )
                    self.assertEqual(completed.returncode, 0, completed.stderr)
                    payload = redirected.read_bytes()

                self.assertNotIn(b"\r\n", payload)
                self.assertEqual(payload, captured.stdout)


if __name__ == "__main__":
    unittest.main()
