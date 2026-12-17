"""Installed-wheel portability checks for paths, Unicode and line endings.

These tests run against an installed package outside the source checkout. They
skip in the source-only CI jobs so unit-test runs do not depend on an editable
install; the portability jobs install a freshly built development wheel and
execute this file through ``scripts/run_portability_tests.py`` with an isolated
interpreter. The direct entry point is also executable for manual runs.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "cases" / "support_arm_reference.json"
MATERIAL_ID = "SYN-ÅL-01"


def installed_outside_checkout() -> bool:
    try:
        import metron
    except ImportError:
        return False
    module = Path(metron.__file__).resolve()
    return not module.is_relative_to(ROOT)


@unittest.skipUnless(
    installed_outside_checkout(),
    "requires an installed wheel outside the source checkout",
)
class PortableCliTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="metron portable ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.work = self.root / "run ä space"
        self.work.mkdir()

    def run_command(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", "-X", "utf8", *arguments],
            cwd=self.work,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def write_case(self, label: str, newline: str) -> Path:
        document = json.loads(REFERENCE.read_text(encoding="utf-8"))
        document["materials"][0]["id"] = MATERIAL_ID
        path = self.work / f"case {label} ü.json"
        with path.open("w", encoding="utf-8", newline=newline) as handle:
            json.dump(document, handle, ensure_ascii=False, indent=2)
        return path

    def test_unicode_identifier_and_line_endings_survive_installed_cli(self) -> None:
        results = {}
        for label, newline in (("LF", "\n"), ("CRLF", "\r\n")):
            case = self.write_case(label, newline)
            if label == "CRLF":
                self.assertIn(b"\r\n", case.read_bytes())

            result_path = self.work / f"result {label}.json"
            cli = self.run_command("-m", "metron", str(case))
            self.assertEqual(cli.returncode, 0, cli.stderr)
            result_path.write_text(cli.stdout, encoding="utf-8", newline="\n")
            result = json.loads(cli.stdout)
            self.assertEqual(result["status"], "feasible")

            selected = result["selection"]["selected"]
            self.assertEqual(selected["material_id"], MATERIAL_ID)
            self.assertEqual(selected["thickness_m"], 0.004)
            self.assertAlmostEqual(selected["mass_kg"], 0.0216, places=12)
            results[label] = result

            report_path = self.work / f"report {label}.md"
            report = self.run_command(
                "-m", "metron.report_markdown",
                str(result_path), "-o", str(report_path),
            )
            self.assertEqual(report.returncode, 0, report.stderr)
            text = report_path.read_text(encoding="utf-8")
            self.assertIn(MATERIAL_ID, text)
            self.assertIn("| Tool | metron", text)

        self.assertEqual(
            results["LF"]["selection"]["selected"],
            results["CRLF"]["selection"]["selected"],
        )

    def test_imports_resolve_from_installed_distribution(self) -> None:
        probe = (
            "import sys, hephaistos, metron, metron.envelope\n"
            "print(hephaistos.__file__)\n"
            "print(metron.__file__)\n"
            "print(metron.envelope.__file__)\n"
            "print(sys.prefix)\n"
        )
        completed = self.run_command("-c", probe)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        lines = completed.stdout.splitlines()
        prefix = Path(lines[-1]).resolve()
        for module_path in lines[:-1]:
            self.assertTrue(
                Path(module_path).resolve().is_relative_to(prefix),
                (module_path, prefix),
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
