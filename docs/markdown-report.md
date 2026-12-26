# Markdown report

`metron-report` renders one saved Metron result envelope as Markdown. It reads only the
saved JSON: it never re-runs the solver, looks up a material or parses a note to recover
evidence.

## Command

Save a result, then render it:

```powershell
python -m metron .\cases\support_arm_synthetic_extrusion.json --catalog .\metron\data\materials_catalog.json | Out-File -Encoding utf8 result.json
python -m metron.report_markdown result.json -o report.md
```

After `pip install .` the same renderer is the `metron-report` console script:

```powershell
metron-report result.json -o report.md
```

Omit `-o` to write to stdout. A worked example is
[`docs/examples/support_arm_synthetic_extrusion.report.md`](examples/support_arm_synthetic_extrusion.report.md).

## Behavior

- Input must be one JSON object with `schema_version = "1.0"`. Any other result version is
  rejected.
- Output is deterministic: identical JSON gives byte-identical Markdown. There is no
  timestamp, path or environment data in the report.
- Both output routes emit UTF-8 with LF-only newlines on every platform, so byte-preserving
  stdout redirection and `-o` produce the same bytes (including on Windows). PowerShell text
  pipelines can re-encode output; use `-o` for the exact report bytes there.
- An `invalid_input` envelope is rendered as a short validation-error report, not as an
  engineering result.
- Case-supplied text (titles, descriptions, names, provenance, notes, messages) is
  escaped so it cannot break Markdown tables or headings.
- Lengths are presented in mm and stresses in MPa, matching the envelope's `*_display`
  convention. Raw SI values stay in the JSON, and `*_display` strings are never used for a
  decision.

Exit codes:

| Code | Meaning |
|---:|---|
| `0` | Markdown written (also for an `invalid_input` envelope) |
| `2` | Unreadable file, invalid JSON, or unsupported result `schema_version` |

## What the report contains

1. Identity: status, tool and result versions, case ID.
2. Inputs and design limits, plus the case-file unit names.
3. Assumptions exactly as recorded in the envelope.
4. Materials: ID, name, product form, modulus, density, inline yield input and provenance.
5. Candidates: a summary table, then for every candidate four independent blocks:
   - **Governing constraint (numerical)**, the solver's `governing_constraint`, plus each
     check's utilization so the controlling check is traceable;
   - **Yield-evidence eligibility**, kept separate from the numerical control, with
     `lacks_applicable_evidence` when no record applies;
   - **Yield evidence**, the value used, its basis, applicability, catalog record, source
     document, source URL and page/table/row locator, product form and thickness interval,
     or why no record applies. A nominal yield calculation is labelled as such;
   - **Model-validity diagnostics**, a seven-field reported-only table (slenderness `L/t`,
     slender-beam applicability, applied-load `delta/L`, yield-limit small-deflection
     validity judged at the yield load, tip load at yield, self-weight and its tip
     deflection) with its thresholds restated. A warning callout follows the table when
     `slender_beam_applicable` or `yield_limit_small_deflection_valid` is false. Diagnostic
     values are reported only and never change a pass/fail decision, the governing
     constraint, or the selection. A candidate without a diagnostics block renders without
     this block.
6. Selection or the reason no candidate qualified, with failure counts.

## Versioning

The renderer supports result schema `1.0`. The v0.4.0 `diagnostics` block is additive;
saved v0.3.0 results already carry `yield_evidence`. A breaking result change
requires a new `schema_version`, at which point the renderer must be updated with it.
