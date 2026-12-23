"""Deterministic Markdown rendering of saved Metron result envelopes."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest import mock

from hephaistos import Metron
from metron.report_markdown import (
    UnsupportedResultError,
    _write_stdout,
    render_markdown,
)

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "metron" / "data" / "materials_catalog.json"
REFERENCE_CASE = ROOT / "cases" / "support_arm_reference.json"
EXTRUSION_CASE = ROOT / "cases" / "support_arm_synthetic_extrusion.json"
WITHHELD_CASE = ROOT / "cases" / "support_arm_withheld_10mm.json"
BUNDLED_CASES = (
    REFERENCE_CASE,
    ROOT / "cases" / "support_arm_material_choice.json",
    EXTRUSION_CASE,
    ROOT / "cases" / "support_arm_synthetic_sheet.json",
    WITHHELD_CASE,
)


def report_for(case: Path, catalog: Path | None = None) -> dict:
    return Metron.from_file(case, catalog=catalog).report()


def yield_warning_document(length_mm: float) -> dict:
    """A synthetic cantilever whose yield limit falls outside small deflections."""
    return {
        "schema_version": "1.0",
        "case_id": f"yield-warning-{length_mm:g}mm",
        "beam": {"length_mm": length_mm, "width_mm": 10.0, "tip_force_n": 1.0},
        "constraints": {"max_tip_deflection_mm": 10.0, "min_yield_safety_factor": 2.0},
        "stock_thicknesses_mm": [1.0],
        "materials": [
            {
                "id": "SYN-YIELD-01",
                "name": "Synthetic yield-warning teaching material",
                "provenance": (
                    "Synthetic teaching values invented for a test; not a datasheet "
                    "and not for design use."
                ),
                "elastic_modulus_gpa": 70.0,
                "density_kg_m3": 2700.0,
                "yield_strength_mpa": 150.0,
            }
        ],
    }


def run_report_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["PYTHONUTF8"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "metron.report_markdown", *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=environment,
        check=False,
    )


CATALOG_FOR_CASE = {
    REFERENCE_CASE.name: None,
    "support_arm_material_choice.json": None,
}


class DeterminismTests(unittest.TestCase):
    def test_identical_json_gives_identical_markdown(self) -> None:
        for case in BUNDLED_CASES:
            catalog = CATALOG_FOR_CASE.get(case.name, CATALOG)
            with self.subTest(case=case.name):
                report = report_for(case, catalog)
                first = render_markdown(report)
                second = render_markdown(json.loads(json.dumps(report)))
                self.assertEqual(first, second)

    def test_committed_example_matches_the_renderer(self) -> None:
        example = ROOT / "docs" / "examples" / "support_arm_synthetic_extrusion.report.md"
        self.assertEqual(
            example.read_text(encoding="utf-8"),
            render_markdown(report_for(EXTRUSION_CASE, CATALOG)),
        )

    def test_report_uses_envelope_evidence_only(self) -> None:
        report = report_for(EXTRUSION_CASE, CATALOG)
        evidence = report["candidates"][1]["yield_evidence"]
        evidence["value_mpa_display"] = "999"
        evidence["catalog_id"] = "MUTATED-BY-TEST"
        markdown = render_markdown(report)
        self.assertIn("999 MPa", markdown)
        self.assertIn("`MUTATED-BY-TEST`", markdown)


class AcceptanceCaseTests(unittest.TestCase):
    def test_deflection_governs_with_sourced_minimum_yield(self) -> None:
        markdown = render_markdown(report_for(EXTRUSION_CASE, CATALOG))
        self.assertIn(
            "**Governing constraint (numerical):** tip deflection (`tip_deflection`)",
            markdown,
        )
        self.assertIn("| Value used | 220 MPa |", markdown)
        self.assertIn("| Basis | minimum |", markdown)
        self.assertIn("| Catalog record | `SYN-AL-B` |", markdown)
        self.assertIn("| Product form | extrusion |", markdown)
        self.assertIn("| Thickness interval | (0, 6.30] mm |", markdown)
        self.assertIn("Hephaistos synthetic teaching fixture set", markdown)
        self.assertIn("| Source location | Synthetic record; no datasheet |", markdown)
        self.assertIn("| Source location | Synthetic record; no datasheet |", markdown)
        self.assertIn("**Decision:** selected", markdown)

    def test_withheld_case_separates_numerical_control_from_eligibility(self) -> None:
        markdown = render_markdown(report_for(WITHHELD_CASE, CATALOG))
        self.assertIn(
            "**Governing constraint (numerical):** yield safety factor "
            "(`yield_safety_factor`)",
            markdown,
        )
        self.assertIn("The larger fraction governs.", markdown)
        self.assertIn(
            "**Yield-evidence eligibility:** no applicable yield record "
            "(`lacks_applicable_evidence`); the numerical yield check uses a nominal value",
            markdown,
        )

    def test_withheld_10mm_is_nominal_and_rejected(self) -> None:
        markdown = render_markdown(report_for(WITHHELD_CASE, CATALOG))
        self.assertIn("**No candidate qualified.**", markdown)
        self.assertIn("`lacks_applicable_evidence`", markdown)
        self.assertIn("0.0285714 mm", markdown)
        self.assertIn("| Yield check (nominal) |", markdown)
        self.assertIn("**nominal**", markdown)
        self.assertIn("| Basis | inline |", markdown)
        self.assertIn("`thickness_out_of_range`", markdown)
        self.assertNotIn("| Selected material |", markdown)

    def test_inline_teaching_case_has_input_basis_and_no_catalog(self) -> None:
        markdown = render_markdown(report_for(REFERENCE_CASE))
        self.assertIn("| Value used | 150 MPa |", markdown)
        self.assertIn("| Basis | inline |", markdown)
        self.assertIn("Inline teaching input. No catalog citation applies to this value.", markdown)
        self.assertNotIn("| Catalog record |", markdown)
        self.assertNotIn("Hydro", markdown)
        self.assertNotIn("Hulamin", markdown)

    def test_governing_constraint_and_yield_evidence_are_separate_fields(self) -> None:
        markdown = render_markdown(report_for(EXTRUSION_CASE, CATALOG))
        for block in markdown.split("### Candidate ")[1:]:
            self.assertIn("**Governing constraint (numerical):**", block)
            self.assertIn("**Yield-evidence eligibility:**", block)
            self.assertIn("**Yield evidence**", block)


class ModelValidityDiagnosticsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.report = report_for(EXTRUSION_CASE, CATALOG)

    def test_every_candidate_reports_the_envelope_diagnostics(self) -> None:
        markdown = render_markdown(self.report)
        for block in markdown.split("### Candidate ")[1:]:
            self.assertIn("**Model-validity diagnostics**", block)
            self.assertIn("| Slenderness L/t |", block)
            self.assertIn("| Slender-beam model applies | yes |", block)
            self.assertIn("(small-deflection guidance: delta/L <= 0.05)", block)
            self.assertIn("(reported, not applied)", block)
            self.assertIn("never change a pass/fail decision", block)

    def test_diagnostic_values_are_rendered_from_the_envelope(self) -> None:
        markdown = render_markdown(self.report)
        self.assertIn(
            "| Slenderness L/t | 33.3333 (Euler-Bernoulli guidance: L/t >= 10) |", markdown
        )
        self.assertIn(
            "| Tip deflection delta/L | 0.010582 "
            "(small-deflection guidance: delta/L <= 0.05) |",
            markdown,
        )
        self.assertIn("| Tip load at yield | 33 N |", markdown)
        self.assertIn("| Self-weight | 0.158868 N (reported, not applied) |", markdown)
        self.assertIn("| Self-weight tip deflection | 0.00630428 mm |", markdown)
        self.assertNotIn("> **Model-validity warning:**", markdown)

    def test_diagnostics_come_from_the_envelope_not_a_recomputation(self) -> None:
        self.report["candidates"][0]["diagnostics"].update(
            slenderness_ratio=3.0,
            slender_beam_applicable=False,
            deflection_to_length_ratio=0.25,
            yield_limit_small_deflection_valid=False,
        )
        markdown = render_markdown(self.report)
        self.assertIn("| Slenderness L/t | 3 (Euler-Bernoulli guidance: L/t >= 10) |", markdown)
        self.assertIn("| Slender-beam model applies | no |", markdown)
        self.assertIn("| Yield limit within small deflection | no |", markdown)
        self.assertIn("> **Model-validity warning:**", markdown)
        self.assertIn("L/t = 3", markdown)
        self.assertIn("minimum yield safety factor", markdown)

    def test_large_applied_deflection_ratio_alone_does_not_invalidate_the_yield_limit(
        self,
    ) -> None:
        self.report["candidates"][0]["diagnostics"].update(
            deflection_to_length_ratio=0.25,
            yield_limit_small_deflection_valid=True,
        )
        markdown = render_markdown(self.report)
        self.assertIn(
            "| Tip deflection delta/L | 0.25 "
            "(small-deflection guidance: delta/L <= 0.05) |",
            markdown,
        )
        self.assertIn("| Yield limit within small deflection | yes |", markdown)
        self.assertNotIn("> **Model-validity warning:**", markdown)

    def test_yield_limit_warning_quotes_the_yield_load_not_the_applied_ratio(self) -> None:
        baseline = render_markdown(self.report)
        self.report["candidates"][0]["diagnostics"].update(
            deflection_to_length_ratio=0.002,
            yield_limit_small_deflection_valid=False,
            max_tip_load_yield_n=42.5,
        )
        markdown = render_markdown(self.report)
        self.assertIn(
            "| Tip deflection delta/L | 0.002 "
            "(small-deflection guidance: delta/L <= 0.05) |",
            markdown,
        )
        warning = next(
            line
            for line in markdown.splitlines()
            if line.startswith("> **Model-validity warning:**")
        )
        self.assertIn("minimum yield safety factor", warning)
        self.assertIn("42.5 N", warning)
        self.assertIn("delta/L <= 0.05 is not met", warning)
        self.assertNotIn("delta/L = 0.002", warning)

        def key_lines(text: str, prefix: str) -> list[str]:
            return [line for line in text.splitlines() if line.startswith(prefix)]

        for prefix in ("**Decision:**", "**Governing constraint", "| 1 |"):
            with self.subTest(prefix=prefix):
                self.assertEqual(key_lines(baseline, prefix), key_lines(markdown, prefix))

    def test_real_solver_yield_warning_is_rendered_end_to_end(self) -> None:
        warning_report = Metron.from_dict(yield_warning_document(100.0)).report()
        baseline_report = Metron.from_dict(yield_warning_document(30.0)).report()
        warning_diagnostics = warning_report["candidates"][0]["diagnostics"]
        baseline_diagnostics = baseline_report["candidates"][0]["diagnostics"]

        self.assertFalse(warning_diagnostics["yield_limit_small_deflection_valid"])
        self.assertTrue(baseline_diagnostics["yield_limit_small_deflection_valid"])
        self.assertAlmostEqual(warning_diagnostics["max_tip_load_yield_n"], 1.25, places=9)

        warning_markdown = render_markdown(warning_report)
        baseline_markdown = render_markdown(baseline_report)
        expected = (
            "> **Model-validity warning:** The yield limit assumes small deflections. "
            "Its small-deflection check is judged at the tip load that reaches the minimum "
            "yield safety factor (tip load at yield: 1.25 N), where the guidance of "
            "delta/L <= 0.05 is not met, so the linear yield limit is outside the model's "
            "validated range."
        )
        self.assertIn(expected, warning_markdown)
        self.assertNotIn("> **Model-validity warning:**", baseline_markdown)

        def key_lines(text: str, prefix: str) -> list[str]:
            return [line for line in text.splitlines() if line.startswith(prefix)]

        for prefix in ("**Decision:**", "**Governing constraint"):
            with self.subTest(prefix=prefix):
                self.assertEqual(
                    key_lines(baseline_markdown, prefix), key_lines(warning_markdown, prefix)
                )

        selected = warning_report["selection"]["selected"]
        baseline_selected = baseline_report["selection"]["selected"]
        self.assertEqual(selected["material_id"], baseline_selected["material_id"])
        self.assertEqual(selected["thickness_mm_display"], baseline_selected["thickness_mm_display"])
        self.assertEqual(
            warning_report["selection"]["feasible_count"],
            baseline_report["selection"]["feasible_count"],
        )

    def test_diagnostics_never_change_the_decision(self) -> None:
        baseline = render_markdown(self.report)
        self.report["candidates"][0]["diagnostics"].update(
            slender_beam_applicable=False, yield_limit_small_deflection_valid=False
        )
        mutated = render_markdown(self.report)

        def key_lines(text: str, prefix: str) -> list[str]:
            return [line for line in text.splitlines() if line.startswith(prefix)]

        for prefix in ("**Decision:**", "**Governing constraint", "| 1 |"):
            with self.subTest(prefix=prefix):
                self.assertEqual(key_lines(baseline, prefix), key_lines(mutated, prefix))

    def test_candidate_without_diagnostics_renders_without_the_block(self) -> None:
        del self.report["candidates"][0]["diagnostics"]
        markdown = render_markdown(self.report)
        first_candidate = markdown.split("### Candidate ")[1].split("### Candidate ")[0]
        self.assertNotIn("**Model-validity diagnostics**", first_candidate)
        self.assertIn("**Decision:** rejected", first_candidate)


class EscapingTests(unittest.TestCase):
    def test_case_text_cannot_break_tables_or_headings(self) -> None:
        document = json.loads(REFERENCE_CASE.read_text(encoding="utf-8"))
        document["title"] = "# not a heading"
        document["description"] = "row | break\n## injected heading"
        document["materials"][0]["name"] = "name | with pipe"
        markdown = render_markdown(Metron.from_dict(document).report())
        lines = markdown.splitlines()
        self.assertNotIn("## injected heading", lines)
        self.assertNotIn("# not a heading", lines)
        self.assertIn("row \\| break ## injected heading", markdown)
        self.assertIn("name \\| with pipe", markdown)


class EnvelopeContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.report = report_for(REFERENCE_CASE)

    def test_unsupported_result_version_is_rejected(self) -> None:
        for version in ("2.0", None):
            with self.subTest(version=version):
                report = dict(self.report, schema_version=version)
                with self.assertRaises(UnsupportedResultError):
                    render_markdown(report)

    def test_non_object_is_rejected(self) -> None:
        with self.assertRaises(UnsupportedResultError):
            render_markdown([1, 2, 3])  # type: ignore[arg-type]

    def test_invalid_input_envelope_renders_validation_errors(self) -> None:
        envelope = {
            "schema_version": "1.0",
            "tool": "metron",
            "tool_version": "0.1.0",
            "status": "invalid_input",
            "case_file": "broken.json",
            "errors": [
                {"path": "$.beam.length_mm", "code": "not_positive",
                 "message": "Number must be greater than zero."}
            ],
        }
        markdown = render_markdown(envelope)
        self.assertIn("# Metron report: invalid input", markdown)
        self.assertIn("`$.beam.length_mm`", markdown)
        self.assertIn("`not_positive`", markdown)
        self.assertNotIn("## Selection", markdown)

    def test_cli_writes_file_and_reports_versions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "result.json"
            output = Path(directory) / "report.md"
            source.write_text(json.dumps(self.report), encoding="utf-8")
            completed = run_report_cli(str(source), "-o", str(output))
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(
                output.read_text(encoding="utf-8"), render_markdown(self.report)
            )

            broken = dict(self.report, schema_version="2.0")
            source.write_text(json.dumps(broken), encoding="utf-8")
            completed = run_report_cli(str(source))
            self.assertEqual(completed.returncode, 2)
            self.assertIn("Unsupported result schema_version", completed.stderr)

    def test_cli_renders_invalid_input_envelope(self) -> None:
        envelope = {
            "schema_version": "1.0", "tool": "metron", "tool_version": "0.1.0",
            "status": "invalid_input", "case_file": "broken.json",
            "errors": [{"path": "$", "code": "invalid_json", "message": "bad"}],
        }
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "result.json"
            source.write_text(json.dumps(envelope), encoding="utf-8")
            completed = run_report_cli(str(source))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("# Metron report: invalid input", completed.stdout)


class StdoutNewlineTests(unittest.TestCase):
    """Redirected stdout must not gain CR characters on Windows."""

    def setUp(self) -> None:
        self.report = report_for(EXTRUSION_CASE, CATALOG)

    def test_redirected_stdout_matches_the_output_option_byte_for_byte(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "result.json"
            piped = Path(directory) / "piped.md"
            written = Path(directory) / "written.md"
            source.write_text(json.dumps(self.report), encoding="utf-8")

            environment = os.environ.copy()
            environment["PYTHONUTF8"] = "1"
            with piped.open("wb") as stream:
                completed = subprocess.run(
                    [sys.executable, "-m", "metron.report_markdown", str(source)],
                    cwd=ROOT,
                    stdout=stream,
                    stderr=subprocess.PIPE,
                    env=environment,
                    check=False,
                )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            completed = run_report_cli(str(source), "-o", str(written))
            self.assertEqual(completed.returncode, 0, completed.stderr)

            piped_bytes = piped.read_bytes()
            self.assertNotIn(b"\r\n", piped_bytes)
            self.assertEqual(piped_bytes, written.read_bytes())
            self.assertEqual(piped_bytes, render_markdown(self.report).encode("utf-8"))

    def test_write_stdout_forces_lf_on_a_windows_style_stream(self) -> None:
        buffer = BytesIO()
        stream = io.TextIOWrapper(buffer, encoding="utf-8", newline="\r\n")
        with mock.patch.object(sys, "stdout", stream):
            _write_stdout("first\nsecond\n")
        stream.flush()
        payload = buffer.getvalue()
        self.assertNotIn(b"\r\n", payload)
        self.assertEqual(payload, b"first\nsecond\n")
        stream.detach()


if __name__ == "__main__":
    unittest.main()
