# Python API

`from hephaistos import Metron` is the small public entry point. It loads or
constructs one cantilever case through the same validation as the CLI, takes an
explicit catalog when the case references one, and runs the existing solver.

The [example notebook](examples/metron-python-api.ipynb) runs a synthetic
case, saves the JSON report, and shows how to read the decision and yield
evidence.

For uncertainty analysis, see [uncertainty analysis](uncertainty.md) for
the optional `hephaistos.uq` API. It uses inline material properties only.
Install `hephaistos-metron==0.3.0` to try it, or use the source tree.

## Copy-paste example

Run from the repository root (or any directory after `pip install .`):

```python
from hephaistos import Metron

result = Metron.from_file(
    "cases/support_arm_synthetic_extrusion.json",
    catalog="metron/data/materials_catalog.json",
).report()

print(result["status"])                                   # feasible
print(result["selection"]["selected"]["thickness_mm_display"])  # 4
print(result["selection"]["selected"]["mass_g_display"])  # 21.6
```

The matching CLI command is:

```powershell
python -m metron .\cases\support_arm_synthetic_extrusion.json --catalog .\metron\data\materials_catalog.json
```

Both produce the same result envelope; the API returns it as a Python dict.

## Installed use (outside the checkout)

After `pip install .`, run from any directory. Give an explicit path to the case JSON and
locate the packaged catalog with `importlib.resources` instead of a repository path:

```python
import json
from importlib import resources

from hephaistos import Metron

case_path = r"C:\work\my_case.json"  # explicit path to a Metron case JSON
catalog_resource = resources.files("metron").joinpath("data/materials_catalog.json")
catalog = json.loads(catalog_resource.read_text(encoding="utf-8"))

result = Metron.from_file(case_path, catalog=catalog).report()
print(result["status"], result["selection"]["selected"]["mass_g_display"])
```

If you prefer a filesystem path, `resources.as_file(catalog_resource)` yields one inside a
`with` block while the resource is open. Both forms work for directory and zipped installs.

## Entry points

> **Unreleased v0.4.0 candidate.** The catalog-backed `.envelope()` behavior
> below is on the development branch only; the published 0.3.0 wheel's envelope
> accepts inline cases.

| Call | Use |
|---|---|
| `Metron.from_file(path, catalog=...)` | Load and validate a JSON case file. |
| `Metron.from_dict(document, catalog=...)` | Validate an already-parsed case document. |
| `Metron(case, catalog=...)` | Wrap a `metron.case.Case` obtained from `load_case_file` or `parse_case_document`. |
| `.evaluate()` | Return the solver's `Evaluation`. |
| `.report()` | Return the stable JSON-ready result dict, identical to the CLI output. |
| `.envelope()` | Return the teaching load envelope: per stock thickness, the deflection limit, yield limit, governing constraint, load reserve and `passes` verdict, using the case's inline values and the bound catalog. |
| `.select()` | Return the selected `CandidateResult`, or `None`. |

`catalog` may be a path (`str` or `Path`), an already-loaded mapping, or `None`. If any
material sets `catalog_id`, `None` raises `CaseValidationError` with code
`catalog_required`, matching the CLI's `invalid_input` envelope. A missing or malformed
catalog raises the same exception type with code `invalid_catalog`.

Catalog problems that depend on the candidate thickness are found during evaluation,
because a thickness interval decides whether a row applies. If a catalog record for
`elastic_modulus_gpa` or `density_kg_m3` is ambiguous (two or more rows apply at the same
thickness) or unusable at a candidate thickness, `.evaluate()`, `.report()` and
`.select()` raise `CaseValidationError` with code `invalid_catalog` and the offending
record's path, for example
`$.catalog.materials[SYN-AL-B].properties[elastic_modulus_gpa]`. No partial selection is
returned. The CLI prints the same message and exits `2`. Direct `metron.solver.evaluate_case`
callers receive `metron.catalog.CatalogResolutionError` (also exported from `metron`).

`.envelope()` uses the same bound catalog as `.report()`. A catalog-backed case needs an
explicit catalog: without one, `.envelope()` raises `CaseValidationError` with code
`catalog_required` at `$.catalog` (CLI exit `2`). An unreadable or malformed catalog raises
`invalid_catalog`; a catalog loaded from an invalid path or mapping fails in `Metron.from_file` /
`Metron(...)` the same way. When the catalog has no yield record that applies to a material at a
stock thickness, that pair is withheld rather than estimated: `yield_limit_n`,
`governing_limit_n` and `load_reserve_ratio` are `None`, `governing_constraint` is
`"lacks_applicable_evidence"`, `evidence_status` is `"withheld"` and `passes` is `False`. Withheld
pairs are counted in `summary["withheld_pair_count"]` and never count as passing.

## Errors

`hephaistos.CaseValidationError` carries a tuple of issues, each with `path`, `code` and
`message`. The codes are the CLI's stable codes: `catalog_required`, `invalid_catalog`,
`unsupported_schema`, `missing_field`, `unknown_field`, `wrong_type`, `not_positive`,
`out_of_range`, `duplicate_value`, `empty_value`, `invalid_json`, `file_not_found` and
`file_unreadable`.

```python
from hephaistos import CaseValidationError, Metron

try:
    Metron.from_file("cases/support_arm_withheld_10mm.json")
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
| Candidates | `material_id`, `thickness_m`, `second_moment_m4`, `max_bending_stress_pa`, `tip_deflection_m`, `mass_kg`, `yield_safety_factor`, `checks.tip_deflection`, `checks.yield_safety`, `meets_all_constraints`, `rejection_reasons[].code/message`, `outcome_category`, `governing_property`, `governing_source`, `uses_typical`, `reference_note`, `yield_evidence` (value, basis, applies, catalog source with URL and locator, product form, thickness interval, missing reason, nominal flag), `governing_constraint`, `deflection_utilization`, `yield_utilization`, `diagnostics` (`slenderness_ratio`, `slender_beam_applicable`, `deflection_to_length_ratio`, `yield_limit_small_deflection_valid`, `max_tip_load_yield_n`, `self_weight_n`, `self_weight_tip_deflection_m`, `self_weight_tip_deflection_mm_display`) |
| Selection | `selection.selected` (`material_id`, `material_name`, `thickness_m`, `mass_kg`), `rule`, `evaluated_count`, `feasible_count`, `failure_counts`, `failed_constraints`, `reason` |
| Context | `assumptions` and `units`, which a report should reproduce rather than restate |

`status` is `feasible`, `no_feasible_candidate`, or (for the CLI only) `invalid_input`.
A report should quote the rejection code list for every rejected candidate and state the
catalog evidence used (`governing_source`, `uses_typical`).
