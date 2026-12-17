#!/usr/bin/env python3
"""Robocon sensor mount: material selection under uncertainty.

This is a standalone downstream consumer of the published
``hephaistos-metron`` 0.2.0 package.  It reads a bundled case, constructs
one independent case per load scenario, asks Metron for the deterministic
minimum-mass selection, asks the integrated uncertainty model for the
reliability-qualified stock at each target, and writes CSV/Markdown/SVG
outputs.

The example intentionally contains no repository-specific imports.  It can
be copied outside the Hephaistos checkout and run against the PyPI release.
"""

from __future__ import annotations

import argparse
import copy
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence
from xml.sax.saxutils import escape

from hephaistos import Metron
from hephaistos.uq import Variation, designs, select_stock

DEFAULT_CASE = Path(__file__).resolve().with_name("case.json")
DEFAULT_OUTPUT = Path(__file__).resolve().with_name("results")
DEFAULT_LOADS = (6.0, 10.0, 14.0, 22.0)
DEFAULT_TARGETS = (0.90, 0.95, 0.99, 0.999)
VARIATION = Variation(thickness=0.05, modulus=0.05, load=0.10)

SELECTION_FIELDS = [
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

RELIABILITY_FIELDS = [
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


class StudyInputError(ValueError):
    """Raised when the bundled case or command-line input is invalid."""


def _na(value: Any) -> Any:
    """Return an explicit non-numeric marker for unavailable comparisons."""

    return "not_applicable" if value is None else value


def load_case(path: Path) -> dict[str, Any]:
    """Load and structurally validate the bundled JSON case."""

    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise StudyInputError(f"cannot read case file {path}: {exc}") from exc
    try:
        case = json.loads(text)
    except json.JSONDecodeError as exc:
        raise StudyInputError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(case, dict):
        raise StudyInputError("case root must be a JSON object")
    return case


def validate_case(case: dict[str, Any]) -> None:
    """Validate the fields this example depends on and the Metron schema."""

    if not isinstance(case.get("beam"), dict):
        raise StudyInputError("case must contain a 'beam' object")
    if not isinstance(case.get("constraints"), dict):
        raise StudyInputError("case must contain a 'constraints' object")
    stock = case.get("stock_thicknesses_mm")
    if not isinstance(stock, list) or not stock:
        raise StudyInputError("'stock_thicknesses_mm' must be a non-empty list")
    materials = case.get("materials")
    if not isinstance(materials, list) or not materials:
        raise StudyInputError("'materials' must be a non-empty list")
    for material in materials:
        if not isinstance(material, dict):
            raise StudyInputError("each material must be a JSON object")
        if "catalog_id" in material:
            raise StudyInputError(
                "UQ requires inline materials; catalog_id records are not supported"
            )
    # Let the published schema/units validation produce the authoritative error.
    try:
        Metron.from_dict(case)
    except Exception as exc:  # input boundary: surface a clean study error
        raise StudyInputError(f"invalid Metron case: {exc}") from exc


def build_model(base: dict[str, Any], load_n: float) -> Metron:
    """Return a deep-copied model for one tip load without mutating the base."""

    if not math.isfinite(load_n) or load_n <= 0.0:
        raise StudyInputError("tip load must be a finite positive number")
    case = copy.deepcopy(base)
    case["beam"]["tip_force_n"] = load_n
    try:
        return Metron.from_dict(case)
    except Exception as exc:
        raise StudyInputError(f"invalid case at {load_n} N: {exc}") from exc


def _design_for(
    designs_list: Sequence[Any], material_id: str, thickness_m: float
) -> Any:
    """Find the uncertainty Design object for a deterministic candidate."""

    target_thickness_mm = round(thickness_m * 1000.0, 9)
    for design in designs_list:
        if design.material_id == material_id and round(
            design.thickness_mm, 9
        ) == target_thickness_mm:
            return design
    raise StudyInputError(
        f"internal error: no reliability design for {material_id} "
        f"at {target_thickness_mm} mm"
    )


def _candidate_payload(candidate: Any) -> dict[str, Any]:
    """Convert a deterministic CandidateResult to report/CSV primitives."""

    return {
        "material_id": candidate.material.material_id,
        "material_name": candidate.material.name,
        "thickness_mm": candidate.thickness_m * 1000.0,
        "nominal_mass_g": candidate.mass_kg * 1000.0,
        "predicted_tip_deflection_mm": candidate.tip_deflection_m * 1000.0,
        "maximum_bending_stress_mpa": candidate.max_bending_stress_pa / 1.0e6,
        "yield_safety_factor": candidate.yield_safety_factor,
        "governing_constraint": candidate.governing_constraint,
        "deflection_utilization": candidate.deflection_utilization,
        "yield_utilization": candidate.yield_utilization,
        "deflection_passes": candidate.deflection_passes,
        "yield_passes": candidate.yield_passes,
        "rejection_codes": "; ".join(candidate.rejection_codes),
    }


def _deterministic_row(
    load_n: float,
    selected: Any,
    design: Any | None,
) -> dict[str, Any]:
    """Build the deterministic selection-summary row for one load."""

    if selected is None:
        return {
            "scenario_load_n": load_n,
            "status": "no_feasible_candidate",
            "material_id": None,
            "material_name": None,
            "thickness_mm": None,
            "nominal_mass_g": None,
            "predicted_tip_deflection_mm": None,
            "maximum_bending_stress_mpa": None,
            "yield_safety_factor": None,
            "governing_constraint": None,
            "deflection_utilization": None,
            "yield_utilization": None,
            "reliability_of_selected_nominal_design": None,
            "failure_probability": None,
            "note": (
                "No supplied material/thickness pair satisfies both constraints. "
                "The candidate screen, when present, shows why. No zero or "
                "placeholder mass/thickness is substituted."
            ),
        }

    reliability = design.reliability(VARIATION) if design is not None else None
    if reliability is None:
        raise StudyInputError(
            f"internal error: no reliability design for selected candidate "
            f"at {load_n} N"
        )
    return {
        "scenario_load_n": load_n,
        "status": "feasible",
        **_candidate_payload(selected),
        "reliability_of_selected_nominal_design": reliability,
        "failure_probability": 1.0 - reliability,
        "note": "",
    }


def _reliability_row(
    load_n: float,
    target: float,
    chosen: Any | None,
    deterministic_mass_g: float | None,
    material_names: dict[str, str],
    variation: Variation,
) -> dict[str, Any]:
    """Build one reliability-target row, including explicit no-stock outcomes."""

    if chosen is None:
        if deterministic_mass_g is None:
            note = (
                "No deterministic candidate and no supplied stock meets the "
                "requested reliability target. Mass comparisons are not applicable."
            )
        else:
            note = (
                "No supplied stock meets the requested reliability target, even "
                "though a deterministic candidate exists. Mass comparisons are not "
                "applicable because no reliability-qualified design was selected."
            )
        return {
            "scenario_load_n": load_n,
            "reliability_target": target,
            "status": "no_qualifying_stock",
            "material_id": None,
            "material_name": None,
            "thickness_mm": None,
            "nominal_mass_g": None,
            "calculated_reliability": None,
            "deterministic_mass_g": _na(deterministic_mass_g),
            "absolute_mass_increase_g": "not_applicable",
            "mass_penalty_percent": "not_applicable",
            "note": note,
        }

    if deterministic_mass_g is None:
        absolute_increase = "not_applicable"
        penalty_percent = "not_applicable"
        note = (
            "A reliability-qualified stock exists, but the deterministic study has "
            "no feasible candidate; mass comparisons are not applicable."
        )
    else:
        absolute_increase = chosen.mass_g - deterministic_mass_g
        penalty_percent = 100.0 * absolute_increase / deterministic_mass_g
        note = ""

    return {
        "scenario_load_n": load_n,
        "reliability_target": target,
        "status": "selected",
        "material_id": chosen.material_id,
        "material_name": material_names.get(chosen.material_id, chosen.material_id),
        "thickness_mm": chosen.thickness_mm,
        "nominal_mass_g": chosen.mass_g,
        "calculated_reliability": chosen.reliability(variation),
        "deterministic_mass_g": _na(deterministic_mass_g),
        "absolute_mass_increase_g": absolute_increase,
        "mass_penalty_percent": penalty_percent,
        "note": note,
    }


def analyze_study(
    base: dict[str, Any],
    loads: Sequence[float],
    targets: Sequence[float],
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[float, list[dict[str, Any]]],
    dict[float, dict[tuple[str, float], float]],
]:
    """Run all scenarios and return deterministic, reliability, screen, and fixed-design data."""

    # Canonical ordering: scenarios are reported ascending by load and target,
    # and duplicate numerical values are rejected by the CLI before analysis.
    loads = tuple(sorted(loads))
    targets = tuple(sorted(targets))

    deterministic_rows: list[dict[str, Any]] = []
    reliability_rows: list[dict[str, Any]] = []
    candidate_screens: dict[float, list[dict[str, Any]]] = {}
    fixed_reliabilities: dict[float, dict[tuple[str, float], float]] = {}
    material_names = {
        _material_identity(material): _material_label(material)
        for material in base.get("materials", [])
    }

    for load_n in loads:
        model = build_model(base, load_n)
        evaluation = model.evaluate()
        selected = evaluation.selected
        model_designs = designs(model)
        fixed_reliabilities[load_n] = {
            (design.material_id, design.thickness_mm): design.reliability(
                VARIATION
            )
            for design in model_designs
        }

        if selected is None:
            deterministic_rows.append(_deterministic_row(load_n, None, None))
            candidate_screens[load_n] = [
                _candidate_payload(candidate) for candidate in evaluation.candidates
            ]
        else:
            design = _design_for(
                model_designs,
                selected.material.material_id,
                selected.thickness_m,
            )
            deterministic_rows.append(_deterministic_row(load_n, selected, design))

        deterministic_mass = (
            selected.mass_kg * 1000.0 if selected is not None else None
        )
        for target in targets:
            chosen = select_stock(model, VARIATION, target)
            reliability_rows.append(
                _reliability_row(
                load_n,
                target,
                chosen,
                deterministic_mass,
                material_names,
                VARIATION,
            )
            )

    return (
        deterministic_rows,
        reliability_rows,
        candidate_screens,
        fixed_reliabilities,
    )


def _csv_value(value: Any) -> Any:
    """Serialize a value for CSV without inventing zeros for missing data."""

    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        if not math.isfinite(value):
            raise StudyInputError("refusing to write a non-finite CSV value")
        return format(value, ".17g")
    return value


def write_csv(
    path: Path, fieldnames: Sequence[str], rows: Iterable[dict[str, Any]]
) -> None:
    """Write a UTF-8 CSV with an explicit header and stable column order."""

    with path.open("w", encoding="utf-8", newline="\n") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=list(fieldnames),
            extrasaction="raise",
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _csv_value(row.get(key)) for key in fieldnames})


def _fmt(value: Any, digits: int = 10) -> str:
    """Format a numeric value for Markdown without inventing a zero."""

    if value is None:
        return "—"
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if not math.isfinite(float(value)):
        raise StudyInputError("refusing to format a non-finite value")
    return f"{float(value):.{digits}g}"


def _is_number(value: Any) -> bool:
    """True for finite real numbers, excluding strings and booleans."""

    if value is None or isinstance(value, (bool, str)):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _md_cell(value: Any) -> str:
    """Escape a value for a Markdown table cell; CSV data stays raw."""

    text = "" if value is None else str(value)
    return (
        text.replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("\r", " ")
        .replace("\n", " ")
    )


def _mass(value: Any) -> str:
    if value is None or (isinstance(value, str) and value == "not_applicable"):
        return "—"
    return f"{float(value):.6g}"


def _reliability(value: Any) -> str:
    if value is None or (isinstance(value, str) and value == "not_applicable"):
        return "—"
    rounded = f"{value:.10g}"
    if (value < 1 and float(rounded) == 1) or (value < 100 and float(rounded) == 100):
        return _format_arg(value)
    return rounded


def _penalty(value: Any) -> str:
    if value is None or (isinstance(value, str) and value == "not_applicable"):
        return "—"
    if isinstance(value, str):
        return _md_cell(value)
    return f"{float(value):.6g}%"


def _status_text(row: dict[str, Any]) -> str:
    if row.get("status") == "feasible":
        return "feasible"
    if row.get("status") == "no_feasible_candidate":
        return "no feasible candidate"
    if row.get("status") == "no_qualifying_stock":
        return "no qualifying stock"
    return str(row.get("status", ""))


def _material_identity(material: dict[str, Any]) -> str:
    """Return the published identifier, tolerating common aliases."""
    return str(
        material.get("id")
        or material.get("material_id")
        or material.get("designation")
        or ""
    )


def _material_label(material: dict[str, Any]) -> str:
    """Return the descriptive name, tolerating common aliases."""
    key = _material_identity(material)
    return str(
        material.get("name")
        or material.get("material_name")
        or material.get("designation")
        or key
    )


def _format_loads(loads: Sequence[float]) -> str:
    return ", ".join(f"{_format_arg(float(load))} N" for load in loads)


def _format_thicknesses(thicknesses: Sequence[float]) -> str:
    return ", ".join(f"{float(value):.6g} mm" for value in thicknesses)


def _format_arg(value: float) -> str:
    """Round-trip-safe compact rendering for user-supplied values."""

    text = f"{float(value):.15g}"
    return text if float(text) == float(value) else repr(float(value))


def _format_targets(targets: Sequence[float]) -> str:
    return ", ".join(_format_arg(target) for target in targets)


def _material_display(
    row: dict[str, Any],
    material_display: dict[str, str],
) -> str:
    """Render a deterministic row's material with its input name."""
    material_id = row["material_id"]
    return (
        f"{material_id} ({material_display.get(material_id, material_id)})"
    )


def _candidate_screen_table(screens: dict[float, list[dict[str, Any]]]) -> list[str]:
    """Markdown tables for every infeasible load, derived from its screen."""

    lines: list[str] = []
    any_screen = False
    for load in sorted(screens):
        rows = screens[load]
        if not rows:
            continue
        any_screen = True
        lines.extend(
            [
                f"### {_format_arg(float(load))} N candidate screen",
                "",
                "No candidate passes both constraints. The screen shows why the "
                "lightest and thickest options fail; this is an analytical beam "
                "calculation from the installed solver.",
                "",
                "| Material | Thickness (mm) | Mass (g) | Deflection (mm) | "
                "Stress (MPa) | Yield SF | Deflection passes | Yield passes | "
                "Governing constraint | Rejection codes |",
                "| --- | ---: | ---: | ---: | ---: | ---: | :---: | :---: | --- | --- |",
            ]
        )
        for row in rows:
            lines.append(
                f"| {row['material_id']} | {row['thickness_mm']:.6g} | "
                f"{row['nominal_mass_g']:.6g} | "
                f"{row['predicted_tip_deflection_mm']:.6g} | "
                f"{row['maximum_bending_stress_mpa']:.6g} | "
                f"{row['yield_safety_factor']:.6g} | "
                f"{'yes' if row['deflection_passes'] else 'no'} | "
                f"{'yes' if row['yield_passes'] else 'no'} | "
                f"{row['governing_constraint']} | "
                f"{row['rejection_codes'] or '—'} |"
            )
        lines.append("")
    if not any_screen:
        return []
    lines.extend(
        [
            "The table is diagnostic only: a reliability probability greater "
            "than zero does not cure a deterministic constraint failure.",
            "",
        ]
    )
    return lines


def build_report(
    deterministic_rows: Sequence[dict[str, Any]],
    reliability_rows: Sequence[dict[str, Any]],
    screens: dict[float, list[dict[str, Any]]],
    case: dict[str, Any] | None = None,
) -> str:
    """Build the engineering Markdown report from computed results."""

    if case is None:
        case = load_case(DEFAULT_CASE)

    beam = case.get("beam", {})
    constraints = case.get("constraints", {})
    stock = case.get("stock_thicknesses_mm", [])
    materials = case.get("materials", [])
    material_display = {
        _material_identity(material): _material_label(material)
        for material in materials
    }

    deterministic_by_load = {
        float(row["scenario_load_n"]): row for row in deterministic_rows
    }
    reliability_by_key = {
        (float(row["scenario_load_n"]), float(row["reliability_target"])): row
        for row in reliability_rows
    }
    evaluated_loads = sorted(deterministic_by_load)
    evaluated_targets = sorted({key[1] for key in reliability_by_key})

    lines: list[str] = [
        "# Robocon Sensor Mount — Material Selection Under Uncertainty",
        "",
        "**Study type:** synthetic educational downstream example for "
        "`hephaistos-metron` 0.2.0.  ",
        "**Status:** analytical/numerical study only; physical validation "
        "remains pending.  ",
        "**Inputs:** the supplied case file; no repository source checkout is "
        "required.",
        "",
        "This is a simplified rectangular cantilever supporting a hypothetical "
        "robotics sensor mount. The loads are hypothetical teaching values, not "
        "measurements on an actual Robocon robot. The mount and assembly were "
        "not physically tested or calibrated.",
        "",
        "## 1. Engineering question",
        "",
        "Which material and available stock thickness provide the lowest nominal "
        "mass for each loading scenario? Which numerical constraint governs the "
        "candidate? How does increasing the applied load change material and "
        "thickness selection? How do manufacturing and loading uncertainties "
        "affect the reliability of the deterministic selection? How much mass is "
        "required to meet increasingly strict reliability targets? When should "
        "the application report that no available stock option qualifies?",
        "",
        "The study is a downstream integration example, not a field trial, a "
        "certification or a claim about a real robot.",
        "",
        "## 2. Geometry and input requirements",
        "",
        "| Item | Value |",
        "| --- | ---: |",
        f"| Cantilever length | {float(beam.get('length_mm', 0)):g} mm |",
        f"| Cantilever width | {float(beam.get('width_mm', 0)):g} mm |",
        f"| Stock thicknesses | {_format_thicknesses(stock)} |",
        f"| Maximum tip deflection | "
        f"{float(constraints.get('max_tip_deflection_mm', 0)):.6g} mm |",
        "| Minimum yield safety factor | "
        f"{float(constraints.get('min_yield_safety_factor', 0)):.6g} |",
        f"| Base record tip load | {float(beam.get('tip_force_n', 0)):.6g} N |",
        f"| Evaluated scenarios | {_format_loads(evaluated_loads)} |",
        f"| Materials | {len(materials)} |",
        "",
        "The supplied case uses the published 0.2.0 JSON field names. The base "
        "record is copied for each scenario and only `beam.tip_force_n` is "
        "replaced. The example does not read the upstream repository's `cases/` "
        "directory.",
        "",
        "## 3. Synthetic material properties",
        "",
        "These records are synthetic teaching fixtures unless the supplied case "
        "states otherwise. They are not real alloy grades, manufacturer data or "
        "design recommendations.",
        "",
        "| Identifier | Name | Young's modulus | Density | Yield strength | "
        "Provenance |",
        "| --- | --- | ---: | ---: | ---: | --- |",
    ]
    for material in materials:
        lines.append(
            f"| {_md_cell(_material_identity(material))} "
            f"| {_md_cell(_material_label(material))} | "
            f"{float(material.get('elastic_modulus_gpa', 0)):.6g} GPa | "
            f"{float(material.get('density_kg_m3', 0)):.6g} kg/m³ | "
            f"{float(material.get('yield_strength_mpa', 0)):.6g} MPa | "
            f"{_md_cell(material.get('provenance') or 'Case-defined synthetic teaching fixture.')} |"
        )
    lines.extend(
        [
            "",
            "## 4. Governing equations",
            "",
            "For a rectangular constant-section cantilever with an ideal clamp "
            "and a static transverse point load at the free end:",
            "",
            "$$I = \\frac{b t^3}{12}$$",
            "",
            "$$\\delta = \\frac{F L^3}{3 E I}$$",
            "",
            "$$\\sigma = \\frac{6 F L}{b t^2}$$",
            "",
            "$$SF = \\frac{\\sigma_y}{\\sigma}$$",
            "",
            "$$m_g = \\rho L b t \\times 10^{-6}$$",
            "",
            "where dimensions are in millimetres and density is in kg/m³ for the "
            "mass formula. A candidate is feasible when deflection is at most "
            f"{float(constraints.get('max_tip_deflection_mm', 0)):.6g} mm and the "
            "yield safety factor is at least "
            f"{float(constraints.get('min_yield_safety_factor', 0)):.6g}; equality "
            "passes. The deterministic objective is minimum nominal mass among "
            "feasible candidates. The reliability objective is minimum nominal "
            "mass among designs whose integrated reliability meets the requested "
            "target.",
            "",
            "The application consumes the public Metron API; it does not duplicate "
            "the solver as its calculation engine. The independent test suite "
            "re-derives the same equations from the geometry and candidate values.",
            "",
            "## 5. Uncertainty assumptions",
            "",
            "Independent uniform relative uncertainty is assumed for thickness "
            "(±5%), Young's modulus (±5%) and applied load (±10%). Beam length, "
            "beam width, density and yield strength are fixed. The variation model "
            "is `Variation(thickness=0.05, modulus=0.05, load=0.10)`.",
            "",
            "Reliability values come from the published integrated uncertainty "
            "calculation in Metron 0.2.0, not from a finite Monte Carlo sample. No "
            "finite-sample tail claim is made. Evaluated targets are "
            f"{_format_targets(evaluated_targets)}. `select_stock` chooses the "
            "lowest nominal mass among designs whose integrated reliability meets "
            "the target; it does not simply choose the highest-reliability stock. "
            "A reliability probability is not a substitute for the deterministic "
            "constraints: a design can have nonzero reliability while already "
            "failing the nominal limits.",
            "",
            "## 6. Deterministic selection table",
            "",
            "Deterministic results are analytical beam calculations from the "
            "installed Metron 0.2.0 solver. Masses are nominal prismatic beam "
            "masses.",
            "",
            "| Load (N) | Status | Material | Thickness (mm) | Mass (g) | "
            "Deflection (mm) | Stress (MPa) | Yield SF | Governing constraint | "
            "Deflection utilization | Yield utilization | Reliability of nominal design "
            "| Failure probability |",
            "| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | "
            "---: | ---: |",
        ]
    )

    for row in deterministic_rows:
        load = float(row["scenario_load_n"])
        material_cell = "—"
        if row["status"] == "feasible":
            material_id = row["material_id"]
            material_cell = (
                f"{_md_cell(material_id)} "
                f"({_md_cell(material_display.get(material_id, material_id))})"
            )
        if row["status"] == "feasible":
            lines.append(
                f"| {_format_arg(load)} | feasible | {material_cell} | "
                f"{row['thickness_mm']:.6g} | {_mass(row['nominal_mass_g'])} | "
                f"{_fmt(row['predicted_tip_deflection_mm'], 10)} | "
                f"{_fmt(row['maximum_bending_stress_mpa'], 10)} | "
                f"{_fmt(row['yield_safety_factor'], 10)} | "
                f"{row['governing_constraint']} | "
                f"{_fmt(row['deflection_utilization'], 10)} | "
                f"{_fmt(row['yield_utilization'], 10)} | "
                f"{_reliability(row['reliability_of_selected_nominal_design'])} | "
                f"{_reliability(row['failure_probability'])} |"
            )
        else:
            lines.append(
                f"| {_format_arg(load)} | no feasible candidate | — | — | — | — | — | — | "
                "— | — | — | — | — |"
            )

    win_summary: list[str] = []
    for row in deterministic_rows:
        load = float(row["scenario_load_n"])
        if row["status"] == "feasible":
            win_summary.append(
                f"The {_format_arg(load)} N deterministic winner is "
                f"{_material_display(row, material_display)} at "
                f"{float(row['thickness_mm']):.6g} mm "
                f"({_mass(row['nominal_mass_g'])} g), with nominal reliability "
                f"{_reliability(row['reliability_of_selected_nominal_design'])}."
            )
        else:
            win_summary.append(
                f"At {_format_arg(load)} N there is no deterministic candidate."
            )
    lines.extend(["", *win_summary, ""])
    lines.extend(_candidate_screen_table(screens))

    lines.extend(
        [
            "## 7. Reliability-based selection table",
            "",
            "Reliability results are integrated numerical calculations from "
            "Metron 0.2.0. Absolute and percentage mass increases use the "
            "deterministic winner for the same load. If no deterministic "
            "candidate exists, comparisons are marked not applicable.",
            "",
            "| Load (N) | Target | Status | Material | Thickness (mm) | "
            "Nominal mass (g) | Calculated reliability | Deterministic mass (g) | "
            "Absolute increase (g) | Mass increase | Note |",
            "| ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )

    for load in sorted({float(row["scenario_load_n"]) for row in reliability_rows}):
        for target in sorted(
            {float(row["reliability_target"]) for row in reliability_rows}
        ):
            row = reliability_by_key.get((load, target))
            if row is None:
                continue
            if row["status"] == "selected":
                lines.append(
                    f"| {_format_arg(load)} | {_format_arg(target)} | selected | "
                    f"{_md_cell(row['material_id'])} | {row['thickness_mm']:.6g} | "
                    f"{_mass(row['nominal_mass_g'])} | "
                    f"{_reliability(row['calculated_reliability'])} | "
                    f"{_mass(row['deterministic_mass_g'])} | "
                    f"{_mass(row['absolute_mass_increase_g'])} | "
                    f"{_penalty(row['mass_penalty_percent'])} | "
                    f"{row['note'] or '—'} |"
                )
            else:
                lines.append(
                    f"| {_format_arg(load)} | {_format_arg(target)} | no qualifying stock | — | — | "
                    "— | — | — | — | — | "
                    f"{_md_cell(row['note'] or '—')} |"
                )

    lines.extend(
        [
            "",
            "Mass-penalty summary (percent increase over the deterministic "
            "winner for the same load):",
            "",
            "| Load (N) | "
            + " | ".join(_format_arg(float(target)) for target in evaluated_targets)
            + " |",
            "| ---: | "
            + " | ".join("---:" for _ in evaluated_targets)
            + " |",
        ]
    )
    for load in sorted({float(row["scenario_load_n"]) for row in reliability_rows}):
        penalties = []
        for target in evaluated_targets:
            row = reliability_by_key.get((load, target))
            penalties.append(
                "—" if row is None else _penalty(row["mass_penalty_percent"])
            )
        lines.append(f"| {_format_arg(load)} | " + " | ".join(penalties) + " |")

    target_text = _format_targets(evaluated_targets)
    lines.append("")
    for load in sorted(deterministic_by_load):
        deterministic = deterministic_by_load[load]
        selections = []
        for target in evaluated_targets:
            row = reliability_by_key.get((load, target))
            if row is not None and row["status"] == "selected":
                if _is_number(row["deterministic_mass_g"]):
                    basis = (
                        f", {_penalty(row['mass_penalty_percent'])} vs "
                        "deterministic"
                    )
                else:
                    basis = ", no deterministic baseline"
                selections.append(
                    f"{_format_arg(target)} → {row['material_id']} "
                    f"{float(row['thickness_mm']):.6g} mm "
                    f"({_mass(row['nominal_mass_g'])} g{basis})"
                )
        if deterministic["status"] == "feasible":
            base = (
                f"At {_format_arg(float(load))} N the deterministic winner is "
                f"{_material_display(deterministic, material_display)} at "
                f"{float(deterministic['thickness_mm']):.6g} mm "
                f"({_mass(deterministic['nominal_mass_g'])} g), with nominal "
                f"reliability "
                f"{_reliability(deterministic['reliability_of_selected_nominal_design'])}."
            )
        else:
            base = (
                f"At {_format_arg(float(load))} N no deterministic candidate satisfies "
                "both constraints."
            )
        if selections:
            lines.append(
                f"{base} Reliability selections: "
                + "; ".join(selections)
                + "."
            )
        else:
            lines.append(base + " No requested target has a qualifying stock.")
    lines.append("")

    penalty_rows = [
        row
        for row in reliability_rows
        if row["status"] == "selected" and _is_number(row["mass_penalty_percent"])
    ]
    unavailable_penalty_rows = [
        row
        for row in reliability_rows
        if row["status"] == "selected"
        and not _is_number(row["mass_penalty_percent"])
    ]
    if penalty_rows:
        largest = max(float(row["mass_penalty_percent"]) for row in penalty_rows)
        largest_rows = [
            row
            for row in penalty_rows
            if math.isclose(
                float(row["mass_penalty_percent"]), largest, rel_tol=1e-12
            )
        ]
        top_load = max(float(row["scenario_load_n"]) for row in largest_rows)
        top_targets = sorted(
            {
                float(row["reliability_target"])
                for row in largest_rows
                if math.isclose(float(row["scenario_load_n"]), top_load)
            }
        )
        if len(top_targets) > 1:
            target_clause = (
                " for targets "
                + ", ".join(_format_arg(target) for target in top_targets)
            )
        else:
            target_clause = f" for the {_format_arg(top_targets[0])} target"
        lines.append(
            "The largest modeled mass increase is "
            f"{_penalty(largest)} at {_format_arg(top_load)} N"
            + target_clause
            + "; its mass penalty is relative to that load's deterministic "
            "winner."
        )
        lines.append("")

    if unavailable_penalty_rows:
        lines.append(
            "Rows without a deterministic baseline have no absolute or "
            "percentage mass increase. Those cells are marked — rather than "
            "zero, because zero would assert an increase that was never "
            "calculated."
        )
        lines.append("")

    lines.extend(
        [
            "## 8. Figures",
            "",
            "![Nominal mass versus tip load](mass-vs-load.svg)",
            "",
            "**Figure 1 — Nominal mass versus tip load.** Grouped discrete bars "
            "compare the deterministic minimum-mass selection with each "
            f"requested target ({target_text}). Missing choices are labelled No stock.",
            "",
            "![Reliability versus tip load](reliability-vs-load.svg)",
            "",
            "**Figure 2 — Reliability versus tip load.** Each group shows the probability "
            "of meeting both constraints for each fixed material and thickness.",
            "",
            "## 9. Engineering interpretation",
            "",
        ]
    )

    feasible_loads = [
        load
        for load in sorted(deterministic_by_load)
        if deterministic_by_load[load]["status"] == "feasible"
    ]
    infeasible_loads = [
        load
        for load in sorted(deterministic_by_load)
        if deterministic_by_load[load]["status"] != "feasible"
    ]
    feasible_count = len(feasible_loads)
    infeasible_count = len(infeasible_loads)
    lines.append(
        f"Of {len(deterministic_by_load)} evaluated loading scenario(s), "
        f"{feasible_count} "
        + ("has" if feasible_count == 1 else "have")
        + " a deterministic candidate"
        + (
            f" and {infeasible_count} "
            + ("has" if infeasible_count == 1 else "have")
            + " no feasible stock."
            if infeasible_count
            else "."
        )
    )
    lines.append("")

    if feasible_loads:
        lines.append(
            "Uncertainty can alter material selection even when the "
            "deterministic design requirements are satisfied because "
            "reliability integrates over thickness, modulus and load. A "
            "lighter stock can pass the nominal checks but sit below a target "
            "reliability once unfavorable thickness/modulus/load draws are "
            "included."
        )
        lines.append("")
        for load in feasible_loads:
            deterministic = deterministic_by_load[load]
            base_reliability = float(
                deterministic["reliability_of_selected_nominal_design"]
            )
            if base_reliability < min(evaluated_targets):
                reason = (
                    f"its nominal reliability {_reliability(base_reliability)} "
                    "is below every requested target"
                )
            elif base_reliability >= max(evaluated_targets):
                reason = (
                    f"its nominal reliability {_reliability(base_reliability)} "
                    "meets every requested target"
                )
            else:
                reason = (
                    f"its nominal reliability {_reliability(base_reliability)} "
                    "is below the highest requested target"
                )
            selection_rows = [
                reliability_by_key.get((load, target))
                for target in evaluated_targets
            ]
            same_deterministic = all(
                row is not None
                and row["status"] == "selected"
                and row["material_id"] == deterministic["material_id"]
                and math.isclose(
                    float(row["thickness_mm"]),
                    float(deterministic["thickness_mm"]),
                    rel_tol=1e-12,
                )
                and math.isclose(
                    float(row["nominal_mass_g"]),
                    float(deterministic["nominal_mass_g"]),
                    rel_tol=1e-12,
                )
                for row in selection_rows
            )
            if same_deterministic:
                conclusion = (
                    "so every requested target selects the same deterministic winner"
                )
            else:
                conclusion = (
                    "so the reliability selection can differ from the deterministic winner"
                )
            lines.append(
                f"At {_format_arg(float(load))} N the deterministic winner is "
                f"{_material_display(deterministic, material_display)} at "
                f"{float(deterministic['thickness_mm']):.6g} mm "
                f"({_mass(deterministic['nominal_mass_g'])} g); {reason}, {conclusion}."
            )
        lines.append("")

    for load in infeasible_loads:
        rows = screens.get(load, [])
        if rows:
            lightest = min(rows, key=lambda row: float(row["nominal_mass_g"]))
            lines.append(
                f"At {_format_arg(float(load))} N no supplied stock option qualifies "
                "under the deterministic constraints. The lightest screen "
                f"option, {lightest['material_id']} "
                f"{float(lightest['thickness_mm']):.6g} mm at "
                f"{_mass(lightest['nominal_mass_g'])} g, has a tip deflection "
                f"of about {float(lightest['predicted_tip_deflection_mm']):.6g} mm "
                f"and a yield safety factor of about "
                f"{float(lightest['yield_safety_factor']):.6g}."
            )
        else:
            lines.append(
                f"At {_format_arg(float(load))} N no supplied stock option qualifies "
                "under the deterministic constraints."
            )
    if infeasible_loads:
        lines.append(
            "Possible further directions include reducing the load, increasing "
            "the cross-section or available stock set, or changing the "
            "joint/load-path design. Those alternatives are suggestions only "
            "and have not been verified here."
        )
        lines.append("")

    lines.extend(
        [
            "Both selections minimize nominal mass. The deterministic screen checks the "
            "two limits at nominal inputs. The reliability screen checks their joint pass "
            "probability against the target, even when the nominal design fails.",
            "",
            "## 10. Limitations",
            "",
            "The model uses linear elastic Euler–Bernoulli beam theory, an ideal "
            "fixed support, a static point load, small deflections, a constant "
            "rectangular cross-section and independent uniform uncertainty. It "
            "excludes dynamic impacts, fatigue, joint compliance, fastener "
            "holes, stress concentrations, manufacturing defects, real material "
            "certification and physical calibration. The materials are synthetic "
            "teaching fixtures. No physical validation, test or calibration has "
            "been performed. No Monte Carlo simulation is used; all reliability "
            "values are integrated numerical calculations, so no finite-sample "
            "extreme-tail claim is made.",
        ]
    )
    if infeasible_loads:
        lines.extend(
            [
                "No nominal stock qualifies at "
                + ", ".join(f"{_format_arg(float(load))} N" for load in infeasible_loads)
                + ". The alternative directions listed above are unverified "
                "suggestions.",
            ]
        )
    lines.extend(
        [
            "",
            "This is an educational study, not a design certification.",
            "",
            "## 11. Reproduction instructions",
            "",
            "Run from the directory containing `study.py` and `case.json`:",
            "",
            "```bash",
            "python -I study.py --case case.json --output results "
            f"--loads {' '.join(_format_arg(load) for load in evaluated_loads)} "
            f"--targets {' '.join(_format_arg(target) for target in evaluated_targets)}",
            "```",
            "",
            "The study evaluates loads and reliability targets in ascending "
            "numerical order and reports every scenario in that canonical "
            "order. Duplicate numerical values (including 6 and 6.0) are "
            "rejected with exit status 2 before any output is written.",
            "",
            "The command writes `selection-summary.csv`, "
            "`reliability-summary.csv`, `engineering-report.md`, "
            "`mass-vs-load.svg` and `reliability-vs-load.svg`. Outputs are "
            "overwritten, but unrelated files in the output directory are "
            "preserved.",
            "",
            "Use the standalone test suite from the same directory:",
            "",
            "```bash",
            "python -m unittest test_study.py -v",
            "```",
            "",
            "Custom cases follow the same flags: pass an explicit `--case` "
            "path and an explicit `--output` directory. The study does not "
            "require a repository checkout.",
            "",
        ]
    )
    return "\n".join(line.rstrip() for line in lines)


def _chart(path, title, groups, unit, limit):
    """Group horizontal bars by load. A missing selection has no bar."""
    left = max(190, 16 * max(len(name) for _, rows in groups for name, _ in rows) + 40)
    height = 100 + sum(48 + 28 * len(rows) for _, rows in groups)
    width = left + 665
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{title}</title>',
        '<rect width="100%" height="100%" fill="#f5f8fc"/>',
        '<g font-family="sans-serif" fill="#142f4a" font-size="15">',
        f'<text x="24" y="36" font-size="23" font-weight="bold">{title}</text>',
        f'<text x="24" y="61">Static tip load  /  common scale 0–{_mass(limit)} {unit}</text>',
    ]
    y = 80
    for load, rows in groups:
        svg.append(f'<text x="24" y="{y+20}" font-weight="bold">{_format_arg(load)} N</text>')
        y += 46
        for name, value in rows:
            svg.append(f'<text x="24" y="{y}">{escape(name)}</text>')
            if value is None:
                label = "No stock"
            else:
                label = _mass(value) + " g" if unit == "g" else _reliability(value) + " %"
                color = "#365c98" if name == "Nominal" else "#00776d"
                svg.append(f'<rect x="{left}" y="{y-13}" width="430" height="14" fill="#dde5ef"/>')
                svg.append(f'<rect x="{left}" y="{y-13}" width="{430*value/limit:.4f}" '
                           f'height="14" fill="{color}"/>')
            svg.append(f'<text x="{left+444}" y="{y}">{label}</text>')
            y += 28
        y += 2
    path.write_text("\n".join(svg + ["</g>", "</svg>", ""]), encoding="utf-8", newline="\n")


def write_figures(output, nominal, qualified, fixed):
    masses = {r["scenario_load_n"]: [("Nominal", r["nominal_mass_g"])] for r in nominal}
    for r in qualified:
        masses[r["scenario_load_n"]].append(("Target " + _format_arg(r["reliability_target"]), r["nominal_mass_g"]))
    limit = max((value for rows in masses.values() for _, value in rows if value is not None), default=1)
    _chart(output / "mass-vs-load.svg", "Selected mass by target", list(masses.items()), "g", limit)
    probabilities = [
        (load, [(f"{mid} / {_format_arg(t)} mm", 100 * p) for (mid, t), p in pairs.items()])
        for load, pairs in fixed.items()
    ]
    _chart(output / "reliability-vs-load.svg", "Reliability of fixed stock", probabilities, "%", 100)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Robocon sensor mount material selection under uncertainty "
            "(standalone hephaistos-metron 0.2.0 example)."
        )
    )
    parser.add_argument(
        "--case",
        type=Path,
        default=DEFAULT_CASE,
        help=f"path to the JSON case (default: {DEFAULT_CASE.name})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="output directory (created if needed; not recursively deleted)",
    )
    parser.add_argument(
        "--loads",
        type=float,
        nargs="+",
        default=list(DEFAULT_LOADS),
        help="static tip loads in newtons (default: 6 10 14 22)",
    )
    parser.add_argument(
        "--targets",
        type=float,
        nargs="+",
        default=list(DEFAULT_TARGETS),
        help="reliability targets in (0, 1) (default: 0.90 0.95 0.99 0.999)",
    )
    args = parser.parse_args(argv)

    try:
        case = load_case(args.case)
        validate_case(case)
        loads = tuple(float(value) for value in args.loads)
        targets = tuple(float(value) for value in args.targets)
        if not loads:
            raise StudyInputError("at least one load is required")
        if not targets:
            raise StudyInputError("at least one reliability target is required")
        for load in loads:
            if not math.isfinite(load) or load <= 0.0:
                raise StudyInputError("all loads must be finite and positive")
        for target in targets:
            if not math.isfinite(target) or not (0.0 < target < 1.0):
                raise StudyInputError("all reliability targets must be in (0, 1)")
        for label, values in (("loads", loads), ("reliability targets", targets)):
            duplicates = sorted({value for value in values if values.count(value) > 1})
            if duplicates:
                raise StudyInputError(
                    f"duplicate {label} are not supported: "
                    + ", ".join(_format_arg(value) for value in duplicates)
                    + " (numerical duplicates such as 6 and 6.0 are rejected)"
                )

        deterministic_rows, reliability_rows, screens, fixed_reliabilities = analyze_study(
            case, loads, targets
        )

        args.output.mkdir(parents=True, exist_ok=True)
        write_csv(args.output / "selection-summary.csv", SELECTION_FIELDS,
                  deterministic_rows)
        write_csv(args.output / "reliability-summary.csv", RELIABILITY_FIELDS,
                  reliability_rows)
        report = build_report(deterministic_rows, reliability_rows, screens, case=case)
        (args.output / "engineering-report.md").write_text(
            report, encoding="utf-8", newline="\n"
        )
        write_figures(
            args.output,
            deterministic_rows,
            reliability_rows,
            fixed_reliabilities,
        )
    except StudyInputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print("Robocon sensor mount study complete.")
    for row in deterministic_rows:
        load = float(row["scenario_load_n"])
        if row["status"] == "feasible":
            print(
                f"  {_format_arg(load)} N: {row['material_id']} "
                f"{row['thickness_mm']:.6g} mm, "
                f"{float(row['nominal_mass_g']):.6g} g"
            )
        else:
            print(f"  {_format_arg(load)} N: no feasible candidate")
    print(f"Outputs written to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())