# Metron JSON contract, version 1.0

This document defines the input case format and the stable result envelope used by Metron Milestone 1. The contract is intentionally independent of any LLM or UI: a shell command reads a JSON file, writes JSON to stdout, and sets an exit code.

This case document is also the cantilever exchange format: the versioned
(`schema_version = "1.0"`) payload that the CLI, the `hephaistos.Metron` API and a future
Hermes module exchange. It already carries the beam, constraints, stock options and
material evidence references, so the API milestone did not change it.
Compatibility rules:

- `schema_version` is required and must be exactly `"1.0"`; anything else is rejected
  with `unsupported_schema`.
- The format is strict: unknown fields, unit-bearing strings and mixed units are rejected
  rather than guessed at.
- A breaking change requires a new `schema_version`, updated tests and a migration note;
  existing case files remain valid for their declared version.
- Result envelopes carry their own `schema_version` and `tool_version`; consumers must
  check them before reading fields.

## 1. Input case

A case file is one UTF-8 JSON object, with or without a byte-order mark, with this shape:

```json
{
  "schema_version": "1.0",
  "case_id": "support-arm-reference",
  "title": "Robocon support arm: stock-thickness check",
  "description": "Illustrative synthetic-fixture teaching case.",
  "beam": {
    "length_mm": 100.0,
    "width_mm": 20.0,
    "tip_force_n": 10.0
  },
  "constraints": {
    "max_tip_deflection_mm": 0.50,
    "min_yield_safety_factor": 2.0
  },
  "stock_thicknesses_mm": [3.0, 4.0, 5.0],
  "materials": [
    {
      "id": "SYN-AL-01",
      "name": "Synthetic aluminium-like teaching material 01",
      "provenance": "Synthetic fixture; not a real alloy and not design data.",
      "elastic_modulus_gpa": 70.0,
      "density_kg_m3": 2700.0,
      "yield_strength_mpa": 150.0
    }
  ]
}
```

### Required top-level fields

| Field | Type | Rule |
|---|---|---|
| `schema_version` | string | Must be exactly `"1.0"`. |
| `case_id` | string | Non-empty. Echoed in the result. |
| `beam` | object | See beam fields. |
| `constraints` | object | See constraint fields. |
| `stock_thicknesses_mm` | array of numbers | At least one unique positive value, in mm. |
| `materials` | array of objects | At least one material; IDs must be unique. |

Optional: `title`, `description` (strings, may be empty).

### `beam`

| Field | Unit | Rule |
|---|---|---|
| `length_mm` | mm | Finite and > 0. |
| `width_mm` | mm | Finite and > 0; perpendicular to the load. |
| `tip_force_n` | N | Finite and > 0; downward load at the free end. |

Thickness is not a beam field; it comes from each `stock_thicknesses_mm` entry. Thickness is the dimension parallel to the load (the bending direction).

### `constraints`

| Field | Unit | Rule |
|---|---|---|
| `max_tip_deflection_mm` | mm | Finite and > 0. Equality passes. |
| `min_yield_safety_factor` | dimensionless | Finite and > 0. Equality passes. |

### `materials[]`

Every material needs all six fields.

| Field | Unit | Rule |
|---|---|---|
| `id` | string | Non-empty and unique in the case. Appears in every result. |
| `name` | string | Non-empty human label. |
| `provenance` | string | Non-empty source/limitations label. Required so invented properties cannot masquerade as datasheet data. |
| `elastic_modulus_gpa` | GPa | Finite and > 0. |
| `density_kg_m3` | kg/m³ | Finite and > 0. |
| `yield_strength_mpa` | MPa | Finite and > 0. |
| `catalog_id` (optional) | string | Connects the material to a record in the supplied catalog. |
| `product_form` (optional) | string | Declares the stock form, for example `extrusion` or `plate`. A catalog yield record that specifies `product_form` only supports a case that declares the same form. |

There is no generic `units` field, no unit-bearing string such as `"10 N"`, and no inferred unit. Unknown fields are rejected. Use explicit suffixes exactly as listed. This prevents an ambiguous or silently mixed-unit case.

### Validation and SI conversion

At the input boundary only:

- mm → m
- GPa → Pa
- MPa → Pa
- N and kg/m³ are unchanged

The solver receives SI values. All result values whose field name ends in `_m`, `_pa`, `_m4`, `_kg`, `_n` or `_kg_m3` are in SI units. Display strings are explicitly named and are not inputs to any decision.

Malformed JSON, unreadable files and any validation issue produce `status = "invalid_input"`. Nothing is evaluated in that case. Validation reports all detected issues it can collect in one pass, each with a JSON path, stable code and message.

## 2. Physics contract

A candidate is a material/thickness pair. For each pair:

```text
I  = b t^3 / 12
σ  = F L (t/2) / I
δ  = F L^3 / (3 E I)
m  = ρ b t L
SF = S_y / σ

pass_deflection = δ <= max_tip_deflection_m
pass_strength   = SF >= min_yield_safety_factor
pass_evidence   = catalog_id is absent or yield_evidence.applies
feasible        = pass_deflection and pass_strength and pass_evidence
```

Selection: minimum unrounded `mass_kg` over feasible candidates. Exact mass ties: `material_id` ascending by Unicode code point, then `thickness_m` ascending.

`E` and `ρ` are the values resolved by the modulus and density rule in section 3.
`S_y` is the yield value actually used for the candidate, from the yield evidence
rule in section 3.

Supported mechanical model: Euler–Bernoulli bending of a straight, slender, homogeneous, isotropic, linearly elastic prismatic beam, ideal clamp, static transverse point load at the free end, small deflections. The full assumptions are echoed in the result.

## 3. Result envelope

The selection CLI prints one JSON object per case. Examples in this document show the current
0.4.0 candidate contract; the published v0.3.0 wheel emits the same schema with
`tool_version` `"0.3.0"` and without the additive fields introduced here.

```json
{
  "schema_version": "1.0",
  "tool": "metron",
  "tool_version": "0.4.0",
  "status": "feasible",
  "case_id": "support-arm-reference",
  "title": "...",
  "description": "...",
  "assumptions": {
    "model": "...",
    "bending_orientation": "...",
    "load_convention": "...",
    "constraint_rule": "...",
    "mass_definition": "...",
    "selection_rule": "...",
    "numerical_precision": "..."
  },
  "units": {
    "case_file": {"length_mm": "millimetre", "...": "..."},
    "raw_output": {"mass_kg": "kilogram", "...": "..."},
    "display_fields": "..."
  },
  "inputs": {
    "beam": {"length_m": 0.1, "width_m": 0.02, "tip_force_n": 10.0},
    "constraints": {
      "max_tip_deflection_m": 0.0005,
      "min_yield_safety_factor": 2.0
    },
    "stock_thicknesses_m": [0.003, 0.004, 0.005]
  },
  "materials": [
    {
      "id": "SYN-AL-01",
      "name": "...",
      "provenance": "...",
      "elastic_modulus_pa": 70000000000.0,
      "elastic_modulus_gpa_display": "70",
      "density_kg_m3": 2700.0,
      "yield_strength_pa": 150000000.0,
      "yield_strength_mpa_display": "150"
    }
  ],
  "candidates": [
    {
      "material_id": "SYN-AL-01",
      "material_name": "...",
      "provenance": "...",
      "thickness_m": 0.004,
      "thickness_mm_display": "4",
      "second_moment_m4": 1.0666666666666667e-10,
      "max_bending_stress_pa": 18750000.0,
      "max_bending_stress_mpa_display": "18.75",
      "tip_deflection_m": 0.00044642857142857147,
      "tip_deflection_mm_display": "0.446429",
      "mass_kg": 0.0216,
      "mass_g_display": "21.6",
      "yield_safety_factor": 8.0,
      "yield_safety_factor_display": "8",
      "checks": {
        "tip_deflection": {
          "value_m": 0.00044642857142857147,
          "limit_m": 0.0005,
          "passes": true
        },
        "yield_safety": {
          "value": 8.0,
          "minimum": 2.0,
          "passes": true
        }
      },
      "meets_all_constraints": true,
      "rejection_reasons": []
    }
  ],
  "selection": {
    "selected": {
      "material_id": "SYN-AL-01",
      "material_name": "...",
      "thickness_m": 0.004,
      "thickness_mm_display": "4",
      "mass_kg": 0.0216,
      "mass_g_display": "21.6"
    },
    "rule": "Lowest mass_kg. Exact ties are resolved by ...",
    "evaluated_count": 3,
    "feasible_count": 2,
    "failure_counts": {
      "tip_deflection": 1,
      "yield_safety": 0,
      "either_constraint": 1
    },
    "failed_constraints": [],
    "reason": null
  }
}
```

### Statuses

| `status` | Meaning | Exit code | `selection.selected` |
|---|---|---:|---|
| `feasible` | At least one pair passes both numerical checks and meets the evidence requirement. | 0 | object |
| `no_feasible_candidate` | No pair qualifies. This is a valid engineering result. | 1 | `null` |
| `invalid_input` | Case, catalog or numerical range error. No selection is returned. | 2 | absent |

### Candidate fields

Every candidate, feasible or rejected, includes:

- the material ID, name and provenance;
- `thickness_m` and SI results for `I`, stress, deflection, mass and safety factor;
- full-precision raw values plus `_display` strings;
- explicit `checks.tip_deflection` and `checks.yield_safety` objects with the raw value, limit and boolean;
- `meets_all_constraints`;
- `rejection_reasons`, a list of `{"code", "message"}`;
- `yield_evidence`, the structured record of the yield actually used (see below).

`yield_evidence` is produced by the solver's resolution step, not inferred from a material ID or a note:

| Field | Meaning |
|---|---|
| `value_pa`, `value_mpa_display` | Yield used for the safety factor. |
| `basis` | `minimum`, `typical` or `inline` (the case's own teaching value). |
| `from_catalog` | Whether a catalog record supplied the value. |
| `applies` | Whether that record applies to this stock. |
| `catalog_id` | Referenced catalog record, if any. |
| `document_identity`, `source_url`, `source_location`, `source_note` | Source, URL and page/table/row locator of an applicable record. |
| `product_form`, `thickness_interval_mm` | Stock conditions the record covers. |
| `missing`, `reason` | Stable code and explanation when `applies` is false. |
| `nominal` | True when a catalog-backed case fell back to its inline value. |

Each candidate also reports the numerical control separately from evidence eligibility:

| Field | Meaning |
|---|---|
| `governing_constraint` | `tip_deflection` or `yield_safety_factor`: the check using the larger fraction of its limit under the values used. |
| `deflection_utilization` | Tip deflection divided by its limit. |
| `yield_utilization` | Minimum safety factor divided by the achieved safety factor. |

`governing_property` keeps its previous descriptive value (for example
`yield_safety_factor (extrapolated)`) for compatibility; `governing_constraint` is the numerical
control and does not imply that the yield evidence is eligible.

These are additive fields: `schema_version` stays `"1.0"` and existing fields are unchanged.

### Model-validity diagnostics

Each candidate carries a `diagnostics` object that says where the closed-form model is still a fair
teaching model. No diagnostic value takes part in a pass/fail check or in the selection.

| Field | Meaning |
|---|---|
| `slenderness_ratio` | `L / t`. Euler-Bernoulli bending is defended at `L / t >= 10`. |
| `slender_beam_applicable` | True when `slenderness_ratio >= 10.0`. |
| `deflection_to_length_ratio` | This candidate's `tip_deflection_m / length_m`. Small-deflection guidance holds at `<= 0.05`. |
| `yield_limit_small_deflection_valid` | True when the tip load that first reaches `min_yield_safety_factor` still keeps `delta / L <= 0.05`. Judged at the yield load, not at the applied load. |
| `max_tip_load_yield_n` | Applied tip load at which the yield safety factor equals `min_yield_safety_factor` exactly. |
| `self_weight_n` | `m g` with `g = 9.80665 m/s²`. |
| `self_weight_tip_deflection_m`, `self_weight_tip_deflection_mm_display` | Tip deflection under uniform self-weight, `W L³ / (8 E I)`, equal to the deflection under a tip load of `3 W / 8`. Reported, never applied, so the limits stay those of the point-load model. |

A diagnostic outside the positive finite numeric range is `null`, as are any flags
that depend on it. Other diagnostics remain available. This applies to both the
selection report and load envelope. Required selection quantities and required
envelope loads still raise `numerical_range` when unrepresentable.

`assumptions.diagnostics` states the thresholds, `assumptions.self_weight` explains the cross-check, and
`units.raw_output` declares a unit for each numeric diagnostic.

Stable rejection codes:

- `tip_deflection_exceeds_limit`
- `yield_safety_below_minimum`
- `lacks_applicable_evidence` when a material references a catalog and the candidate lacks a uniquely applicable yield record.

A yield record is applicable only when its documented thickness interval contains the
candidate thickness and, if it names a `product_form`, the case material declares the same
form. A missing form declaration is a mismatch. The candidate's `yield_evidence.missing`
and `yield_evidence.reason` identify the failure. A direct `evaluate_case` call without
a catalog marks catalog-backed candidates ineligible (`catalog_missing`).

The CLI requires `--catalog` if any material sets `catalog_id`. Omitting it produces `invalid_input` with error code `catalog_required`.

See [Add your own stock data](material-catalog.md) for the catalog template, source fields and applicability rules.

### Modulus and density resolution

`elastic_modulus_gpa` and `density_kg_m3` are resolved per candidate from the
material's catalog record (`catalog_id`), independently of the order of the
rows in the catalog:

- Inline material (`catalog_id` absent): the case's inline value.
- Exactly one catalog row applies at the candidate thickness: its `value_gpa`
  (GPa converted to Pa) or `value_kg_m3` (kg/m³ unchanged).
- No row applies (the property is absent, or every interval excludes the
  thickness): the case's inline value.
- Two or more rows apply: `invalid_input` with error code `invalid_catalog` and
  exit code 2. No selection is produced.

A row applies when its `thickness_interval_mm` contains the thickness, or when
the interval is `null`, which states that the value is offered at every
thickness. Endpoint inclusion follows the interval as written: `"(0, 3]"` and
`"(3, 6]"` each cover exactly one of 3 mm and 3.001 mm, while `"(0, 3]"` and
`"[3, 6]"` both cover 3 mm and are rejected as ambiguous. A broad (`null`)
row and a thickness-specific row always overlap. Two applicable rows are
ambiguous even when their numbers are equal; the solver does not pick the
first or last row, average them, or prefer the inline value.

A row whose value field is `null` is missing an authoritative value and is
rejected with `invalid_catalog`; it is not skipped and does not fall back to
the inline value. The yield template's `null` marker is not applied to modulus
or density. A row that omits the value field, or gives a non-numeric, boolean,
non-finite or non-positive value, or gives an interval other than two finite
bounds or `null`, is rejected with `invalid_catalog` when it claims the
candidate thickness, rather than silently falling back to the inline value.
The converted SI value must also be finite.
Only `value_gpa` and `value_kg_m3` are read; `value_pa` and `value_g_cm3` are
convenience fields and never affect a calculation. Catalog material IDs must be
unique.

`invalid_catalog` is distinct from `lacks_applicable_evidence`. The former means
the catalog cannot be resolved into one deterministic design (CLI exit code 2,
an `invalid_input` envelope with no selection). The latter rejects an individual pair
whose catalog-backed yield lacks a uniquely applicable sourced record. The selection CLI
returns `no_feasible_candidate` (exit 1) only if no pair qualifies.

Multiple codes may appear for a candidate in the order listed above.

### No-feasible selection fields

For `no_feasible_candidate`:

- `selection.selected` is `null`.
- `selection.failed_constraints` lists failures seen among the candidates in the order `tip_deflection`, `yield_safety`, `lacks_applicable_evidence`.
- `selection.failure_counts` counts each numerical failure separately; `either_constraint`
  counts all rejected pairs, including those rejected solely for lack of evidence.
- `selection.reason` is a human-readable summary.

For a feasible selection, `failed_constraints` is an empty list and `reason` is `null`.

### Invalid input envelope

```json
{
  "schema_version": "1.0",
  "tool": "metron",
  "tool_version": "0.4.0",
  "status": "invalid_input",
  "case_file": "path/as/given.json",
  "errors": [
    {
      "path": "$.beam.length_mm",
      "code": "not_positive",
      "message": "Number must be greater than zero."
    }
  ]
}
```

Error codes are stable strings such as `missing_field`, `unknown_field`, `wrong_type`, `non_finite`, `not_positive`, `out_of_range`, `duplicate_value`, `empty_value`, `unsupported_schema`, `invalid_json`, `file_not_found` and `file_unreadable`.

In the CLI envelope, `invalid_catalog` (path `$.catalog` or the offending record, exit code `2`) reports an unreadable or malformed catalog, a duplicated catalog material ID, or an ambiguous or unusable `elastic_modulus_gpa`/`density_kg_m3` row at a candidate thickness. The `path` names the catalog material and property, for example `$.catalog.materials[SYN-AL-B].properties[elastic_modulus_gpa]`, and the message is built from sorted details so it does not depend on row order.

`out_of_range` means a finite input became non-finite or underflowed to zero when converted to SI. `numerical_range` means the inputs were individually valid, but a finite result could not be represented safely during evaluation; it is reported with the same `invalid_input` envelope and exit code `2`, never as a successful no-feasible result.

## 4. Teaching load envelope

`python -m metron --envelope <case.json>` and `Metron.from_file(...).envelope()` return the
per-stock-thickness limit view instead of a single selection. It answers, for every supplied
material and stock thickness, the tip load at which each constraint is exactly met:

```json
{
  "schema_version": "1.0",
  "tool": "metron",
  "tool_version": "0.4.0",
  "mode": "load_envelope",
  "input_policy": "Every supplied material is evaluated against every supplied stock thickness. Materials may carry catalog IDs resolved through a validated catalog; when a material carries catalog IDs the catalog is required. A pair whose yield evidence is not applicable is withheld: yield_limit_n is null rather than estimated. Limits are the applied tip loads at which one constraint is exactly met; self-weight is reported but not included, matching the point-load model.",
  "case_id": "support-arm-reference",
  "inputs": {"beam": {}, "constraints": {}, "stock_thicknesses_m": []},
  "assumptions": {},
  "limits": [
    {
      "material_id": "SYN-AL-01",
      "thickness_mm": 3.0,
      "mass_g": 16.2,
      "deflection_limit_n": 4.725,
      "yield_limit_n": 22.5,
      "governing_limit_n": 4.725,
      "governing_limit_n_display": "4.725",
      "governing_constraint": "deflection",
      "load_reserve_ratio": 0.4725,
      "load_reserve_ratio_display": "0.4725",
      "load_reserve_passes": false,
      "passes": false,
      "evidence_status": "inline",
      "failed_constraints": ["tip_deflection"],
      "diagnostics": {}
    }
  ],
  "summary": {
    "evaluated_count": 3,
    "governing_constraint_counts": {"deflection": 3, "yield": 0, "both": 0},
    "passing_pair_count": 2,
    "withheld_pair_count": 0,
    "min_load_reserve_ratio": 0.4725,
    "max_load_reserve_ratio": 2.1875
  }
}
```

| Field | Meaning |
|---|---|
| `deflection_limit_n` | Applied tip load at which the tip deflection equals `max_tip_deflection_m`. |
| `yield_limit_n` | Applied tip load at which the yield safety factor equals `min_yield_safety_factor`; `null` when the pair is withheld. |
| `governing_limit_n` | `min(deflection_limit_n, yield_limit_n)`; `null` when the pair is withheld. |
| `governing_constraint` | `deflection`, `yield`, `both` when the two limits agree within a 1e-12 relative tolerance, or `lacks_applicable_evidence` for a withheld pair. |
| `load_reserve_ratio` | `governing_limit_n / tip_force_n`: how far the applied tip load is from the governing limit; `null` when the pair is withheld. |
| `load_reserve_passes` | Same solver verdict as `passes`, using the unrounded checks; always false when the pair is withheld. |
| `passes` | True when the pair meets every constraint (same verdict as `load_reserve_passes`); always false when withheld. |
| `evidence_status` | `inline` (case's own values), `catalog` (resolved through the catalog) or `withheld` (no applicable yield evidence). |
| `failed_constraints` | All failures in order: `tip_deflection`, `yield_safety`, `lacks_applicable_evidence` when applicable. Empty when `passes` is true. |
| `diagnostics` | `slenderness_ratio`, `slender_beam_applicable`, `deflection_to_length_ratio`, `yield_limit_small_deflection_valid`, `max_tip_load_yield_n`, `self_weight_n`, `self_weight_tip_deflection_mm`. |

Catalog-backed cases are evaluated through the explicit catalog, exactly like the result envelope:
`python -m metron --envelope <case.json> --catalog <catalog.json>`. A case whose materials carry
`catalog_id` without `--catalog` is rejected with `invalid_input`, error code `catalog_required`
(path `$.catalog`) and exit code `2`; an unreadable or malformed catalog or ambiguous modulus
or density rows give `invalid_catalog`. `numerical_range` is reported as in the result envelope.

Yield evidence is fail-closed. When no catalog yield record applies to a material at a stock
thickness, the pair is withheld instead of estimated: `yield_limit_n`, `governing_limit_n`,
`governing_limit_n_display`, `load_reserve_ratio` and `load_reserve_ratio_display` are `null`,
`governing_constraint` is `lacks_applicable_evidence`, `evidence_status` is `withheld`,
`failed_constraints` includes `lacks_applicable_evidence` alongside any numerical failures,
and `passes` and `load_reserve_passes` are false. The pair still reports `deflection_limit_n`,
`mass_g` and `diagnostics`. For a withheld pair, `max_tip_load_yield_n` and
`yield_limit_small_deflection_valid` use the nominal inline yield for screening only. Withheld
pairs are counted in `summary.withheld_pair_count` and in `summary.governing_constraint_counts`;
they never count as passing and are excluded from `min_load_reserve_ratio` and
`max_load_reserve_ratio`.

`--envelope` exits `0` when at least one pair passes (`summary.passing_pair_count > 0`), `1` when
the envelope is valid but no pair passes (including a case whose pairs are all withheld), and `2`
for invalid input, including `catalog_required` and `invalid_catalog`.

`python -m metron.envelope <case.json>` keeps rendering the same rows as CSV with the columns
`material_id`, `thickness_mm`, `mass_g`, `deflection_limit_n`, `yield_limit_n`,
`governing_limit_n`, `governing_constraint` and `load_reserve_ratio`. Pass `--catalog` to evaluate
a catalog-backed case. Inline cases need no catalog. If a required catalog is missing or any pair
has withheld limits, the command writes the reason to standard error, leaves stdout empty and
exits `2`. CSV retains its CRLF record terminators.

### Structured JSON output from the envelope entry point

`python -m metron.envelope <case.json> [--catalog <catalog.json>] --json` emits the same payload as
`python -m metron --envelope` (both call `metron.envelope.envelope_dict`) instead of CSV rows. The
payload includes `limits[]` with the per-pair `diagnostics` object listed above, and withheld pairs
carry the withheld form explicitly: `evidence_status` is `withheld`, `yield_limit_n`,
`governing_limit_n` and `load_reserve_ratio` are `null`, `governing_constraint` is
`lacks_applicable_evidence`, and `passes` is false. Nothing is estimated or dropped.

The JSON route exits `0` on any valid input, including a case whose pairs are all withheld, because
the payload can represent withheld evidence without inventing a number. That differs from the CSV
route above, which exits `2` rather than print a `null` row. Invalid input — an unreadable case,
`catalog_required` when materials carry `catalog_id` without `--catalog`, or `invalid_catalog` —
exits `2` with the reason on standard error. The JSON route does not use the `--envelope` pass-count
exit scheme (`0` when a pair passes, `1` when none does). The payload is written as UTF-8 JSON with
two-space indentation; it parses to the same object as `--envelope`, though the serialized text is
not promised to be byte-identical because the CLI escapes non-ASCII by default. Every JSON stdout
route — `python -m metron`, `--envelope`, and `python -m metron.envelope --json` — writes LF-only
newlines on every platform, so redirected stdout and captured stdout are byte-identical for a given
route.

## 5. API surface

The public Python entry point is `hephaistos.Metron`:

```python
from hephaistos import Metron

result = Metron.from_file(
    "cases/support_arm_synthetic_extrusion.json",
    catalog="metron/data/materials_catalog.json",
).report()
```

See [`python-api.md`](python-api.md) for catalog inputs, errors and the result fields a
report can rely on. The same calculation is also available as ordinary Python functions:

```python
from metron import load_case_file, evaluate_case, report_dict

case = load_case_file("cases/support_arm_reference.json")
evaluation = evaluate_case(case)
result = report_dict(evaluation)
```

Individual SI functions are `second_moment_of_area`, `maximum_bending_stress`, `tip_deflection`, `beam_mass` and `yield_safety_factor` in `metron.beam`.

This contract is versioned by `schema_version`. Breaking changes require a new schema version and updated tests.
