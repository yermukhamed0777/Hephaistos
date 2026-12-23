"""Public ``hephaistos.Metron`` API against the CLI and the evidence rules."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from hephaistos import CaseValidationError, Metron
from metron.case import SCHEMA_VERSION

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "metron" / "data" / "materials_catalog.json"
REFERENCE_CASE = ROOT / "cases" / "support_arm_reference.json"
MATERIAL_CASE = ROOT / "cases" / "support_arm_material_choice.json"
EXTRUSION_CASE = ROOT / "cases" / "support_arm_synthetic_extrusion.json"
SHEET_CASE = ROOT / "cases" / "support_arm_synthetic_sheet.json"
WITHHELD_CASE = ROOT / "cases" / "support_arm_withheld_10mm.json"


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


def cli_payload(*arguments: str) -> tuple[subprocess.CompletedProcess[str], dict]:
    completed = run_cli(*arguments)
    return completed, json.loads(completed.stdout)


def issue_codes(error: CaseValidationError) -> set[str]:
    return {issue.code for issue in error.issues}


class ApiCliParityTests(unittest.TestCase):
    def assert_parity(self, case: Path, catalog: Path | None = None) -> dict:
        arguments = [str(case)]
        if catalog is not None:
            arguments += ["--catalog", str(catalog)]
        completed, payload = cli_payload(*arguments)
        self.assertIn(completed.returncode, (0, 1), completed.stderr)
        self.assertEqual(completed.stderr, "")
        api = Metron.from_file(case, catalog=catalog).report()
        self.assertEqual(api, payload)
        return payload

    def test_reference_case_matches_cli(self) -> None:
        payload = self.assert_parity(REFERENCE_CASE)
        self.assertEqual(payload["status"], "feasible")
        self.assertEqual(payload["selection"]["selected"]["thickness_mm_display"], "4")
        self.assertEqual(payload["selection"]["selected"]["mass_g_display"], "21.6")

    def test_extrusion_case_matches_cli_and_uses_sourced_minimum(self) -> None:
        payload = self.assert_parity(EXTRUSION_CASE, CATALOG)
        self.assertEqual(payload["status"], "feasible")
        self.assertEqual(payload["selection"]["selected"]["thickness_mm_display"], "4")
        material, = payload["materials"]
        self.assertEqual(material["product_form"], "extrusion")
        selected, = [
            candidate for candidate in payload["candidates"]
            if candidate["thickness_m"] == 0.004
        ]
        self.assertFalse(selected["uses_typical"])
        self.assertAlmostEqual(selected["yield_safety_factor"], 220e6 / 18.75e6)
        self.assertIn("Synthetic", selected["reference_note"])
        self.assertEqual(selected["rejection_reasons"], [])

    def test_5052_sheet_case_matches_cli(self) -> None:
        payload = self.assert_parity(SHEET_CASE, CATALOG)
        self.assertEqual(payload["status"], "feasible")
        self.assertEqual(payload["selection"]["selected"]["thickness_mm_display"], "4.7625")
        self.assertEqual(payload["materials"][0]["product_form"], "sheet")
        self.assertEqual(
            [candidate["rejection_reasons"][0]["code"] if candidate["rejection_reasons"] else None
             for candidate in payload["candidates"]],
            ["tip_deflection_exceeds_limit", "tip_deflection_exceeds_limit",
             None, "lacks_applicable_evidence"],
        )

    def test_withheld_10mm_case_matches_cli(self) -> None:
        payload = self.assert_parity(WITHHELD_CASE, CATALOG)
        self.assertEqual(payload["status"], "no_feasible_candidate")
        self.assertIsNone(payload["selection"]["selected"])
        candidate, = payload["candidates"]
        self.assertEqual(
            [reason["code"] for reason in candidate["rejection_reasons"]],
            ["lacks_applicable_evidence"],
        )
        self.assertEqual(candidate["tip_deflection_mm_display"], "0.0285714")

    def test_all_bundled_cases_still_run(self) -> None:
        for case, catalog in (
            (REFERENCE_CASE, None),
            (MATERIAL_CASE, None),
            (EXTRUSION_CASE, CATALOG),
            (SHEET_CASE, CATALOG),
            (WITHHELD_CASE, CATALOG),
        ):
            with self.subTest(case=case.name):
                self.assert_parity(case, catalog)

    def test_select_returns_the_evaluation_selection(self) -> None:
        selected = Metron.from_file(REFERENCE_CASE).select()
        self.assertIsNotNone(selected)
        self.assertEqual(selected.thickness_m, 0.004)
        self.assertIsNone(Metron.from_file(WITHHELD_CASE, catalog=CATALOG).select())


class CatalogInputTests(unittest.TestCase):
    def test_catalog_mapping_matches_catalog_path(self) -> None:
        document = json.loads(CATALOG.read_text(encoding="utf-8"))
        from_path = Metron.from_file(EXTRUSION_CASE, catalog=CATALOG).report()
        from_mapping = Metron.from_file(EXTRUSION_CASE, catalog=document).report()
        self.assertEqual(from_path, from_mapping)

    def test_catalog_backed_case_without_catalog_is_rejected(self) -> None:
        with self.assertRaises(CaseValidationError) as context:
            Metron.from_file(EXTRUSION_CASE)
        self.assertEqual(issue_codes(context.exception), {"catalog_required"})
        self.assertEqual(context.exception.issues[0].path, "$.catalog")

        completed, payload = cli_payload(str(EXTRUSION_CASE))
        self.assertEqual(completed.returncode, 2)
        self.assertEqual(payload["status"], "invalid_input")
        self.assertEqual(payload["errors"][0]["code"], "catalog_required")

    def test_inline_case_needs_no_catalog(self) -> None:
        report = Metron.from_file(REFERENCE_CASE).report()
        self.assertEqual(report["status"], "feasible")

    def test_invalid_catalog_input_is_reported(self) -> None:
        for catalog in (ROOT / "does-not-exist.json", {"materials": [{"properties": [None]}]}):
            with self.subTest(catalog=catalog):
                with self.assertRaises(CaseValidationError) as context:
                    Metron.from_file(REFERENCE_CASE, catalog=catalog)
                self.assertEqual(issue_codes(context.exception), {"invalid_catalog"})


class SchemaVersionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.document = json.loads(REFERENCE_CASE.read_text(encoding="utf-8"))

    def test_supported_versions_are_declared(self) -> None:
        self.assertEqual(Metron.CASE_SCHEMA_VERSION, "1.0")
        self.assertEqual(SCHEMA_VERSION, "1.0")
        report = Metron.from_dict(self.document).report()
        self.assertEqual(report["schema_version"], "1.0")

    def test_from_dict_matches_from_file(self) -> None:
        self.assertEqual(
            Metron.from_dict(self.document).report(),
            Metron.from_file(REFERENCE_CASE).report(),
        )

    def test_from_dict_accepts_any_top_level_mapping(self) -> None:
        from types import MappingProxyType

        proxy = MappingProxyType(self.document)
        self.assertNotIsInstance(proxy, dict)
        self.assertEqual(
            Metron.from_dict(proxy).report(),
            Metron.from_dict(self.document).report(),
        )

    def test_from_dict_rejects_non_mappings_with_structured_errors(self) -> None:
        for document in (None, [("schema_version", "1.0")]):
            with self.subTest(document=document):
                with self.assertRaises(CaseValidationError) as context:
                    Metron.from_dict(document)
                self.assertEqual(issue_codes(context.exception), {"wrong_type"})
                self.assertEqual(context.exception.issues[0].path, "$")

    def test_unsupported_schema_version_is_rejected(self) -> None:
        self.document["schema_version"] = "2.0"
        with self.assertRaises(CaseValidationError) as context:
            Metron.from_dict(self.document)
        self.assertEqual(issue_codes(context.exception), {"unsupported_schema"})
        path = self._write(self.document)
        try:
            completed, payload = cli_payload(str(path))
        finally:
            path.unlink()
        self.assertEqual(completed.returncode, 2)
        self.assertEqual(payload["errors"][0]["code"], "unsupported_schema")

    def test_missing_schema_version_is_rejected(self) -> None:
        del self.document["schema_version"]
        with self.assertRaises(CaseValidationError) as context:
            Metron.from_dict(self.document)
        self.assertIn("missing_field", issue_codes(context.exception))
        self.assertTrue(
            all(issue.path == "$.schema_version" for issue in context.exception.issues)
        )

    def _write(self, document: dict) -> Path:
        handle = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        )
        with handle:
            json.dump(document, handle)
        return Path(handle.name)


class InvalidInputTests(unittest.TestCase):
    def test_missing_field_matches_cli(self) -> None:
        document = json.loads(REFERENCE_CASE.read_text(encoding="utf-8"))
        del document["beam"]["width_mm"]
        with self.assertRaises(CaseValidationError) as context:
            Metron.from_dict(document)
        self.assertIn("missing_field", issue_codes(context.exception))
        self.assertTrue(any("width_mm" in issue.path for issue in context.exception.issues))

    def test_malformed_json_matches_cli(self) -> None:
        handle = tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        )
        with handle:
            handle.write("{not json")
        path = Path(handle.name)
        try:
            with self.assertRaises(CaseValidationError) as context:
                Metron.from_file(path)
            completed, payload = cli_payload(str(path))
        finally:
            path.unlink()
        self.assertEqual(issue_codes(context.exception), {"invalid_json"})
        self.assertEqual(completed.returncode, 2)
        self.assertEqual(payload["errors"][0]["code"], "invalid_json")

    def test_missing_file_matches_cli(self) -> None:
        path = ROOT / "cases" / "does_not_exist.json"
        with self.assertRaises(CaseValidationError) as context:
            Metron.from_file(path)
        completed, payload = cli_payload(str(path))
        self.assertEqual(issue_codes(context.exception), {"file_not_found"})
        self.assertEqual(completed.returncode, 2)
        self.assertEqual(payload["errors"][0]["code"], "file_not_found")

    def test_unknown_field_is_rejected(self) -> None:
        document = json.loads(REFERENCE_CASE.read_text(encoding="utf-8"))
        document["units"] = "mm"
        with self.assertRaises(CaseValidationError) as context:
            Metron.from_dict(document)
        self.assertEqual(issue_codes(context.exception), {"unknown_field"})


class EnvelopeApiTests(unittest.TestCase):
    """``Metron.envelope()`` keeps the inline-only teaching policy on the facade."""

    def test_reference_envelope_matches_the_cli_payload(self) -> None:
        metron = Metron.from_file(REFERENCE_CASE)
        completed = run_cli("--envelope", str(REFERENCE_CASE))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(metron.envelope(), json.loads(completed.stdout))

    def test_reference_envelope_lists_one_row_per_pair(self) -> None:
        payload = Metron.from_file(REFERENCE_CASE).envelope()
        self.assertEqual(
            [row["thickness_mm"] for row in payload["limits"]], [3.0, 4.0, 5.0]
        )
        self.assertEqual(payload["limits"][1]["governing_constraint"], "deflection")

    def test_catalog_case_needs_an_explicit_catalog_first(self) -> None:
        with self.assertRaises(CaseValidationError) as context:
            Metron.from_file(WITHHELD_CASE).envelope()
        self.assertEqual(issue_codes(context.exception), {"catalog_required"})

    def test_supplying_the_catalog_unlocks_the_envelope(self) -> None:
        metron = Metron.from_file(WITHHELD_CASE, catalog=CATALOG)
        self.assertEqual(metron.report()["status"], "no_feasible_candidate")
        payload = metron.envelope()
        self.assertEqual(payload["mode"], "load_envelope")
        limit, = payload["limits"]
        self.assertEqual(limit["governing_constraint"], "lacks_applicable_evidence")
        self.assertIsNone(limit["yield_limit_n"])
        self.assertIsNone(limit["governing_limit_n"])
        self.assertIsNone(limit["load_reserve_ratio"])
        self.assertFalse(limit["passes"])
        self.assertEqual(limit["evidence_status"], "withheld")
        self.assertEqual(payload["summary"]["passing_pair_count"], 0)
        self.assertEqual(payload["summary"]["withheld_pair_count"], 1)

    def test_invalid_catalog_maps_to_invalid_catalog_issue(self) -> None:
        for catalog in (
            {"materials": [{"properties": [None]}]},
            ROOT / "metron" / "data" / "does-not-exist.json",
        ):
            with self.subTest(catalog=catalog):
                with self.assertRaises(CaseValidationError) as context:
                    Metron.from_file(WITHHELD_CASE, catalog=catalog).envelope()
                self.assertEqual(issue_codes(context.exception), {"invalid_catalog"})
                self.assertTrue(
                    all(issue.path == "$.catalog" for issue in context.exception.issues)
                )

    def test_catalog_backed_sheet_envelope_withholds_only_the_out_of_band_pair(self) -> None:
        payload = Metron.from_file(SHEET_CASE, catalog=CATALOG).envelope()
        statuses = {row["thickness_mm"]: row["evidence_status"] for row in payload["limits"]}
        self.assertEqual(statuses[6.35], "withheld")
        self.assertEqual(
            {status for thickness, status in statuses.items() if thickness != 6.35},
            {"catalog"},
        )
        self.assertEqual(payload["summary"]["withheld_pair_count"], 1)

    def test_report_still_carries_the_diagnostics_block(self) -> None:
        report = Metron.from_file(REFERENCE_CASE).report()
        self.assertEqual(report["schema_version"], "1.0")
        self.assertIn("diagnostics", report["candidates"][0])
        self.assertIn("slenderness_ratio", report["units"]["raw_output"])


if __name__ == "__main__":
    unittest.main()
