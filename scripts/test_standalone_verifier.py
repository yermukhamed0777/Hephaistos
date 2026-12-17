"""Offline regression tests for the standalone example verifier."""
import csv
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import verify_standalone_example as verify


class VerifierTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.reference = verify.DEFAULT_EXAMPLE / "results"
        self.copy = shutil.copytree(self.reference, self.root / "outputs")

    def check_rejection(self, message, *, repeat=None):
        errors, _ = verify.compare_outputs(
            self.copy if repeat is None else self.reference, self.reference, repeat
        )
        self.assertIn(message, "\n".join(map(str, errors)))

    def test_csv_controls(self):
        for name, key, column, value in [
            ("selection", (6,), "nominal_mass_g", "14.5"),
            ("reliability", (10, .99), "material_id", "SYN-LD-02"),
            ("selection", (10,), "material_id", "OTHER"),
            ("reliability", (22, .9), "mass_penalty_percent", ""),
            ("selection", (22,), "yield_utilization", "garbage"),
        ]:
            with self.subTest(key=key, column=column):
                filename = name + "-summary.csv"
                fields, rows = verify.read_csv(self.reference / filename)
                row = next(r for r in rows if tuple(float(r[k]) for k in fields[:len(key)]) == key)
                self.assertNotEqual(row[column], value)
                row[column] = value
                path = self.copy / filename
                with path.open("w", newline="", encoding="utf-8") as stream:
                    writer = csv.DictWriter(stream, fields)
                    writer.writeheader()
                    writer.writerows(rows)
                self.check_rejection(column)
                shutil.copyfile(self.reference / filename, path)

    def test_extra_csv_field(self):
        path = self.copy / "selection-summary.csv"
        lines = path.read_text(encoding="utf-8").splitlines()
        lines[1] += ",extra"
        path.write_text("\n".join(lines), encoding="utf-8")
        self.check_rejection("wrong field count")

    def test_missing_and_malformed_svg(self):
        svg = self.copy / "mass-vs-load.svg"
        svg.unlink()
        self.check_rejection("missing from generated")
        svg.write_text("<svg>", encoding="utf-8")
        self.check_rejection("invalid XML")

    def test_repeat_must_be_byte_identical(self):
        with (self.copy / "mass-vs-load.svg").open("ab") as stream:
            stream.write(b"\n")
        self.check_rejection("repeated generations differ", repeat=self.copy)

    def test_wrong_pin(self):
        path = self.root / "requirements.txt"
        path.write_text("hephaistos-metron==0.1.0", encoding="utf-8")
        with self.assertRaises(verify.HarnessError):
            verify.parse_pin(path)

    def test_discovery_alone_is_insufficient(self):
        module = self.root / "test_study.py"
        module.write_text("""
import unittest
class StudyRegressionTests(unittest.TestCase):
    def test_first(self):
        pass
    def test_second(self):
        pass
class Partial(unittest.TestSuite):
    def run(self, result):
        list(self)[0].run(result)
def load_tests(loader, tests, pattern):
    return Partial(loader.loadTestsFromTestCase(StudyRegressionTests))
""", encoding="utf-8")
        errors, counts, payload = verify.run_suite(Path(sys.executable), module, self.root)
        self.assertEqual(payload["tests_run"], 1)
        self.assertEqual(counts["StudyRegressionTests"], 1)
        self.assertTrue(any("missing named" in str(e) for e in errors))


if __name__ == "__main__":
    unittest.main()
