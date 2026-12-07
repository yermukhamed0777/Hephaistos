# Python API

`from hephaistos import Metron` is the small public entry point. It loads or
constructs one cantilever case through the same validation as the CLI, takes an
explicit catalog when the case references one, and runs the existing solver.

## Copy-paste example

Run from the repository root (or any directory after `pip install .`):

```python
from hephaistos import Metron

result = Metron.from_file(
    "cases/support_arm_6061_t6_extrusion.json",
    catalog="metron/data/materials_catalog.json",
).report()

print(result["status"])                                   # feasible
print(result["selection"]["selected"]["thickness_mm_display"])  # 4
print(result["selection"]["selected"]["mass_g_display"])  # 21.6
```

The matching CLI command is:

```powershell
python -m metron .\cases\support_arm_6061_t6_extrusion.json --catalog .\metron\data\materials_catalog.json
```

Both produce the same result envelope; the API returns it as a Python dict.

## Entry points

| Call | Use |
|---|---|
| `Metron.from_file(path, catalog=...)` | Load and validate a JSON case file. |
| `Metron.from_dict(document, catalog=...)` | Validate an already-parsed case document. |
| `Metron(case, catalog=...)` | Wrap a `metron.case.Case` obtained from `load_case_file` or `parse_case_document`. |
| `.evaluate()` | Return the solver's `Evaluation`. |
| `.report()` | Return the stable JSON-ready result dict, identical to the CLI output. |
| `.select()` | Return the selected `CandidateResult`, or `None`. |

`catalog` may be a path (`str` or `Path`), an already-loaded mapping, or `None`. If any
material sets `catalog_id`, `None` raises `CaseValidationError` with code
`catalog_required`, matching the CLI's `invalid_input` envelope. A missing or malformed
catalog raises the same exception type with code `invalid_catalog`.

## Errors

`hephaistos.CaseValidationError` carries a tuple of issues, each with `path`, `code` and
`message`. The codes are the CLI's stable codes: `catalog_required`, `invalid_catalog`,
`unsupported_schema`, `missing_field`, `unknown_field`, `wrong_type`, `not_positive`,
`out_of_range`, `duplicate_value`, `empty_value`, `invalid_json`, `file_not_found` and
`file_unreadable`.

```python
from hephaistos import CaseValidationError, Metron

try:
    Metron.from_file("cases/support_arm_6061_t6_10mm.json")
except CaseValidationError as error:
    print([issue.code for issue in error.issues])  # ['catalog_required']
```

## Result fields a Markdown report can rely on

`report()` returns the versioned envelope from
[`json-contract.md`](json-contract.md). For a report, use the raw fields for decisions and
the `*_display` fields only for presentation.

| Block | Fields |
|---|---|
| Identity | `schema_version`, `tool`, `tool_version`, `status`, `case_id`, `title`, `description` |
| Inputs | `inputs.beam` (`length_m`, `width_m`, `tip_force_n`), `inputs.constraints`, `inputs.stock_thicknesses_m` |
| Materials | `materials[].id`, `name`, `provenance`, `product_form`, `elastic_modulus_pa`, `density_kg_m3`, `yield_strength_pa` and their `*_display` values |
| Candidates | `material_id`, `thickness_m`, `second_moment_m4`, `max_bending_stress_pa`, `tip_deflection_m`, `mass_kg`, `yield_safety_factor`, `checks.tip_deflection`, `checks.yield_safety`, `meets_all_constraints`, `rejection_reasons[].code/message`, `outcome_category`, `governing_property`, `governing_source`, `uses_typical`, `reference_note` |
| Selection | `selection.selected` (`material_id`, `material_name`, `thickness_m`, `mass_kg`), `rule`, `evaluated_count`, `feasible_count`, `failure_counts`, `failed_constraints`, `reason` |
| Context | `assumptions` and `units`, which a report should reproduce rather than restate |

`status` is `feasible`, `no_feasible_candidate`, or (for the CLI only) `invalid_input`.
A report should quote the rejection code list for every rejected candidate and state the
catalog evidence used (`governing_source`, `uses_typical`).
