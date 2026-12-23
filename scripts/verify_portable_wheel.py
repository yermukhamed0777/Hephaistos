"""Build a development wheel and verify it in a clean, isolated environment.

Usage: python scripts/verify_portable_wheel.py [--dist-dir DIST] [--cases CASES]

The helper is deliberately standard-library only: it builds a wheel from the
current checkout, installs exactly that wheel into a fresh virtual environment,
and runs the installed CLI smoke test, the load-envelope CLI and the portable
CLI regression tests from a working directory outside the checkout. The
portability suite is executed through ``run_portability_tests.py``, which uses
structured unittest results and fails on zero-test, skipped, failed or erroring
runs. It does not install a published PyPI release.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

CHECKOUT = Path(__file__).resolve().parents[1]


def python_in(venv: Path) -> Path:
    candidate = venv / ("Scripts" if os.name == "nt" else "bin") / (
        "python.exe" if os.name == "nt" else "python"
    )
    if not candidate.is_file():
        raise AssertionError(f"virtual-environment interpreter not found: {candidate}")
    return candidate


def run(
    command: list[str],
    *,
    cwd: Path,
    label: str,
    show_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if completed.returncode != 0:
        print(f"FAILED: {label}", file=sys.stderr)
        print(completed.stdout, file=sys.stderr)
        print(completed.stderr, file=sys.stderr)
        raise SystemExit(completed.returncode)
    if show_output:
        print(completed.stdout, end="")
    return completed


def build_wheel(dist_dir: Path) -> Path:
    dist_dir.mkdir(parents=True, exist_ok=False)
    run(
        [sys.executable, "-m", "build", "--wheel", "--outdir", str(dist_dir)],
        cwd=CHECKOUT,
        label="wheel build",
    )
    wheels = sorted(dist_dir.glob("*.whl"))
    if len(wheels) != 1:
        raise AssertionError(
            f"expected exactly one wheel in {dist_dir}, found {len(wheels)}: "
            f"{[item.name for item in wheels]}"
        )
    return wheels[0]


def verify_wheel_contents(wheel: Path) -> None:
    required = {
        "metron/envelope.py",
        "metron/data/materials_catalog.json",
    }
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
    missing = required - names
    if missing:
        raise AssertionError(
            f"wheel {wheel.name} omits required packaged files: {sorted(missing)}"
        )
    print(f"Wheel contents OK: {wheel.name} includes metron.envelope and the catalog")


def check_import_paths(venv_python: Path, temporary: Path) -> None:
    probe = (
        "import sys, hephaistos, metron, metron.envelope\n"
        "print(hephaistos.__file__)\n"
        "print(metron.__file__)\n"
        "print(metron.envelope.__file__)\n"
        "print(sys.prefix)\n"
    )
    completed = run(
        [str(venv_python), "-I", "-c", probe],
        cwd=temporary,
        label="installed import paths",
    )
    lines = completed.stdout.splitlines()
    prefix = Path(lines[-1]).resolve()
    for module_path in lines[:-1]:
        if not Path(module_path).resolve().is_relative_to(prefix):
            raise AssertionError(
                f"import resolved outside the virtual environment: {module_path} "
                f"not under {prefix}"
            )
    print("Installed import paths OK")


def read_envelope(stdout: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(stdout, newline="")))


def check_envelope_reference(
    reference: Path,
    temporary: Path,
    venv_python: Path,
) -> None:
    completed = run(
        [
            str(venv_python), "-I", "-m", "metron.envelope", str(reference),
        ],
        cwd=temporary,
        label="envelope reference",
    )
    rows = read_envelope(completed.stdout)
    thicknesses = {float(row["thickness_mm"]) for row in rows}
    if len(rows) != 3 or thicknesses != {3.0, 4.0, 5.0}:
        raise AssertionError(f"unexpected thickness set: {sorted(thicknesses)}")
    row = next((item for item in rows if float(item["thickness_mm"]) == 4.0), None)
    if row is None:
        raise AssertionError("4 mm reference row is missing from the envelope CSV")
    checks = {
        "mass_g": 21.6,
        "deflection_limit_n": 11.2,
        "yield_limit_n": 40.0,
        "load_reserve_ratio": 1.12,
    }
    for field, expected in checks.items():
        actual = float(row[field])
        if not math.isclose(actual, expected, rel_tol=1e-6, abs_tol=1e-6):
            raise AssertionError(
                f"4 mm envelope {field}={actual!r}, expected {expected!r}"
            )
    if row["governing_constraint"] != "deflection":
        raise AssertionError(
            f"unexpected governing constraint: {row['governing_constraint']!r}"
        )
    print("Installed envelope CLI OK: 3 stock rows; 4 mm mass 21.6 g, "
          "deflection limit 11.2 N, yield limit 40 N, reserve 1.12, governing deflection")


def check_envelope_withheld(
    withheld: Path,
    temporary: Path,
    venv_python: Path,
) -> None:
    completed = subprocess.run(
        [
            str(venv_python), "-I", "-m", "metron.envelope", str(withheld),
        ],
        cwd=temporary,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if completed.returncode != 2:
        raise AssertionError(
            f"withheld envelope expected exit 2, got {completed.returncode}: "
            f"{completed.stderr!r}"
        )
    if completed.stdout != "":
        raise AssertionError("withheld envelope wrote partial CSV to stdout")
    if "Supply its catalog" not in completed.stderr or "Traceback" in completed.stderr:
        raise AssertionError(
            "withheld envelope diagnostic is missing or contains a traceback: "
            f"{completed.stderr!r}"
        )
    if list(temporary.glob("*.csv")):
        raise AssertionError("withheld envelope left a partial CSV behind")
    print("Installed envelope withheld case OK: exit 2, empty stdout, clear diagnostic")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dist-dir", type=Path, default=Path("dist"))
    parser.add_argument("--cases", type=Path, default=Path("cases"))
    arguments = parser.parse_args(argv)

    cases = arguments.cases.resolve()
    if not cases.is_dir():
        raise AssertionError(f"cases directory not found: {cases}")
    reference = cases / "support_arm_reference.json"
    withheld = cases / "support_arm_withheld_10mm.json"
    for path in (reference, withheld):
        if not path.is_file():
            raise AssertionError(f"missing case: {path}")

    # The caller owns the output directory. Only clean up our private staging area.
    output = arguments.dist_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output, prefix="wheel-check-") as staging:
        wheel = build_wheel(Path(staging) / "dist")
        verify_wheel_contents(wheel)
        # Keep the wheel available until the isolated installation finishes.
        verify_install(wheel, cases, reference, withheld)
    return 0


def verify_install(wheel: Path, cases: Path, reference: Path, withheld: Path) -> None:

    with tempfile.TemporaryDirectory(prefix="metron-portable-") as directory:
        temporary = Path(directory)
        venv = temporary / "venv"
        run(
            [sys.executable, "-m", "venv", str(venv)],
            cwd=temporary,
            label="virtual environment",
        )
        venv_python = python_in(venv)

        run(
            [str(venv_python), "-m", "pip", "install",
             "--disable-pip-version-check", str(wheel)],
            cwd=temporary,
            label="wheel install",
        )
        run(
            [str(venv_python), "-m", "pip", "check"],
            cwd=temporary,
            label="pip check",
        )
        print("Clean installation and pip check OK")

        check_import_paths(venv_python, temporary)

        run(
            [
                str(venv_python), "-I",
                str(CHECKOUT / "scripts" / "smoke_installed.py"),
                str(reference),
                "--release-cases", str(cases),
            ],
            cwd=temporary,
            label="installed-package smoke",
        )

        check_envelope_reference(reference, temporary, venv_python)
        check_envelope_withheld(withheld, temporary, venv_python)

        run(
            [
                str(venv_python),
                "-I",
                str(CHECKOUT / "scripts" / "run_portability_tests.py"),
                "--test-file",
                str(CHECKOUT / "tests" / "test_portability.py"),
                "--checkout",
                str(CHECKOUT),
                "--prefix",
                str(venv),
                "--min-tests",
                "2",
            ],
            cwd=temporary,
            label="portable CLI tests",
            show_output=True,
        )

    print(f"Portable wheel verification OK: {wheel.name}")


if __name__ == "__main__":
    raise SystemExit(main())