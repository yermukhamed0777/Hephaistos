# Add your own stock data to Metron

Copy the [blank catalog template](material-catalog.template.json) to
`my_catalog.json` in your working folder. If you installed Metron from PyPI,
use GitHub's **Download raw file** button for the template and save it there.
Use a separate catalog for your stock
so you can keep it with the matching case and reuse it as supplied to Metron.

The template uses `null` for unknowns. It contains no property values. For a
completed teaching example and a matching case, see
[synthetic extrusion selection](synthetic-extrusion-selection.md).

## 1. Record the stock and its sources

Give each stock definition a unique, stable `id`. Record its **grade, temper
or condition, and product form** in `name` or `provenance`. Add the supplier,
specification and, where relevant, the heat or lot ID that ties the material
certificate to the stock. Use separate IDs for conditions or product forms
that rely on different evidence.

Keep one property object per source row or applicability range. Enter finite,
positive numbers in the units below. If you convert a value, keep the original
value and units in the evidence note.

| Property | Enter the numeric value in |
| --- | --- |
| `elastic_modulus_gpa` | `value_gpa` (GPa) |
| `density_kg_m3` | `value_kg_m3` (kg/m³) |
| `yield_strength_mpa` | `value_mpa` (MPa) |

Record the following alongside each value.

| Catalog field | What to record |
| --- | --- |
| `typical_or_minimum` | `typical` for a typical value or `minimum` for a documented minimum. Preserve the source's stated basis. A typical yield value is screening data. |
| `document_identity` | Issuer, document title or ID, and revision or date. For a certificate, include the ID that ties it to the stock when you can share it. |
| `url` | A link to the exact source when available. Use `null` for a local or private document and retain the identified copy. |
| `page_table_row` | A locator that lets a reviewer find the number, such as a page, table and row, or a certificate section. |
| `condition_or_form`, `temperature_c` | Document the stated condition and test temperature. Put any additional test direction, method or limitation in the applicability note. |
| `source_applicability` | Explain which stock the value covers and why. A yield record needs a nonempty note to qualify. |
| `product_form` | Set this on the yield record to the actual stock form, such as `sheet`, `plate` or `extrusion`. Use the same label in the case. |
| `thickness_interval_mm` | Record the source's finite thickness bounds in mm, preserving endpoint inclusion. In `"[3, 6)"`, 3 mm applies and 6 mm falls outside. |

Use `null` when the yield source has no documented thickness bounds. If a
source applies to a single tabulated size and gives no range, keep that
limitation in the note. Metron's catalog intervals require two distinct finite
bounds. Only enter bounds that the source supports. When using several rows
for one property, keep their thickness ranges disjoint for the same form. For
example, `"[3, 6)"` and `"[6, 10]"` assign 6 mm to exactly one row.

Metron checks the yield number, declared basis, nonempty applicability note,
thickness interval and any declared yield product form. It reports the source
identity, URL and locator when provided. The author must establish that the
grade, temper, test condition and source actually match the stock. Use the
catalog record for stiffness and density only across the stock and conditions
its source covers. For these properties Metron uses the first usable row for
the thickness, or the inline value when there is no usable row. A `null`
interval for these two properties makes the row available at every thickness.

## 2. Connect a case to the catalog

Start with a copy of the [reference case](../cases/support_arm_reference.json)
or your own cantilever case. Replace the geometry, loading, criteria and
available thicknesses with the case inputs you want to evaluate. For each
material in the case:

1. Set `catalog_id` to the exact `id` in your catalog. The case's own `id`
   identifies that material in the report.
2. Declare the same `product_form` as the yield record, and give the case
   material a descriptive `name` and `provenance`.
3. Fill the three required inline values `elastic_modulus_gpa`,
   `density_kg_m3` and `yield_strength_mpa` with documented positive inputs.
   Metron requires these even when a catalog supplies the values used.
   Keep the inline data applicable as a fallback. If no documented nominal
   yield is available, record it as an input blocker before running that
   material.

Run the solver and render the saved result using the .venv from the
[PyPI quickstart](../README.md#quickstart-from-pypi). The commands assume
`my_case.json` and `my_catalog.json` are in your working folder.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m metron .\my_case.json --catalog .\my_catalog.json | Out-File -Encoding utf8 .\result.json
.\.venv\Scripts\python.exe -m metron.report_markdown .\result.json -o .\report.md
```

**Linux and macOS**

```bash
./.venv/bin/python -m metron my_case.json --catalog my_catalog.json > result.json
./.venv/bin/python -m metron.report_markdown result.json -o report.md
```

In Python, call
`Metron.from_file("my_case.json", catalog="my_catalog.json").report()`.
See the [Python API guide](python-api.md).

## 3. Review the result and keep the evidence

Read the numerical governing constraint and the yield-evidence eligibility
line for each candidate. Confirm the chosen yield value, its basis, its
thickness range and its source locator. Keep the case, catalog, report and
source revisions together.

| Result | What to check |
| --- | --- |
| A candidate qualifies | The numerical checks passed and exactly one applicable yield record supported the catalog-backed decision. Check the source against the actual stock. |
| `lacks_applicable_evidence` | Check `yield_evidence.missing` in the JSON or the report's evidence details. Verify the catalog ID, form, thickness, basis and note. If rows overlap, use disjoint bounds supported by the source. The report may show a nominal inline yield calculation while withholding selection. |
| `catalog_required` | Pass `--catalog my_catalog.json` when the case declares a catalog ID. |

Keep private supplier or certificate files with the team. Share stock data,
source documents or excerpts only when you have permission to redistribute
them.
