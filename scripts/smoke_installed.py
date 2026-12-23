"""Smoke-test an installed Hephaistos wheel from outside the checkout.

Usage: python scripts/smoke_installed.py CASE.json [--release-cases CASES_DIR]

Checks the public API, the packaged material catalog, the Markdown report
renderer and the load-envelope interface. Writes result.json and report.md
into the current directory.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from importlib import metadata, resources
from pathlib import Path
from tempfile import TemporaryDirectory

import hephaistos
import metron
import metron.envelope
from hephaistos import Metron, __version__
from metron.report_markdown import render_markdown


def check_installed_modules() -> None:
    """Fail clearly if an import resolves from the checkout rather than the wheel."""
    site = Path(
        str(metadata.distribution("hephaistos-metron").locate_file(""))
    ).resolve()
    for module in (hephaistos, metron, metron.envelope):
        module_path = Path(module.__file__).resolve()
        assert module_path.is_relative_to(site), (
            f"{module.__name__} resolved to {module_path}, outside installed site "
            f"packages {site}"
        )
    print("Installed package paths OK: hephaistos, metron and metron.envelope")


def check_cli_case(
    case: Path,
    temporary: Path,
    exit_code: int,
    status: str,
    report_lines: tuple[str, ...],
    catalog: Path | None = None,
) -> dict:
    command = [sys.executable, "-I", "-X", "utf8", "-m", "metron", str(case)]
    if catalog is not None:
        command.extend(["--catalog", str(catalog)])
    run = subprocess.run(command, capture_output=True, encoding="utf-8", check=False)
    assert run.returncode == exit_code, (case.name, run.returncode, run.stdout, run.stderr)
    result = json.loads(run.stdout)
    assert result["status"] == status, (case.name, result)

    result_path = temporary / f"{case.stem}-result.json"
    report_path = temporary / f"{case.stem}-report.md"
    result_path.write_text(run.stdout, encoding="utf-8")
    subprocess.run(
        [
            sys.executable, "-I", "-X", "utf8", "-m", "metron.report_markdown",
            str(result_path), "-o", str(report_path),
        ],
        check=True,
    )
    report = report_path.read_text(encoding="utf-8")
    for line in report_lines:
        assert line in report, (case.name, line)
    print(f"{case.name}: {status} (exit {exit_code}), Markdown report OK")
    return result


def check_envelope_case(
    case: Path,
    exit_code: int,
    passing: int,
    withheld: int,
    catalog: Path | None = None,
) -> dict:
    command = [
        sys.executable, "-I", "-X", "utf8", "-m", "metron", "--envelope", str(case),
    ]
    if catalog is not None:
        command.extend(["--catalog", str(catalog)])
    run = subprocess.run(command, capture_output=True, encoding="utf-8", check=False)
    assert run.returncode == exit_code, (case.name, run.returncode, run.stdout, run.stderr)
    envelope = json.loads(run.stdout)
    assert envelope["schema_version"] == "1.0", envelope["schema_version"]
    assert envelope["mode"] == "load_envelope", envelope["mode"]
    summary = envelope["summary"]
    assert summary["passing_pair_count"] == passing, (case.name, summary)
    assert summary["withheld_pair_count"] == withheld, (case.name, summary)
    limits = envelope["limits"]
    assert len(limits) == summary["evaluated_count"], (case.name, len(limits), summary)
    for pair in limits:
        assert {
            "slenderness_ratio",
            "slender_beam_applicable",
            "self_weight_n",
            "self_weight_tip_deflection_mm",
        } <= set(pair["diagnostics"]), (case.name, pair["diagnostics"])
    print(
        f"{case.name}: envelope OK ({passing} passing, {withheld} withheld, "
        f"exit {exit_code})"
    )
    return envelope


def check_release_cases(cases: Path, catalog: dict) -> None:
    reference = cases / "support_arm_reference.json"
    with TemporaryDirectory(prefix="metron-release-") as directory:
        temporary = Path(directory)
        catalog_path = temporary / "packaged-catalog.json"
        catalog_path.write_text(json.dumps(catalog), encoding="utf-8")

        feasible = check_cli_case(
            reference, temporary, 0, "feasible",
            ("**Decision:** selected", "**Governing constraint (numerical):**"),
        )
        selected = feasible["selection"]["selected"]
        assert (selected["thickness_mm_display"], selected["mass_g_display"]) == (
            "4", "21.6",
        ), selected

        case = json.loads(reference.read_text(encoding="utf-8"))
        case["stock_thicknesses_mm"] = [3]
        deflection_case = temporary / "deflection-rejection.json"
        deflection_case.write_text(json.dumps(case), encoding="utf-8")
        rejected = check_cli_case(
            deflection_case, temporary, 1, "no_feasible_candidate",
            ("tip deflection (`tip_deflection`)", "**Yield-evidence eligibility:** eligible"),
        )
        assert rejected["selection"]["selected"] is None
        assert [reason["code"] for reason in rejected["candidates"][0]["rejection_reasons"]] == [
            "tip_deflection_exceeds_limit",
        ], rejected

        withheld_case = cases / "support_arm_withheld_10mm.json"
        withheld = check_cli_case(
            withheld_case, temporary, 1, "no_feasible_candidate",
            (
                "**Governing constraint (numerical):** yield safety factor",
                "**Yield-evidence eligibility:** no applicable yield record",
            ),
            catalog=catalog_path,
        )
        assert withheld["selection"]["selected"] is None
        candidate = withheld["candidates"][0]
        assert [reason["code"] for reason in candidate["rejection_reasons"]] == [
            "lacks_applicable_evidence",
        ], withheld
        assert candidate["checks"]["tip_deflection"]["passes"]
        assert candidate["checks"]["yield_safety"]["passes"]

        passing_envelope = check_envelope_case(reference, 0, 2, 0)
        assert passing_envelope["case_id"] == "support-arm-reference", passing_envelope["case_id"]
        assert {pair["evidence_status"] for pair in passing_envelope["limits"]} == {"inline"}

        withheld_envelope = check_envelope_case(
            withheld_case, 1, 0, 1, catalog=catalog_path,
        )
        withheld_pair = withheld_envelope["limits"][0]
        assert withheld_pair["evidence_status"] == "withheld", withheld_pair
        assert withheld_pair["yield_limit_n"] is None, withheld_pair

        api_envelope = Metron.from_file(reference).envelope()
        assert api_envelope["summary"] == passing_envelope["summary"], api_envelope["summary"]
        assert api_envelope["limits"] == passing_envelope["limits"], api_envelope

        withheld_api_envelope = Metron.from_file(
            withheld_case, catalog=catalog_path
        ).envelope()
        assert withheld_api_envelope["summary"] == withheld_envelope["summary"], (
            withheld_api_envelope["summary"]
        )
        assert withheld_api_envelope["limits"] == withheld_envelope["limits"], (
            withheld_api_envelope
        )
        print(
            "Python API envelope matches the installed CLI envelope for inline and "
            "catalog-backed cases"
        )

        case["beam"]["width_mm"] = 0
        invalid_case = temporary / "invalid-width.json"
        invalid_case.write_text(json.dumps(case), encoding="utf-8")
        invalid = check_cli_case(
            invalid_case, temporary, 2, "invalid_input",
            ("## Validation errors", "`$.beam.width_mm`", "`not_positive`"),
        )
        assert any(
            error["path"] == "$.beam.width_mm" and error["code"] == "not_positive"
            for error in invalid["errors"]
        ), invalid


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("case", type=Path)
    parser.add_argument(
        "--release-cases",
        type=Path,
        metavar="CASES_DIR",
        help="also verify the installed CLI, report generator and UQ stock selection",
    )
    arguments = parser.parse_args(argv)

    catalog_resource = resources.files("metron").joinpath("data/materials_catalog.json")
    catalog = json.loads(catalog_resource.read_text(encoding="utf-8"))
    assert catalog["materials"], "packaged catalog is empty"

    result = Metron.from_file(arguments.case, catalog=catalog).report()
    assert result["status"] == "feasible", result["status"]
    assert result["selection"]["selected"] is not None

    assert metadata.version("hephaistos-metron") == __version__ == result["tool_version"]
    check_installed_modules()
    assert "hephaistos.uq" not in sys.modules, "UQ should be opt-in"
    markdown = render_markdown(result)
    assert f"| Tool | metron {__version__} |" in markdown
    assert "Governing constraint (numerical)" in markdown

    Path("result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    Path("report.md").write_text(markdown, encoding="utf-8", newline="\n")
    print(
        f"hephaistos {__version__}: API, packaged catalog and Markdown report OK "
        f"({result['selection']['selected']['material_id']} at "
        f"{result['selection']['selected']['thickness_mm_display']} mm)"
    )
    if arguments.release_cases is not None:
        check_release_cases(arguments.release_cases, catalog)
        from hephaistos.uq import Variation, select_stock

        model = Metron.from_file(arguments.release_cases / "support_arm_material_choice.json")
        variation = Variation(thickness=.05, modulus=.05, load=.10)
        for target, expected in [(.95, "SYN-LD-02"), (.99, "SYN-AL-01")]:
            selected = select_stock(model, variation, target)
            assert selected is not None and selected.material_id == expected, selected
        print("Installed UQ stock selection OK at 95% and 99%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
