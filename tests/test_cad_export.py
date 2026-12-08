"""CAD export tests. Geometry checks run only where FreeCAD is importable."""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from hephaistos.cad import (
    NoSelectionError,
    export_case,
    main,
    read_step,
)
from metron.case import CaseValidationError

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "metron" / "data" / "materials_catalog.json"
REFERENCE_CASE = ROOT / "cases" / "support_arm_reference.json"
EXTRUSION_CASE = ROOT / "cases" / "support_arm_6061_t6_extrusion.json"
WITHHELD_CASE = ROOT / "cases" / "support_arm_6061_t6_10mm.json"


def freecad_available() -> bool:
    try:
        import FreeCAD  # noqa: F401
        import Part  # noqa: F401
    except ImportError:
        return False
    return True


class NoExportTests(unittest.TestCase):
    """These run in any interpreter: selection happens before FreeCAD."""

    def test_withheld_case_exports_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "cad"
            with self.assertRaises(NoSelectionError) as context:
                export_case(WITHHELD_CASE, catalog=CATALOG, output_dir=output)
            self.assertIn("lacks_applicable_evidence", str(context.exception))
            self.assertFalse(output.exists())

    def test_withheld_case_cli_reports_and_exits_one(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "cad"
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = main(
                    [str(WITHHELD_CASE), "--catalog", str(CATALOG), "--output", str(output)]
                )
            self.assertEqual(code, 1)
            self.assertIn("nothing was exported", stderr.getvalue())
            self.assertFalse(output.exists())

    def test_catalog_backed_case_without_catalog_is_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(CaseValidationError) as context:
                export_case(
                    EXTRUSION_CASE, output_dir=Path(directory) / "cad"
                )
            self.assertEqual(context.exception.issues[0].code, "catalog_required")


@unittest.skipUnless(freecad_available(), "FreeCAD is not importable in this interpreter")
class FreeCadExportTests(unittest.TestCase):
    CASE = REFERENCE_CASE

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.output = Path(self.directory.name) / "cad"

    def test_reference_case_exports_one_valid_solid(self) -> None:
        import FreeCAD

        fcstd_path, step_path = export_case(self.CASE, output_dir=self.output)
        self.assertTrue(fcstd_path.is_file())
        self.assertTrue(step_path.is_file())
        self.assertEqual(fcstd_path.suffix, ".FCStd")
        self.assertEqual(step_path.suffix, ".step")

        document = FreeCAD.openDocument(str(fcstd_path))
        try:
            arm = document.getObject("Arm")
            shape = arm.Shape
            self.assertTrue(shape.isValid())
            self.assertEqual(len(shape.Solids), 1)
            self.assertAlmostEqual(shape.Volume, 100.0 * 20.0 * 4.0, places=6)
            for actual, expected in (
                (shape.BoundBox.XLength, 100.0),
                (shape.BoundBox.YLength, 20.0),
                (shape.BoundBox.ZLength, 4.0),
            ):
                self.assertAlmostEqual(actual, expected, places=6)
        finally:
            FreeCAD.closeDocument(document.Name)

        step_shape = read_step(step_path)
        self.assertEqual(len(step_shape.Solids), 1)
        self.assertAlmostEqual(step_shape.Volume, 100.0 * 20.0 * 4.0, places=6)
        for actual, expected in (
            (step_shape.BoundBox.XLength, 100.0),
            (step_shape.BoundBox.YLength, 20.0),
            (step_shape.BoundBox.ZLength, 4.0),
        ):
            self.assertAlmostEqual(actual, expected, places=6)

    def test_editing_thickness_in_the_native_file_recomputes(self) -> None:
        import FreeCAD

        fcstd_path, _ = export_case(self.CASE, output_dir=self.output)
        document = FreeCAD.openDocument(str(fcstd_path))
        try:
            arm = document.getObject("Arm")
            arm.Height = 5.0
            document.recompute()
            self.assertAlmostEqual(arm.Shape.Volume, 100.0 * 20.0 * 5.0, places=6)
            self.assertAlmostEqual(arm.Shape.BoundBox.ZLength, 5.0, places=6)
        finally:
            FreeCAD.closeDocument(document.Name)

    def test_exported_dimensions_follow_the_case(self) -> None:
        import FreeCAD

        fcstd_path, _ = export_case(
            EXTRUSION_CASE, catalog=CATALOG, output_dir=self.output
        )
        document = FreeCAD.openDocument(str(fcstd_path))
        try:
            arm = document.getObject("Arm")
            self.assertAlmostEqual(arm.Shape.BoundBox.XLength, 100.0, places=6)
            self.assertAlmostEqual(arm.Shape.BoundBox.YLength, 20.0, places=6)
            self.assertAlmostEqual(arm.Shape.BoundBox.ZLength, 4.0, places=6)
        finally:
            FreeCAD.closeDocument(document.Name)


if __name__ == "__main__":
    unittest.main()
