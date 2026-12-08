"""Export one selected Metron cantilever candidate as FreeCAD geometry.

FreeCAD is optional for the rest of Hephaistos: it is imported only when
geometry is actually built. Run this command with FreeCAD's bundled Python
(see ``docs/cad-export.md``).

    python -m hephaistos.cad CASE_FILE --catalog CATALOG --output DIR
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path
from typing import Any, Sequence

from metron.case import CaseValidationError

from .api import Metron


class NoSelectionError(RuntimeError):
    """No supplied candidate met every constraint and evidence gate."""


class CadUnavailableError(RuntimeError):
    """FreeCAD is not importable in this interpreter."""


def _freecad() -> tuple[Any, Any]:
    try:
        import FreeCAD
        import Part
    except ImportError as exc:  # pragma: no cover - depends on the interpreter
        raise CadUnavailableError(
            "FreeCAD is required for CAD export. Run this command with FreeCAD's "
            "bundled Python; see docs/cad-export.md."
        ) from exc
    return FreeCAD, Part


def build_arm_document(
    length_mm: float,
    width_mm: float,
    thickness_mm: float,
    label: str = "Support arm",
) -> tuple[Any, Any]:
    """Create a parametric box: span along x, width along y, thickness along z.

    Thickness is the bending direction, matching the Metron load convention
    (a downward tip load along -z). The returned document and box object are
    editable in FreeCAD and recompute from their Length/Width/Height.
    """
    FreeCAD, _ = _freecad()
    document = FreeCAD.newDocument("MetronCantilever")
    try:
        arm = document.addObject("Part::Box", "Arm")
        arm.Label = label
        arm.Length = length_mm
        arm.Width = width_mm
        arm.Height = thickness_mm
        document.recompute()
        expected_volume = length_mm * width_mm * thickness_mm
        if not arm.Shape.isValid() or not math.isclose(arm.Shape.Volume, expected_volume):
            raise RuntimeError("FreeCAD did not produce the expected solid.")
    except Exception:
        FreeCAD.closeDocument(document.Name)
        raise
    return document, arm


def export_step(arm: Any, path: Path) -> None:
    """Write one STEP file for the arm solid."""
    _, Part = _freecad()
    Part.export([arm], str(path))


def read_step(path: Path) -> Any:
    """Reimport a STEP file as a Part shape."""
    _, Part = _freecad()
    shape = Part.Shape()
    shape.read(str(path))
    return shape


def _safe_name(case_id: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", case_id).strip("._")
    return name or "cantilever"


def export_case(
    case_path: str | Path,
    *,
    catalog: str | Path | dict[str, Any] | None = None,
    output_dir: str | Path,
) -> tuple[Path, Path]:
    """Export the selected candidate of one case as .FCStd and .step.

    Selection happens before FreeCAD is imported or any file is created, so a
    case with no qualifying candidate raises :class:`NoSelectionError` and
    leaves the output directory untouched. Existing target files are never
    overwritten: :class:`FileExistsError` is raised before anything is written.
    A failed export removes only the files and directory it created.
    """
    metron = Metron.from_file(case_path, catalog=catalog)
    evaluation = metron.evaluate()
    selected = evaluation.selected
    if selected is None:
        failed = [
            code
            for candidate in evaluation.candidates
            for code in candidate.rejection_codes
        ]
        raise NoSelectionError(
            f"No candidate qualified for case {metron.case.case_id!r}; "
            f"nothing was exported. Rejections: {', '.join(sorted(set(failed))) or 'none'}."
        )

    output = Path(output_dir)
    stem = _safe_name(metron.case.case_id)
    fcstd_path = output / f"{stem}.FCStd"
    step_path = output / f"{stem}.step"
    targets = (fcstd_path, step_path)

    existing = [path for path in targets if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing export file(s): "
            + ", ".join(str(path) for path in existing)
            + ". Remove them or choose another --output directory."
        )

    FreeCAD, _ = _freecad()
    created_directory = not output.exists()
    output.mkdir(parents=True, exist_ok=True)

    thickness_mm = selected.thickness_m * 1000
    document = None
    try:
        document, arm = build_arm_document(
            metron.case.beam.length_m * 1000,
            metron.case.beam.width_m * 1000,
            thickness_mm,
            label=f"{selected.material.material_id} {thickness_mm:g} mm",
        )
        document.saveAs(str(fcstd_path))
        export_step(arm, step_path)
    except Exception:
        # Neither target existed before this run, so anything at these paths
        # now was created by this run and is safe to remove.
        for path in targets:
            path.unlink(missing_ok=True)
        if created_directory:
            try:
                output.rmdir()
            except OSError:
                pass
        raise
    finally:
        if document is not None:
            FreeCAD.closeDocument(document.Name)
    return fcstd_path, step_path


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="metron-export",
        description=(
            "Select the lightest qualifying Metron candidate and export it as an "
            "editable parametric FreeCAD document and a STEP file."
        ),
    )
    parser.add_argument("case_file", help="path to a Metron JSON case file")
    parser.add_argument(
        "--catalog",
        help="path to a materials catalog JSON file (required for cases with catalog IDs)",
    )
    parser.add_argument(
        "-o", "--output",
        default="cad-output",
        help="directory for the .FCStd and .step files (default: cad-output)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        fcstd_path, step_path = export_case(
            args.case_file, catalog=args.catalog, output_dir=args.output
        )
    except CaseValidationError as exc:
        for issue in exc.issues:
            print(f"metron-export: {issue.path}: {issue.code}: {issue.message}", file=sys.stderr)
        return 2
    except NoSelectionError as exc:
        print(f"metron-export: {exc}", file=sys.stderr)
        return 1
    except FileExistsError as exc:
        print(f"metron-export: {exc}", file=sys.stderr)
        return 2
    except (CadUnavailableError, RuntimeError) as exc:
        print(f"metron-export: {exc}", file=sys.stderr)
        return 2
    print(f"Wrote {fcstd_path}")
    print(f"Wrote {step_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
