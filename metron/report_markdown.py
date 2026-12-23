"""Render a saved Metron result envelope as deterministic Markdown.

Usage::

    python -m metron.report_markdown result.json -o report.md

The renderer only reads the saved JSON envelope. It never re-runs the solver,
looks up a material or parses a human-readable note to recover evidence.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

from .report import RESULT_SCHEMA_VERSION


class UnsupportedResultError(ValueError):
    """The saved envelope is not a result shape this renderer understands."""


def _text(value: object) -> str:
    """Escape case-supplied text for Markdown headings, cells and paragraphs."""
    if value is None:
        return ""
    text = str(value)
    for token in ("\r\n", "\r", "\n"):
        text = text.replace(token, " ")
    text = " ".join(text.split())
    return text.replace("\\", "\\\\").replace("|", "\\|")


def _code(value: object) -> str:
    return "`" + _text(value).replace("`", "'") + "`"


def _fmt(value: object, unit: str | None = None) -> str:
    """Format a raw value deterministically for presentation."""
    if value is None:
        return "not recorded"
    if isinstance(value, bool):
        text = "yes" if value else "no"
    elif isinstance(value, (int, float)):
        text = format(value, ".6g")
    else:
        text = _text(value)
    return f"{text} {unit}" if unit else text


def _mm(value: object) -> str:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return "not recorded"
    return f"{format(value * 1000, '.6g')} mm"


def _table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


_GOVERNING_LABELS = {
    "tip_deflection": "tip deflection",
    "yield_safety_factor": "yield safety factor",
}


def _governing(value: object) -> str:
    if value is None:
        return "not recorded by the solver"
    text = _text(value)
    label = _GOVERNING_LABELS.get(text)
    return f"{label} ({_code(text)})" if label else _code(text)


def _evidence_label(evidence: Mapping[str, Any] | None) -> str:
    if not evidence:
        return "not recorded"
    value = f"{_text(evidence.get('value_mpa_display'))} MPa"
    if evidence.get("from_catalog") and evidence.get("applies"):
        return f"{value} {_text(evidence.get('basis'))} (catalog)"
    if evidence.get("from_catalog"):
        return f"{value} inline, nominal (no applicable record)"
    return f"{value} inline"


def _decision(candidate: Mapping[str, Any], selected: Mapping[str, Any] | None) -> str:
    if not candidate.get("meets_all_constraints"):
        return "rejected"
    if selected and (
        candidate.get("material_id") == selected.get("material_id")
        and candidate.get("thickness_m") == selected.get("thickness_m")
    ):
        return "selected"
    return "feasible, not lightest"


def _quantity(value: object, unit: str) -> str:
    """Format a value with its unit, without a dangling unit when unrecorded."""
    return "not recorded" if value is None else f"{_fmt(value)} {unit}"


def _render_diagnostics(candidate: Mapping[str, Any]) -> list[str]:
    """Report the model-validity diagnostics already carried by the envelope."""
    diagnostics = candidate.get("diagnostics")
    if not isinstance(diagnostics, Mapping):
        return []
    slenderness = diagnostics.get("slenderness_ratio")
    deflection_ratio = diagnostics.get("deflection_to_length_ratio")
    slender_ok = diagnostics.get("slender_beam_applicable")
    deflection_ok = diagnostics.get("yield_limit_small_deflection_valid")
    rows = (
        ("Slenderness L/t", f"{_fmt(slenderness)} (Euler-Bernoulli guidance: L/t >= 10)"),
        ("Slender-beam model applies", _fmt(slender_ok)),
        (
            "Tip deflection delta/L",
            f"{_fmt(deflection_ratio)} (small-deflection guidance: delta/L <= 0.05)",
        ),
        ("Yield limit within small deflection", _fmt(deflection_ok)),
        ("Tip load at yield", _quantity(diagnostics.get("max_tip_load_yield_n"), "N")),
        (
            "Self-weight",
            f"{_quantity(diagnostics.get('self_weight_n'), 'N')} (reported, not applied)",
        ),
        (
            "Self-weight tip deflection",
            _quantity(diagnostics.get("self_weight_tip_deflection_mm_display"), "mm"),
        ),
    )
    lines = ["**Model-validity diagnostics**", "", _table(("Field", "Value"), rows), ""]
    warnings = []
    if slender_ok is False:
        warnings.append(
            f"Euler-Bernoulli theory assumes a slender beam, but this candidate has L/t = "
            f"{_fmt(slenderness)} (guidance L/t >= 10), so the closed form overestimates "
            f"stiffness."
        )
    if deflection_ok is False:
        warnings.append(
            f"The yield limit assumes small deflections. Its small-deflection check is "
            f"judged at the tip load that reaches the minimum yield safety factor "
            f"(tip load at yield: {_quantity(diagnostics.get('max_tip_load_yield_n'), 'N')}), "
            f"where the guidance of delta/L <= 0.05 is not met, so the linear yield "
            f"limit is outside the model's validated range."
        )
    if warnings:
        lines += ["> **Model-validity warning:** " + " ".join(warnings), ""]
    lines += [
        "Diagnostics are reported only: they never change a pass/fail decision, the "
        "governing constraint or the selection. Self-weight is reported, not applied, so "
        "the checks above exclude it.",
        "",
    ]
    return lines


def _identity_block(result: Mapping[str, Any]) -> list[str]:
    return [
        _table(
            ("Field", "Value"),
            (
                ("Status", _code(result.get("status"))),
                ("Tool", f"{_text(result.get('tool'))} {_text(result.get('tool_version'))}"),
                ("Result schema", _text(result.get("schema_version"))),
                ("Case", _code(result.get("case_id"))),
            ),
        )
    ]


def _render_inputs(result: Mapping[str, Any]) -> list[str]:
    inputs = result.get("inputs") or {}
    beam = inputs.get("beam") or {}
    limits = inputs.get("constraints") or {}
    lines = ["## Inputs and units", ""]
    lines.append(_table(
        ("Input", "Value"),
        (
            ("Beam length L", _mm(beam.get("length_m"))),
            ("Beam width b", _mm(beam.get("width_m"))),
            ("Tip force F", f"{_fmt(beam.get('tip_force_n'))} N"),
            ("Stock thicknesses", ", ".join(
                _mm(value) for value in inputs.get("stock_thicknesses_m") or ()
            )),
        ),
    ))
    lines += ["", "### Design limits", ""]
    lines.append(_table(
        ("Limit", "Value"),
        (
            ("Maximum tip deflection", _mm(limits.get("max_tip_deflection_m"))),
            ("Minimum yield safety factor", _fmt(limits.get("min_yield_safety_factor"))),
        ),
    ))
    units = (result.get("units") or {}).get("case_file") or {}
    if units:
        lines += ["", "### Case-file units", ""]
        lines.append(" · ".join(f"{_code(key)}: {_text(value)}" for key, value in units.items()))
    lines += [
        "",
        "Lengths are shown in mm and stresses in MPa for presentation, matching the "
        "envelope's `*_display` convention. The raw JSON keeps SI values; `*_display` "
        "strings are never used for a decision.",
        "",
    ]
    return lines


def _render_assumptions(result: Mapping[str, Any]) -> list[str]:
    assumptions = result.get("assumptions") or {}
    if not assumptions:
        return []
    lines = ["## Assumptions", ""]
    for key, value in assumptions.items():
        lines.append(f"- **{_text(key)}**: {_text(value)}")
    lines.append("")
    return lines


def _render_materials(result: Mapping[str, Any]) -> list[str]:
    materials = result.get("materials") or []
    if not materials:
        return []
    lines = ["## Materials", ""]
    lines.append(_table(
        ("ID", "Name", "Product form", "E", "Density", "Yield input"),
        [
            (
                _code(material.get("id")),
                _text(material.get("name")),
                _text(material.get("product_form")) or "not declared",
                f"{_text(material.get('elastic_modulus_gpa_display'))} GPa",
                f"{_fmt(material.get('density_kg_m3'))} kg/m³",
                f"{_text(material.get('yield_strength_mpa_display'))} MPa",
            )
            for material in materials
        ],
    ))
    lines += ["", "Provenance:", ""]
    for material in materials:
        lines.append(f"- {_code(material.get('id'))}: {_text(material.get('provenance'))}")
    lines.append("")
    return lines


def _render_candidate(
    index: int,
    candidate: Mapping[str, Any],
    selected: Mapping[str, Any] | None,
) -> list[str]:
    evidence = candidate.get("yield_evidence")
    checks = candidate.get("checks") or {}
    deflection = checks.get("tip_deflection") or {}
    strength = checks.get("yield_safety") or {}
    nominal = bool(evidence and evidence.get("nominal"))
    yield_label = "Yield check (nominal)" if nominal else "Yield check"

    lines = [
        f"### Candidate {index}: {_code(candidate.get('material_id'))} at "
        f"{_text(candidate.get('thickness_mm_display'))} mm",
        "",
    ]
    lines.append(_table(
        ("Field", "Value"),
        (
            ("Mass", f"{_text(candidate.get('mass_g_display'))} g"),
            ("Max bending stress", f"{_text(candidate.get('max_bending_stress_mpa_display'))} MPa"),
            ("Tip deflection", f"{_text(candidate.get('tip_deflection_mm_display'))} mm"),
            ("Deflection check",
             f"limit {_mm(deflection.get('limit_m'))}: "
             f"{'pass' if deflection.get('passes') else '**fail**'}"),
            ("Yield safety factor", _text(candidate.get('yield_safety_factor_display'))),
            (yield_label,
             f"minimum {_fmt(strength.get('minimum'))}: "
             f"{'pass' if strength.get('passes') else '**fail**'}"),
        ),
    ))

    governing = candidate.get("governing_constraint") or candidate.get("governing_property")
    lines += ["", f"**Governing constraint (numerical):** {_governing(governing)}", ""]
    deflection_utilization = candidate.get("deflection_utilization")
    yield_utilization = candidate.get("yield_utilization")
    if isinstance(deflection_utilization, (int, float)) and isinstance(
        yield_utilization, (int, float)
    ):
        lines += [
            "Utilization under the values used: tip deflection "
            f"{_fmt(deflection_utilization)} of its limit, yield safety "
            f"{_fmt(yield_utilization)} of its minimum. The larger fraction governs.",
            "",
        ]

    rejection_codes = [reason.get("code") for reason in candidate.get("rejection_reasons") or []]
    if "lacks_applicable_evidence" in rejection_codes:
        eligibility = (
            f"no applicable yield record ({_code('lacks_applicable_evidence')}); "
            "the numerical yield check uses a nominal value"
        )
    else:
        eligibility = "eligible"
    lines += [f"**Yield-evidence eligibility:** {eligibility}", ""]
    lines += _render_diagnostics(candidate)

    lines.append("**Yield evidence**")
    lines.append("")
    if evidence:
        rows = [
            ("Value used", f"{_text(evidence.get('value_mpa_display'))} MPa"),
            ("Basis", _text(evidence.get("basis"))),
            ("From catalog", _fmt(evidence.get("from_catalog"), None)),
            ("Evidence applies", _fmt(evidence.get("applies"), None)),
        ]
        if evidence.get("catalog_id"):
            rows.append(("Catalog record", _code(evidence.get("catalog_id"))))
        if evidence.get("document_identity"):
            rows.append(("Source", _text(evidence.get("document_identity"))))
        if evidence.get("source_url"):
            rows.append(("Source URL", _text(evidence.get("source_url"))))
        if evidence.get("source_location"):
            rows.append(("Source location", _text(evidence.get("source_location"))))
        if evidence.get("source_note"):
            rows.append(("Applicable note", _text(evidence.get("source_note"))))
        if evidence.get("product_form"):
            rows.append(("Product form", _text(evidence.get("product_form"))))
        if evidence.get("thickness_interval_mm"):
            rows.append(("Thickness interval", f"{_text(evidence.get('thickness_interval_mm'))} mm"))
        if evidence.get("missing"):
            rows.append(("Missing evidence", _code(evidence.get("missing"))))
        if evidence.get("reason"):
            rows.append(("Why", _text(evidence.get("reason"))))
        lines.append(_table(("Field", "Value"), rows))
        if nominal:
            lines += [
                "",
                "The yield safety factor above is **nominal**: it uses the inline value "
                "because no applicable catalog record was found.",
            ]
        if not evidence.get("from_catalog"):
            if evidence.get("catalog_id"):
                lines += [
                    "",
                    "The inline value was used because no catalog record applies; see the "
                    "missing-evidence row.",
                ]
            else:
                lines += [
                    "",
                    "Inline teaching input. No catalog citation applies to this value.",
                ]
    else:
        lines.append("Not recorded in this result envelope.")
    lines.append("")

    reasons = candidate.get("rejection_reasons") or []
    if reasons:
        lines.append("**Rejection reasons**")
        lines.append("")
        for reason in reasons:
            lines.append(f"- {_code(reason.get('code'))}: {_text(reason.get('message'))}")
        lines.append("")

    lines.append(f"**Decision:** {_decision(candidate, selected)}")
    lines.append("")
    return lines


def _render_candidates(result: Mapping[str, Any]) -> list[str]:
    candidates = result.get("candidates") or []
    selected = (result.get("selection") or {}).get("selected")
    if not candidates:
        return ["## Candidates", "", "No candidates were evaluated.", ""]

    lines = ["## Candidates", ""]
    lines.append(_table(
        ("#", "Material", "t", "Mass", "Deflection", "Yield SF", "Governing constraint",
         "Yield evidence", "Decision"),
        [
            (
                str(index),
                _code(candidate.get("material_id")),
                f"{_text(candidate.get('thickness_mm_display'))} mm",
                f"{_text(candidate.get('mass_g_display'))} g",
                f"{_text(candidate.get('tip_deflection_mm_display'))} mm",
                _text(candidate.get("yield_safety_factor_display")),
                _code(candidate.get("governing_constraint") or candidate.get("governing_property"))
                if (candidate.get("governing_constraint") or candidate.get("governing_property"))
                else "not recorded",
                _evidence_label(candidate.get("yield_evidence")),
                _decision(candidate, selected),
            )
            for index, candidate in enumerate(candidates, start=1)
        ],
    ))
    lines.append("")
    for index, candidate in enumerate(candidates, start=1):
        lines += _render_candidate(index, candidate, selected)
    return lines


def _render_selection(result: Mapping[str, Any]) -> list[str]:
    selection = result.get("selection") or {}
    selected = selection.get("selected")
    lines = ["## Selection", ""]
    if selected:
        lines.append(_table(
            ("Field", "Value"),
            (
                ("Selected material", _code(selected.get("material_id"))),
                ("Name", _text(selected.get("material_name"))),
                ("Thickness", f"{_text(selected.get('thickness_mm_display'))} mm"),
                ("Mass", f"{_text(selected.get('mass_g_display'))} g"),
            ),
        ))
    else:
        lines.append("**No candidate qualified.**")
        lines.append("")
        failed = selection.get("failed_constraints") or []
        lines.append(_table(
            ("Field", "Value"),
            (
                ("Failed constraints", ", ".join(_code(code) for code in failed) or "none"),
                ("Reason", _text(selection.get("reason")) or "not recorded"),
            ),
        ))
    counts = selection.get("failure_counts") or {}
    lines += [""]
    lines.append(_table(
        ("Selection field", "Value"),
        (
            ("Rule", _text(selection.get("rule"))),
            ("Evaluated", _fmt(selection.get("evaluated_count"))),
            ("Feasible", _fmt(selection.get("feasible_count"))),
            ("Tip deflection failures", _fmt(counts.get("tip_deflection"))),
            ("Yield safety failures", _fmt(counts.get("yield_safety"))),
            ("Either constraint", _fmt(counts.get("either_constraint"))),
        ),
    ))
    lines.append("")
    return lines


def _render_invalid(result: Mapping[str, Any]) -> str:
    lines = [
        "# Metron report: invalid input",
        "",
        "This saved envelope reports a validation failure, not an engineering result.",
        "",
        _table(
            ("Field", "Value"),
            (
                ("Case file", _code(result.get("case_file"))),
                ("Tool", f"{_text(result.get('tool'))} {_text(result.get('tool_version'))}"),
                ("Result schema", _text(result.get("schema_version"))),
            ),
        ),
        "",
        "## Validation errors",
        "",
        _table(
            ("Path", "Code", "Message"),
            [
                (
                    _code(error.get("path")),
                    _code(error.get("code")),
                    _text(error.get("message")),
                )
                for error in result.get("errors") or []
            ],
        ),
        "",
    ]
    return "\n".join(lines)


def render_markdown(result: Mapping[str, Any]) -> str:
    """Render one saved Metron result envelope. Identical JSON gives identical Markdown."""
    if not isinstance(result, Mapping):
        raise UnsupportedResultError("Expected a JSON object at the top level.")
    version = result.get("schema_version")
    if version != RESULT_SCHEMA_VERSION:
        raise UnsupportedResultError(
            f"Unsupported result schema_version {version!r}; "
            f"this renderer understands {RESULT_SCHEMA_VERSION!r}."
        )
    if result.get("status") == "invalid_input":
        return _render_invalid(result)

    case_id = _text(result.get("case_id")) or "unnamed case"
    lines = [f"# Metron report: {case_id}", ""]
    title = _text(result.get("title"))
    description = _text(result.get("description"))
    if title:
        lines += [f"**{title}**", ""]
    if description:
        lines += [description, ""]
    lines += _identity_block(result)
    lines.append("")
    lines += _render_inputs(result)
    lines += _render_assumptions(result)
    lines += _render_materials(result)
    lines += _render_candidates(result)
    lines += _render_selection(result)
    lines.append("Generated by `metron-report` from a saved Metron result envelope.")
    lines.append("")
    return "\n".join(lines)


def _write_stdout(markdown: str) -> None:
    """Write UTF-8 with LF newlines even when the console code page cannot encode it."""
    stream = sys.stdout
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is not None:
        try:
            reconfigure(encoding="utf-8", newline="\n")
        except (OSError, ValueError):
            pass
    stream.write(markdown)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="metron-report",
        description="Render a saved Metron result JSON envelope as Markdown.",
    )
    parser.add_argument("result_file", help="saved Metron result JSON")
    parser.add_argument(
        "-o", "--output", help="Markdown output path (default: stdout)"
    )
    args = parser.parse_args(argv)

    try:
        text = Path(args.result_file).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        print(f"metron-report: cannot read {args.result_file}: {exc}", file=sys.stderr)
        return 2
    try:
        result = json.loads(text)
    except ValueError as exc:
        print(f"metron-report: invalid JSON in {args.result_file}: {exc}", file=sys.stderr)
        return 2

    try:
        markdown = render_markdown(result)
    except UnsupportedResultError as exc:
        print(f"metron-report: {exc}", file=sys.stderr)
        return 2

    if args.output:
        Path(args.output).write_text(markdown, encoding="utf-8", newline="\n")
    else:
        _write_stdout(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
