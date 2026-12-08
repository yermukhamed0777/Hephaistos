# Verification record

**Milestone:** 1 — Metron
**Recorded:** 2026-11-27 (Asia/Shanghai)
**Local platform:** Windows, PowerShell, Python 3.14.6, Git 2.55.0
**Dependencies installed for verification:** none beyond the Python standard library

## Clean-tree export

A fresh-tree check was performed from the committed tree only, not from the working directory. The DSH sandbox blocked `git clone` because Git's helper process could not create a named pipe, so the tree was exported with `git archive` and unpacked into an ignored `.verify` directory:

```powershell
git archive --format=zip --output=.\.verify\milestone.zip HEAD
Expand-Archive -LiteralPath .\.verify\milestone.zip -DestinationPath .\.verify\fresh-tree
Set-Location .\.verify\fresh-tree
```

The export contained only tracked files (no `__pycache__`, test cache or local result files). The commands below were then run from that directory with no installation step.

## Unit tests

```powershell
python -m unittest discover -s tests -t . -v
```

Observed final line:

```text
Ran 52 tests

OK
```

Exit code: `0`.

This covers the reference values, force scaling, thickness scaling, boundary equality, input validation, cross-material selection, tie-breaking, no-feasible-candidate output, numeric-range handling, BOM input and the normal CLI entry point.

## Reference case through the CLI

```powershell
python -m metron .\cases\support_arm_reference.json
```

Exit code: `0`. Observed decision data from the JSON:

| Material | t (mm) | Mass (g) | Stress (MPa) | SF | Deflection (mm) | Feasible | Rejection |
|---|---:|---:|---:|---:|---:|:---:|---|
| SYN-AL-01 | 3 | 16.2 | 33.3333 | 4.5 | 1.0582 | no | `tip_deflection_exceeds_limit` |
| SYN-AL-01 | 4 | 21.6 | 18.75 | 8 | 0.446429 | yes | — |
| SYN-AL-01 | 5 | 27 | 12 | 12.5 | 0.228571 | yes | — |

Selected: `SYN-AL-01`, 4 mm, `mass_kg = 0.0216` (21.6 g).

The reference decision therefore reproduces the independent hand check in the milestone brief. The 3 mm option passes the strength check but fails deflection; the 5 mm option passes both but is heavier than 4 mm.

## Two-material case through the CLI

```powershell
python -m metron .\cases\support_arm_material_choice.json
```

Exit code: `0`. Three of six candidates are feasible. Selected: `SYN-LD-02`, 5 mm, 18 g. The two lighter `SYN-LD-02` options fail only the deflection limit. This exercises selection across materials rather than selection only across thicknesses for one material.

## Edge-case follow-up

An external review identified that extreme finite inputs could escape validation and crash, and that Windows PowerShell BOM-prefixed JSON could be rejected. Both were fixed and are covered by regression tests. The repaired CLI behaviour was rechecked through the normal entry point:

| Input variation | Exit | Status | Error code |
|---|---:|---|---|
| 401-digit integer for `length_mm` | 2 | `invalid_input` | `non_finite` |
| `length_mm = 1e300` | 2 | `invalid_input` | `numerical_range` |
| `stock_thicknesses_mm = [1e-120]` | 2 | `invalid_input` | `numerical_range` |
| `elastic_modulus_gpa = 1e300` | 2 | `invalid_input` | `out_of_range` |
| Reference case with a UTF-8 BOM | 0 | `feasible` | — (selected 4 mm) |

No traceback was written to stderr for any of these cases.

## Interpretation of the checks

These checks establish agreement between the implementation and the stated Euler–Bernoulli beam model, plus agreement with the independent reference arithmetic. They are **not** physical validation. Validating a real support arm would require measured dimensions and material properties, a characterized clamp, controlled static loading, measured deflection and strain, and ideally a yield/failure test. The bundled fixtures are synthetic and are not design data.

## GitHub Actions

The workflow at `.github/workflows/ci.yml` runs the same standard-library test suite and a CLI smoke test on Python 3.10 and 3.13 for pushes and pull requests.

Remote CI state observed during this milestone (2026-11-27, Asia/Shanghai):

- Draft pull request [#1 — Milestone 1: Metron cantilever material and stock selector](https://github.com/yermukhamed0777/Hephaistos/pull/1) (branch `milestone-1-metron`, base `main`).
- Workflow run `45961792407` (pull_request event, head commit `5489a1c`): **success** on Python 3.10 and Python 3.13; the third check in the run (`Gitar`) also **success**.
- Workflow run `45961788370` (push event, same branch/head): **success** on Python 3.10 and Python 3.13.
- Draft PR merge state: `CLEAN`.

This file records the local pass above and the remote CI state observed in this session; the status was also confirmed from the pull-request check rollup.

## Status of the three checks

| Check | Result |
|---|---|
| Local test run (this session, working tree and fresh-tree export) | **pass** — 52 tests, OK, exit 0 |
| Remote GitHub Actions run on the draft PR head | **pass** — both matrix legs SUCCESS |
| External review check ("Gitar") on the fixed head | **pass** |

No check could not be run from this environment: the full suite, the CLI entry point and the numeric fuzz set were all executed locally, and the same suite plus a CLI smoke test run remotely via GitHub Actions.

## Unresolved issues

None at the close of this milestone. Extreme finite inputs, BOM-prefixed case files and numeric-range failures were all handled and regression-tested before this milestone was closed.

## 6061-T6 catalog follow-up

For PR #2, the modulus was checked against VTECH Materials Library document
`TDS-AL-6061-T6-B221`, Rev A, issued 2026-04-07. Page 2, section 4 lists
**69 GPa** in the Elastic modulus row without a test temperature or thickness range.
The catalog stores `69.0 GPa` and `69,000,000,000 Pa` as a typical screening value.
[VTECH technical data sheet, page 2](https://vtechadvanced.com/wp-content/uploads/datasheets/TDS-AL-6061-T6-B221_RevA.pdf#page=2)

SHA-256 of the PDF inspected on 2026-11-30 is
`cce6369ed043450e74e974b48fee1aacf98acfdd7814d75818d0d7baa930385d`.

The 10 mm cantilever has `I = 1.6666667e-9 m^4`. At 10 N and a length of
100 mm, `FL^3/(3EI)` gives `2.8985507e-5 m`, or about `0.0289855 mm`.
The CLI reports that deflection, a mass of 54 g, and a nominal yield safety factor of 92.
The 276 MPa screening yield value has no documented interval for the 10 mm stock.
The candidate remains ineligible and the CLI exits 1 with `lacks_applicable_evidence`.

## 5052-H32 catalog follow-up

VTECH's actual `TDS-AL-5052-H32-B209`, Rev A, identifies sheet and plate on page 1.
Page 2 lists **70 GPa** elastic modulus, **2.68 g/cm³** density and an approximate
**193 MPa** 0.2% yield strength. All three catalog links identify that document. These rows do not
identify a temperature or give a minimum with a thickness interval. The
yield value therefore stays a screening input, and the missing-applicability gate remains in effect.
[VTECH technical data sheet](https://vtechadvanced.com/wp-content/uploads/datasheets/TDS-AL-5052-H32-B209_RevA.pdf)

Hulamin separately publishes product-specific **160 MPa** minimum proof stress
for 5052-H32 across three listed thickness bands spanning **0.4–6.3 mm**.
That evidence is a lead for a Hulamin stock record. Before binding it to a
candidate, verify the actual product identity and governing purchase or material
test documentation. [Hulamin rolled-products data sheet](https://www.hulamin.com/sites/default/files/downloads/5052%20Data%20Sheet.pdf)

## First traceable selection (PR #3 follow-up)

**Milestone:** first real stock selection on top of the merged yield-evidence fix
**Recorded:** 2026-12-06
**Base:** `origin/main` at merge commit `2445a5f` (PR #3 merged)

### Source and worked case

Hydro's *Alloy 6061* datasheet, rev. 2019/01 (2/2019), page 2 gives a **240 MPa minimum**
0.2% offset yield for T6/T6511 extrusions up to 6.30 mm wall thickness. The catalog record
`AL-6061-T6-EXTRUSION` scopes that value to `product_form = "extrusion"` and
`(0, 6.30]`. The bundled 10 mm case still references the generic `AL-6061-T6` typical
yield row, which has no interval, and remains ineligible. See
[`docs/6061-t6-extrusion-selection.md`](6061-t6-extrusion-selection.md) for the source
table and hand arithmetic.

```powershell
python -m metron .\cases\support_arm_6061_t6_extrusion.json --catalog .\metron\data\materials_catalog.json
```

Exit code `0`. Observed decision data:

| t (mm) | Mass (g) | Stress (MPa) | SF | Deflection (mm) | Decision |
|---:|---:|---:|---:|---:|---|
| 3 | 16.2 | 33.3333 | 7.2 | 1.07354 | rejected — `tip_deflection_exceeds_limit` |
| 4 | **21.6** | **18.75** | **12.8** | **0.452899** | **selected** |
| 5 | 27.0 | 12 | 20 | 0.231884 | feasible, heavier |

Selected: `AL-6061-T6-EXTRUSION`, 4 mm, `mass_kg = 0.0216`. `uses_typical` is false and
the reference note cites Hydro. The synthetic reference case still selects 4 mm at 21.6 g.

### Evidence-gate checks

| Variation | Status | Result |
|---|---|---|
| `product_form = "plate"` | `no_feasible_candidate` | `lacks_applicable_evidence`; `governing_source` names extrusion vs plate |
| no `product_form` | `no_feasible_candidate` | `lacks_applicable_evidence` |
| 10 mm on the extrusion record | `no_feasible_candidate` | `lacks_applicable_evidence`; thickness outside `(0, 6.30]` |
| 6.30 mm on the extrusion record | `feasible` | inclusive upper bound |
| bundled 10 mm generic case | `no_feasible_candidate` | unchanged rejection |

### Python and CLI agreement

Direct `evaluate_case` results and the CLI JSON were compared for status, selected
thickness and mass, every candidate's rejection codes, outcome category, governing
property, `uses_typical` and reported product form. They agree. The CLI prints no stderr.

### Deflection comparison using published readings (not an in-house test)

Five indicator readings recorded by the authors of a published lab report, on a 3.08 mm ×
18.99 mm aluminum cantilever loaded at 200 mm, were tared against the 3.48 mm zero reading
and compared with Metron's Euler–Bernoulli predictions at `E = 69 GPa`. The largest residual
is 0.164 mm, RMSE is 0.099 mm and the measured load–deflection slope is 3.46% higher than
predicted. These readings are not from a Hephaistos arm; no in-house bench test has been run.
A separate FreeCAD 1.1.4 / CalculiX 2.22 mesh study of the 4 mm teaching arm converges from
−2.71% to −1.93% of Metron's 0.446429 mm and balances the 10 N load; that study is numerical,
not physical. Both checks address stiffness only; neither tests yield strength. Raw values
and reproduction commands are in [`benchmarks/cantilever/`](../benchmarks/cantilever/).

### Tests

```powershell
python -m unittest discover -s tests -t .
```

`Ran 78 tests`, `OK`, exit code `0`. The suite remains standard-library only.

Remote CI on pull request
[#4 — First traceable selection: 6061-T6 extruded stock](https://github.com/yermukhamed0777/Hephaistos/pull/4)
passes on each pushed head: Python 3.10 and Python 3.13 in the `tests` workflow, plus the
`Gitar` review check. This includes the head after the citation and documentation review.

## Cantilever workflow packaging and 5052-H32 sheet evidence

**Recorded:** 2026-12-07 (Asia/Shanghai)
**Base:** `origin/main` at `27363a7` (PR #4 merged), isolated worktree on `codex/cantilever-workflow`
**Environment:** Windows, PowerShell, Python 3.14.6, FreeCAD 1.1.4, CalculiX 2.22

### Baseline

`python -m unittest discover -s tests -t .` ran 78 tests, `OK`, before any change.
The reference CLI selected `SYN-AL-01` at 4 mm, 21.6 g.

### Solver and CAD rerun (4 mm teaching arm)

The FreeCAD/CalculiX mesh study was rerun with the FreeCAD 1.1.4 Python and CalculiX 2.22.
The rerun reproduced the recorded CSV exactly:

| Mesh | Tip deflection (mm), rerun | Recorded | Reaction (N) |
| --- | ---: | ---: | ---: |
| 20 × 4 × 2 | 0.4343294 | 0.4343294 | 10.0 |
| 40 × 8 × 4 | 0.4366351 | 0.4366351 | 10.0 |
| 80 × 16 × 8 | 0.4378135 | 0.4378135 | 10.0 |

Metron's analytical value is 0.446429 mm. The finest mesh is 1.93% below it.

### Published-specimen comparison

`python benchmarks/cantilever/published_comparison.py` printed the recorded table
(predictions 0.819 / 1.638 / 2.457 / 3.276 / 4.096 mm; residuals +0.041 / +0.022 / +0.083 /
+0.164 / +0.114 mm), RMSE 0.099 mm, measured slope 0.865 mm/N versus predicted 0.836 mm/N,
**+3.46%**. The unloaded indicator reading of 3.48 mm is subtracted as the baseline. It
wrote `published-load-deflection.svg` and `.png`. These readings were taken by the
published report's authors, not in-house.

### 5052-H32 sheet stock evidence

Source: [Hulamin, *5052 Data Sheet* (rolled products)](https://www.hulamin.com/sites/default/files/downloads/5052%20Data%20Sheet.pdf),
one page, SHA-256 `f25dd4db1e694db51944a81883f7a6c056b8a31b686a7343b328cab70b0d0c0f`.

| Item | Recorded |
| --- | --- |
| Source / manufacturer | Hulamin, rolled products |
| Alloy / temper | 5052 / H32 |
| Product form | Sheet is the form used in the case; the datasheet covers rolled products and does not print a form per band |
| Thickness applicability | Printed bands 0.4–0.63, 0.63–1.2 and 1.2–6.3 mm |
| Property value and basis | 160 MPa minimum 0.2% offset yield (`YS, Rp0.2`); the note says single numbers are minimum values |
| Exact source location | Page 1, Mechanical Properties table, H32 rows; E = 70 GPa and density 2.68 g/cm³ from the same page's Physical Properties |
| Obtainability example | ASTM B209 5052-H32 sheet, e.g. 1/8 in from [OnlineMetals](https://www.onlinemetals.com/en/buy/aluminum/0-125-aluminum-sheet-5052-h32/pid/4786); not asserted to be Hulamin product |
| Needed for a purchased piece | A mill certificate meeting the 160 MPa minimum at its thickness |

Boundary inclusivity is not printed. The bands are recorded as `[0.4, 0.63)`, `[0.63, 1.2)`
and `[1.2, 6.3]` so exactly one applies at any thickness. The shared boundary value is
160 MPa in every band, so the convention cannot change the strength used.

The worked case
[`cases/support_arm_5052_h32_sheet.json`](../cases/support_arm_5052_h32_sheet.json)
uses common inch stock sizes:

| t (mm) | Stock | Mass (g) | Deflection (mm) | SF | Decision |
| ---: | --- | ---: | ---: | ---: | --- |
| 2.54 | 0.100 in | 13.61 | 1.74354 | 3.44 | rejected, deflection |
| 3.175 | 0.125 in | 17.02 | 0.89269 | 5.38 | rejected, deflection |
| 4.7625 | 0.1875 in | **25.53** | **0.26450** | **12.10** | **selected** |
| 6.35 | 0.250 in | 34.04 | 0.11159 | 21.51 | rejected, outside every documented band |

Declaring `product_form = "plate"`, `"extrusion"` or nothing rejects every candidate with
`lacks_applicable_evidence`. A malformed band or a duplicate applicable band also cannot
produce a selection. The 6061-T6 10 mm case remains a rejection.

### Tests

`python -m unittest discover -s tests -t .` ran 85 tests, `OK`, exit code 0, using only the
standard library. matplotlib is needed only to draw the plot.

## Public API and cantilever exchange format

**Recorded:** 2026-12-07 (Asia/Shanghai)
**Base:** `origin/main` at `2a33858` (PR #6 merged), branch `codex/hephaistos-api`
**Environment:** Windows, PowerShell, Python 3.14.6

### Format decision

No change to the case format. The existing `schema_version = "1.0"` JSON already carries
the beam, constraints, stock options and material evidence references, so it is the
versioned exchange contract. `docs/json-contract.md` now states the compatibility rules.
Every bundled case still runs through the CLI and the API.

### API and CLI parity

`from hephaistos import Metron` loads (`from_file`/`from_dict`) through the existing
validation path and runs the existing solver. `catalog` accepts a path, a loaded mapping
or `None`. Tests compare the full result envelope from `Metron.report()` with the parsed
CLI JSON for all five bundled cases: reference (4 mm, 21.6 g), material choice,
6061-T6 extrusion (4 mm, 21.6 g, sourced minimum), 5052-H32 sheet (4.7625 mm, 25.527 g)
and the withheld 10 mm 6061-T6 case (`no_feasible_candidate`,
`lacks_applicable_evidence`). They are identical.

Catalog-backed case with no catalog: the API raises `CaseValidationError` with code
`catalog_required` at `$.catalog`; the CLI exits 2 with the same code. Invalid case
documents, malformed JSON, missing files, unknown fields, unsupported schema versions and
malformed catalogs produce the same stable codes through both entry points.

### Tests

`python -m unittest discover -s tests -t .` ran **103 tests**, `OK`, exit code 0
(85 before this branch; 18 new in `tests/test_api.py`).

### Installed build

In a fresh virtual environment with no repository on the path:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install .
.venv\Scripts\python -c "from hephaistos import Metron; ..."
```

`hephaistos` imported from `site-packages`, and the documented example returned
`feasible 4 21.6`. `python -m metron` in the same environment returned the reference
selection. The generated `metron.exe` launcher is blocked by this machine's Application
Control policy, so the module form is the verified entry point. The wheel now includes
`metron/data/*.json` via `[tool.setuptools.package-data]`; it previously omitted them.

## Markdown report and structured yield evidence

**Recorded:** 2026-12-07 (Asia/Shanghai)
**Base:** `origin/main` at `24816f0` (PR #7 merged), branch `codex/metron-markdown-report`
**Environment:** Windows, PowerShell, Python 3.14.6

### Contract addition

`CandidateResult.yield_evidence` is now built by the solver's resolution step and emitted as
`candidates[].yield_evidence`. It records the value used, the basis (`minimum`, `typical` or
`inline`), whether it came from the catalog and applies, the catalog ID, source document,
source note, product form, thickness interval, and a stable missing-evidence code with a
reason. The field is additive: `schema_version` stays `"1.0"` and the existing fields are
unchanged. Two semantic clarifications follow from it: an inline value now reports basis
`inline` (so `uses_typical` is false), and `governing_property` is filled by margin
comparison for inline candidates that pass both limits (previously null).

### Report command

```powershell
python -m metron .\cases\support_arm_6061_t6_extrusion.json --catalog .\metron\data\materials_catalog.json > result.json
python -m metron.report_markdown result.json -o report.md
```

The installed console script is `metron-report result.json -o report.md`. Exit code `0`
writes Markdown, including for an `invalid_input` envelope; exit code `2` covers an
unreadable file, invalid JSON or an unsupported result `schema_version`. Rendering is
deterministic: no timestamp, path or environment data, and identical JSON gives identical
Markdown.

### Acceptance cases

| Case | Observed in the report |
| --- | --- |
| 6061-T6 extrusion, 4 mm selected | Governing constraint `tip_deflection`; yield evidence 240 MPa, basis minimum, catalog `AL-6061-T6-EXTRUSION`, Hydro source, product form extrusion, interval `(0, 6.30]` |
| 6061-T6 10 mm withheld | Deflection and nominal yield checks pass; `lacks_applicable_evidence`; basis inline; `thickness_out_of_range`; "No candidate qualified" |
| Synthetic reference (inline) | 150 MPa, basis inline, teaching-input note, no catalog citation |

The worked example is
[`docs/examples/support_arm_6061_t6_extrusion.report.md`](examples/support_arm_6061_t6_extrusion.report.md),
and a test keeps it equal to a fresh render.

### CLI smoke checks

| Case | Exit | Status / selection |
| --- | ---: | --- |
| reference | 0 | feasible, 4 mm, 21.6 g |
| two-material choice | 0 | feasible, 5 mm, 18 g |
| 6061-T6 extrusion | 0 | feasible, 4 mm, 21.6 g |
| 5052-H32 sheet | 0 | feasible, 4.7625 mm, 25.527 g |
| 6061-T6 10 mm | 1 | no feasible candidate, `lacks_applicable_evidence` |

### Review fixes

Two review findings were addressed on the same branch:

1. **Numerical control separated from eligibility.** Each candidate now reports
   `governing_constraint` (`tip_deflection` or `yield_safety_factor`, the check using the
   larger fraction of its limit), `deflection_utilization` and `yield_utilization`.
   `governing_property` keeps its legacy value. For the withheld 10 mm 6061-T6 case the
   numerical control is `yield_safety_factor` (utilization 0.0217 versus 0.0145 for
   deflection), the inline 276 MPa value is labelled nominal, and
   `lacks_applicable_evidence` is reported separately. The case still selects nothing.
2. **Source URL and locator in the evidence.** `yield_evidence` now carries `source_url`
   and `source_location` from the exact catalog record the solver resolved. The report
   renders both. The extrusion case still shows `tip_deflection` as governing while
   citing the applicable 240 MPa minimum, its Hydro URL and the page 2 T6/T6511 row.

The worked example was regenerated from the renderer.

### Tests

`python -m unittest discover -s tests -t .` ran **120 tests**, `OK`, exit code 0
(105 before this branch; 15 new). `git diff --check` exits 0. The five CLI smoke cases
keep their previous exit codes and selections.

## FreeCAD geometry and STEP export

**Recorded:** 2026-12-08 (Asia/Shanghai)
**Base:** `origin/main` at `cefba66` (PR #8 merged), branch `codex/freecad-step-export`
**Environment:** Windows, PowerShell, Python 3.14.6, FreeCAD 1.1.4, CalculiX 2.22

### Command

```powershell
& "$freecadBin\python.exe" -B -m hephaistos.cad .\cases\support_arm_reference.json --output .\cad-output
```

`--catalog` is passed through to the same Metron catalog contract. Selection happens
before FreeCAD is imported or any file is created.

### Observed results (FreeCAD 1.1.4)

| Check | Result |
| --- | --- |
| Reference `.FCStd` | 1 solid, valid, bounding box 100 × 20 × 4 mm, volume 8000 mm³ |
| `Height` edited to 5 mm and recomputed | Volume 10000 mm³, z extent 5 mm |
| STEP reimport | 1 solid, valid, bounding box 100 × 20 × 4 mm, volume 8000 mm³ |
| Withheld 10 mm 6061-T6 | Exit 1, `lacks_applicable_evidence`, output directory not created |
| Catalog-backed case without `--catalog` | `CaseValidationError`, `catalog_required` |

### Tests

`python -m unittest tests.test_cad_export -v` under FreeCAD's Python ran **6 tests, OK**
(geometry tests executed). Under the system Python without FreeCAD it runs 3 tests and
skips the 3 geometry tests, and the full suite remains `OK`. The refactored
`benchmarks/cantilever/run.py` still reproduces its recorded mesh study exactly
(0.4343294 / 0.4366351 / 0.4378135 mm, 10 N reaction).

### Re-export data-loss fix

`export_case` previously overwrote existing targets and its failure handler deleted them.
It now refuses to write if either target exists, and a failed run removes only the files
and directory it created. FreeCAD 1.1.4 checks on 2026-12-08:

| Check | Result |
| --- | --- |
| Re-export over an existing pair | `FileExistsError`; both files byte-for-byte unchanged |
| Forced STEP write failure on a fresh path | No partial output; created directory removed |
| STEP round trip | 1 valid solid, 100 × 20 × 4 mm, volume 8000 mm³ |
| Withheld 10 mm, fresh path | Exit 1, `lacks_applicable_evidence`, directory not created |
| Withheld 10 mm, existing directory | Exit 1; only the pre-existing file remains |

`python -m unittest tests.test_cad_export -v` under FreeCAD's Python ran **10 tests, OK**.
Under the system Python it runs 5 and skips 5 geometry-dependent tests.

## First-release licensing and packaging

**Recorded:** 2026-12-08 (Asia/Shanghai)
**Base:** `origin/main` at `f8ec543` (PR #9 merged), branch `codex/release-blockers`
**Environment:** Windows, PowerShell, Python 3.14.6; setuptools 84.2.1 in the build environment

### License

The maintainer chose **MIT**. `LICENSE` was added with `Copyright (c) 2026 Hephaistos
contributors`, and the package metadata now declares `License-Expression: MIT` with
`License-File: LICENSE` and `License-File: THIRD_PARTY_NOTICES.md`.

### Third-party inventory

`THIRD_PARTY_NOTICES.md` records each class with its source and basis:

- material property values and short source identifiers from VTECH, Hydro and Hulamin
  datasheets in the catalog and docs (facts, attributed; no datasheet text beyond short
  identifiers; no PDFs are bundled);
- the published cantilever dimensions and five dial readings from Peng et al. (2013) in
  the comparison doc, script and plot (facts, attributed; the analysis is ours);
- tool-generated files (FreeCAD `.FCStd`, CalculiX CSV, matplotlib SVG/PNG), whose tools
  are not distributed.

The catalog values were reviewed separately from the descriptive wording, which is
Hephaistos's own. Remaining maintainer decision: confirm this factual-data basis or obtain
written permission from the sources.

### Sdist and CI

`MANIFEST.in` now ships `cases/`, `docs/`, `benchmarks/` and `tests/__init__.py` in the
sdist. A `Package` job in CI builds both artifacts, runs the sdist's test suite, builds a
wheel from the extracted sdist, installs it into a clean virtual environment and
smoke-tests the API, packaged catalog, CLI and report command outside the checkout.

### Observed results

| Check | Result |
| --- | --- |
| Checkout suite | `Ran 130 tests`, `OK (skipped=5)` |
| Artifacts | wheel 43,216 B; sdist 174,525 B |
| Wheel contents | packages, both catalog JSONs, `dist-info/licenses/LICENSE`, `dist-info/licenses/THIRD_PARTY_NOTICES.md` |
| Sdist contents | includes `cases/`, `docs/`, `benchmarks/`, `LICENSE`, `MANIFEST.in`, `THIRD_PARTY_NOTICES.md` |
| Sdist test suite | `Ran 130 tests`, `OK (skipped=5)` |
| Wheel built from the extracted sdist | built successfully |
| Installed smoke (`scripts/smoke_installed.py`) | API, packaged catalog and Markdown report OK (`AL-6061-T6-EXTRUSION` at 4 mm) |
| Installed CLI | `feasible 4 21.6` |
| Installed report command | exit 0, governing constraint rendered |

The FreeCAD export remains interpreter-dependent and is unchanged: geometry tests run
under FreeCAD's Python and skip elsewhere.

### Source and artifact re-check (final release pass)

Every value in the catalog and the published comparison was checked against the linked
documents retrieved on 2026-12-08:

| Document | Recorded values that match |
| --- | --- |
| VTECH 6061 (`TDS-AL-6061-T6-B221`) | 69 GPa, 2.70 g/cm³, ~276 MPa |
| VTECH 5052 (`TDS-AL-5052-H32-B209`) | 70 GPa, 2.68 g/cm³, ~193 MPa |
| VTECH 7075 (`TDS-AL-7075-T6-QQA250`) | 71.7 GPa, 2.81 g/cm³, ~503 MPa |
| Hydro *Alloy 6061* | 240 MPa minimum, T6/T6511 up thru 6.30 mm, extrusion |
| Hulamin *5052 Data Sheet* | 160 MPa minimum in three bands, 70 GPa, 2.68 g/cm³ |
| *The Deflection of Beams* Tables 7-8 | E 69 GPa, 18.99 × 3.08 mm, 200 mm, 3.48 mm baseline, loads 0.98-4.90 N, readings 4.34-7.69 mm |

`THIRD_PARTY_NOTICES.md` now states, per class, whether it ships in the wheel, the sdist or
neither, and gives the basis for retaining the catalog records and the five readings. The
generated sdist files are listed with the tool that wrote each one; none of those tools is
bundled. The catalog records and the five readings are explicitly flagged for maintainer
confirmation of the factual-data basis (or replacement with synthetic fixtures).
