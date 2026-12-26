# Hephaistos architecture

**Baseline described:** development branch `feat/envelope-diagnostics-v040`,
based on `main` commit `4129546` (Merge codex/post-release-v030-onboarding),
observed 2026-12-23. It is an unreleased v0.4.0 candidate; the published line
remains `hephaistos-metron==0.3.0`. The branch adds model-validity diagnostics,
catalog-backed load-envelope evaluation, and Markdown diagnostics parity. All
bundled material records, cases and demo readings are synthetic teaching
fixtures. A separate benchmark compares published third-party readings;
physical validation of Hephaistos remains pending under
[issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5). The
portfolio charts in `docs/portfolio/` cite public screening values for named
alloys; those values are not catalog records.

**Current status — 2026-12-23:** v0.3.0 is published on GitHub and PyPI; the
v0.4.0 candidate on this branch is not published. Current availability is in
[README.md](../README.md) and [release-availability.md](release-availability.md).

This guide describes the code that exists in this branch. Planned work is
kept separate in [Existing architecture versus future proposals](#existing-architecture-versus-future-proposals).

## Repository map

```text
Hephaistos/
├── .github/
│   ├── workflows/ci.yml                 # CI: unit tests, package, portability, standalone example
│   ├── ISSUE_TEMPLATE/                  # issue forms (onboarding documentation)
│   └── pull_request_template.md         # PR checklist (onboarding documentation)
├── benchmarks/
│   └── cantilever/
│       ├── README.md, bench-procedure.md
│       ├── measured-comparison.md        # published third-party readings
│       ├── mesh-study.csv               # CalculiX mesh-study outputs
│       ├── reference-arm.FCStd          # FreeCAD parametric reference solid
│       ├── run.py                       # FreeCAD/CalculiX benchmark runner
│       ├── synthetic-comparison.md
│       ├── synthetic_comparison.py
│       └── synthetic-load-deflection.svg/.png
├── cases/
│   ├── support_arm_reference.json       # 3/4/5 mm synthetic reference case
│   ├── support_arm_material_choice.json # two-material comparison
│   ├── support_arm_withheld_10mm.json   # no applicable catalog evidence
│   ├── support_arm_synthetic_extrusion.json
│   └── support_arm_synthetic_sheet.json
├── docs/
│   ├── architecture.md                  # this guide
│   ├── cad-export.md
│   ├── cantilever-workflow.md
│   ├── development.md
│   ├── examples/
│   │   ├── metron-python-api.ipynb
│   │   ├── support_arm_synthetic_extrusion.report.md
│   │   └── uq_study.py
│   ├── json-contract.md                 # input and result schema 1.0
│   ├── markdown-report.md
│   ├── material-catalog.md
│   ├── material-catalog.template.json
│   ├── pilot/                           # Robocon usability-pilot packet
│   ├── python-api.md
│   ├── release-availability.md
│   ├── release-checklist-v0.1.0.md, release-checklist-v0.2.0.md, release-checklist-v0.3.0.md,
│   │   release-checklist-v0.4.0.md (draft candidate)
│   ├── release-notes/v0.1.0.md, v0.2.0.md, v0.3.0.md, v0.4.0.md (draft candidate)
│   ├── roadmap.md
│   ├── portfolio/                       # selection charts and real-vs-synthetic report
│   ├── synthetic-extrusion-selection.md
│   ├── uncertainty.md
│   └── verification.md
├── examples/
│   └── robocon_sensor_mount/
│       ├── README.md
│       ├── case.json, requirements.txt
│       ├── study.py, test_study.py
│       └── results/                     # committed reference outputs
├── hephaistos/
│   ├── __init__.py                      # exports Metron, CaseValidationError, __version__
│   ├── api.py                           # Metron facade over metron
│   ├── cad.py                           # optional FreeCAD/STEP export
│   └── uq/
│       ├── __init__.py                  # Variation, Design, Simulation, Sobol, select_stock
│       └── _probability.py              # integrated pass-probability calculation
├── metron/
│   ├── __init__.py                      # public SI calculation exports
│   ├── __main__.py                      # python -m metron
│   ├── _stdout.py                       # shared UTF-8, LF-only JSON and Markdown stdout writer
│   ├── _version.py                      # package version string
│   ├── beam.py                          # closed-form SI beam equations
│   ├── case.py                          # JSON validation and one-time SI conversion
│   ├── catalog.py                       # catalog loading/validation and resolution error
│   ├── cli.py                           # command-line entry point and exit codes
│   ├── data/materials_catalog.json      # synthetic material catalog
│   ├── data/test_catalog.json           # synthetic test catalog
│   ├── envelope.py                      # load-envelope evaluator (inline or catalog-backed)
│   ├── report.py                        # result envelope serialization
│   ├── report_markdown.py               # saved-result Markdown renderer
│   ├── solver.py                        # candidate resolution, checks, selection
│   └── units.py                         # conversion constants
├── scripts/
│   ├── run_portability_tests.py         # structured runner for installed-wheel tests
│   ├── smoke_installed.py               # installed-wheel API/catalog/report smoke checks
│   ├── test_standalone_verifier.py      # offline negative controls for the verifier
│   ├── verify_portable_wheel.py         # build dev wheel, install clean, test outside checkout
│   └── verify_standalone_example.py     # verify standalone example against PyPI 0.2.0
├── tests/
│   ├── test_api.py, test_beam.py, test_case.py, test_cli.py
│   ├── test_catalog_resolution.py, test_envelope.py, test_portability.py
│   ├── test_report.py, test_report_markdown.py, test_solver.py, test_uq.py
│   ├── test_cad_export.py, test_cantilever_benchmark.py
│   └── __init__.py
├── CONTRIBUTING.md, SECURITY.md, README.md
├── LICENSE, THIRD_PARTY_NOTICES.md
├── MANIFEST.in
├── pyproject.toml
└── .gitattributes, .gitignore
```

## Entry points and package boundaries

The project installs one distribution, `hephaistos-metron`, which provides
two import packages (`metron` and `hephaistos`) and three console scripts.
The Python API and CLI share the same validated case and solver pipeline.

| Entry point | Implementation | Purpose |
| --- | --- | --- |
| `metron CASE_FILE [--catalog CATALOG] [--compact] [--envelope]` | `metron.cli:main` | Print selection or load-envelope JSON, exit `0`/`1`/`2`. |
| `python -m metron ...` | `metron/__main__.py` → `metron.cli:main` | Same CLI without relying on the console-script launcher. |
| `metron-report RESULT.json [-o REPORT.md]` | `metron.report_markdown:main` | Render a saved result envelope as deterministic Markdown. |
| `python -m metron.report_markdown ...` | `metron/report_markdown.py` | Same report command. |
| `metron-export CASE_FILE [--catalog CATALOG] [-o DIR]` | `hephaistos.cad:main` | Optional FreeCAD/STEP export; requires FreeCAD importable. |
| `python -m hephaistos.cad ...` | `hephaistos/cad.py` | Same CAD command. |
| `python -m metron.envelope CASE_FILE [--catalog CATALOG] [--json]` | `metron/envelope.py` | Evaluate inline or catalog-backed load limits; write CSV by default or structured JSON with `--json`. |
| `from hephaistos import Metron` | `hephaistos.api` | Python facade with `.evaluate()`, `.report()`, `.envelope()`, `.select()`. |
| `import hephaistos.uq` | `hephaistos/uq/__init__.py` | Optional uncertainty functions; not imported by `hephaistos` automatically. |

`metron.cli`, `metron.envelope` (JSON only) and `metron.report_markdown`
share `metron._stdout.write_stdout`, which configures `sys.stdout` for
UTF-8 and LF-only newlines. Markdown `-o` sets the same options on the file.

There are no runtime dependencies outside Python's standard library.
`pyproject.toml` declares `setuptools>=77` as the build requirement and no
`dependencies` entries. The wheel contains code, both synthetic catalog JSON
files, and license/notice files; it does not contain `cases/`, `docs/`,
`benchmarks/`, `examples/`, or `tests/`. The source distribution includes
documentation, cases, benchmarks, and tests as configured by `MANIFEST.in`
and setuptools.

## Module responsibilities

### `metron.units`

- **Responsibility:** holds the conversion constants used at the case boundary
  and display layer (`MM_TO_M`, `GPA_TO_PA`, `MPA_TO_PA`, `M_TO_MM`,
  `PA_TO_MPA`, `KG_TO_G`).
- **Inputs/outputs:** constants only; no parsing or I/O.
- **Dependencies:** none.
- **Extension point:** add a unit factor here only if the documented input or
  display contract is intentionally extended.
- **Tests:** exercised indirectly by `tests/test_case.py`,
  `tests/test_report.py`, and `tests/test_api.py`.

### `metron.beam`

- **Responsibility:** closed-form Euler-Bernoulli cantilever calculations in
  SI units: second moment of area, maximum nominal bending stress, tip
  deflection, beam mass, yield safety factor, and model-validity diagnostics.
  Each function validates finite positive inputs.
- **Inputs/outputs:** SI floats (`m`, `N`, `Pa`, `kg/m³`, `kg`) in; SI floats
  or diagnostic flags out. No unit conversion or catalog logic.
- **Dependencies:** `math` only.
- **Extension point:** mechanics changes belong here alongside independent
  verification; keep calculations closed-form and unit-consistent. The solver
  calls these functions, not duplicate formulas.
- **Tests:** `tests/test_beam.py` (reference values, scaling laws, input
  guards); `tests/test_solver.py` checks solver-level reference selections.

### `metron.case`

- **Responsibility:** read a UTF-8 (optional BOM) JSON case file, validate the
  strict `schema_version = "1.0"` structure and values, collect all validation
  issues in one pass, and convert the validated case to SI exactly once.
- **Inputs/outputs:** path or parsed JSON object in; frozen dataclasses
  `Case`, `Beam`, `Constraints`, `Material` in SI out, or
  `CaseValidationError` with structured `ValidationIssue` entries
  (`path`, `code`, `message`).
- **Dependencies:** `metron.units`; standard library `json`, `math`,
  `dataclasses`, `pathlib`, `typing`.
- **Extension point:** schema/validation changes require a schema decision
  and updates to [json-contract.md](json-contract.md); unknown fields,
  numeric strings, booleans, non-finite values, duplicate IDs/thicknesses,
  and out-of-range conversions are rejected here. Catalog-dependent
  resolution is intentionally left to the solver.
- **Tests:** `tests/test_case.py`, `tests/test_api.py`,
  `tests/test_catalog_resolution.py` (catalog-related case shapes).

### `metron.catalog`

- **Responsibility:** load and shape-check a material catalog, reject
  duplicate catalog material IDs, and define `CatalogResolutionError` with
  stable diagnostic codes and a JSON path for ambiguous/unusable property
  records.
- **Inputs/outputs:** catalog path or mapping in; validated catalog mapping
  out; `CatalogResolutionError` carries `code`, `catalog_id`,
  `property_name`, `thickness_m`, and `.path`.
- **Dependencies:** standard library `json`, `pathlib`, `typing`.
- **Extension point:** catalog load/shape rules and error codes live here.
  Per-candidate applicability and resolution run in `metron.solver` because
  they depend on candidate thickness.
- **Tests:** `tests/test_catalog_resolution.py`, `tests/test_api.py`,
  `tests/test_cli.py`.

### `metron.solver`

- **Responsibility:** evaluate every `material × thickness` pair:
  resolve modulus and density from catalog or inline values, resolve the yield
  value and structured `YieldEvidence`, call `metron.beam` functions, compute
  utilization and governing numerical constraint, apply deflection/yield/
  evidence gates, collect rejection codes, and select the lightest feasible
  candidate. The numerical governing constraint is the larger of
  `deflection / δ_max` and `SF_min / SF`; an exact tie selects
  `tip_deflection`.
- **Inputs/outputs:** validated `Case` and optional catalog mapping in;
  frozen `Evaluation` with all `CandidateResult` objects and optional
  `selected` out. Status is `feasible` or `no_feasible_candidate`.
- **Dependencies:** `metron.beam`, `metron.case`, `metron.catalog`; standard
  library `math`, `dataclasses`.
- **Extension point:** equation orchestration, catalog resolution, evidence
  rules, constraint utilization, rejection codes, and tie-breaking live here.
  A catalog record that cannot be resolved for modulus/density raises
  `CatalogResolutionError` (bad input, not a numerical overflow). A finite
  calculation outside representable binary64 range raises
  `NumericalRangeError`.
- **Tests:** `tests/test_solver.py`, `tests/test_catalog_resolution.py`,
  `tests/test_cli.py`, `tests/test_api.py`, `tests/test_envelope.py`.

### `metron.report`

- **Responsibility:** serialize an `Evaluation` into the stable versioned
  JSON-ready result envelope, including scalar inputs, material records,
  candidate values and checks, display strings, rejection reasons, structured
  `yield_evidence`, utilization/governing fields, diagnostics, selection
  summary, failure counts, assumptions, and units.
- **Inputs/outputs:** `Evaluation` in; JSON-serializable dict out.
  `_display` fields are presentation-only six-significant-digit strings; all
  comparisons and selection use unrounded binary64 values.
- **Dependencies:** `metron.solver`, `metron.case`, `metron.units`,
  `metron._version`.
- **Extension point:** envelope shape changes belong here; additive fields
  keep schema `"1.0"`, while breaking changes require a schema version bump
  and contract/documentation/tests updates.
- **Tests:** `tests/test_report.py`, `tests/test_report_markdown.py`,
  `tests/test_api.py`, `tests/test_cli.py`.

### `metron.report_markdown`

- **Responsibility:** parse a saved result envelope and render deterministic
  Markdown without re-running the solver or looking up materials. Escapes
  case-supplied text for Markdown tables/headings, rejects unsupported
  `schema_version`, and renders `invalid_input` envelopes as validation-error
  reports. `main()` reads a file (accepting UTF-8 BOM) and writes identical
  UTF-8 Markdown with LF-only newlines via `-o` and stdout, including on Windows.
- **Inputs/outputs:** saved JSON envelope in; Markdown text/file out. CLI exit
  codes: `0` for rendered output (including `invalid_input`), `2` for
  unreadable file, invalid JSON, or unsupported result schema.
- **Dependencies:** `metron.report.RESULT_SCHEMA_VERSION`, `metron._stdout`
  (stdout only); standard library `argparse`, `json`, `pathlib`, `sys`, `typing`.
- **Extension point:** report layout and escaping; never parse solver notes to
  recover evidence. Update the committed report example/tests when output
  changes.
- **Tests:** `tests/test_report_markdown.py` (determinism, escaping,
  acceptance cases, contract), `tests/test_portability.py`.

### `metron.cli` and `metron.__main__`

- **Responsibility:** parse `case_file`, `--compact`, `--catalog`, `--envelope`
  and `--version`,
  load/validate the case, enforce `catalog_required` when a material has a
  `catalog_id`, load the catalog when supplied, serialize the selection result
  or load envelope, and map outcomes to exit codes.
- **Inputs/outputs:** argv in; UTF-8 JSON with LF-only newlines on stdout for
  both `python -m metron` and `python -m metron --envelope`, including structured
  errors (empty stderr). Exit `0` = at least one passing pair, `1` = none,
  `2` = invalid input (validation, missing file, catalog required/invalid,
  numerical range). `invalid_input` is emitted as a JSON envelope with
  `errors` entries.
- **Dependencies:** `metron.__main__` delegates to `metron.cli`, which uses
  `metron.case`, `metron.catalog`, `metron.solver`, `metron.report`,
  `metron.envelope`, `metron._stdout`, `metron._version`; standard library
  `argparse`, `json`, `sys`, `typing`.
- **Extension point:** CLI options and exit-code/envelope mapping; keep CLI and
  `hephaistos.Metron` results identical. No physics belongs here.
- **Tests:** `tests/test_cli.py`, `tests/test_api.py` parity tests,
  `tests/test_portability.py`.

### `metron.envelope`

- **Responsibility:** teaching load-envelope evaluator. For an inline or
  catalog-backed case, read the reference load and use the deterministic
  solver's candidate results to compute the tip load permitted by the
  deflection limit (`F_reference × δ_max / δ`) and by the yield safety factor
  (`F_reference × SF / SF_min`), report the smaller limit, load reserve ratio,
  and `deflection`/`yield`/`both` governance, plus per-pair diagnostics. Write
  the stable CSV columns from `LoadLimit`, or a structured envelope payload with
  `--json`.
- **Inputs/outputs:** inline or catalog-backed case JSON in; `--json` writes
  UTF-8 JSON with LF-only newlines to stdout. Default UTF-8 CSV still uses
  `csv.writer` with CRLF record terminators. Catalog IDs require `--catalog`.
  Withheld yield evidence is never estimated: CSV exits `2` with no partial
  rows, while JSON reports `yield_limit_n: null` and
  `governing_constraint: lacks_applicable_evidence`. `--json` exits `0` on
  valid input, even if no pair passes, and `2` on invalid input (stderr only).
- **Dependencies:** `metron._stdout`, `metron._version`, `metron.case`, `metron.catalog`,
  `metron.solver`, `metron.units`; standard library `argparse`, `csv`, `json`,
  `math`, `sys`, `dataclasses`, `pathlib`, `typing`.
- **Extension point:** display/CSV form of the existing linear envelope only;
  it does not bypass evidence rules or compute probability of failure.
- **Tests:** `tests/test_envelope.py`; installed-wheel checks in
  `scripts/verify_portable_wheel.py`.

### `hephaistos.api`

- **Responsibility:** public facade `Metron` over case loading/validation and
  the solver. `from_file`/`from_dict`/constructor normalize an explicit catalog
  (path, mapping, or `None`); `.evaluate()` returns `Evaluation`, `.report()`
  returns the result dict, `.envelope()` returns the load-envelope dict,
  and `.select()` returns the selected candidate or
  `None`. It maps catalog resolution failures from evaluation to
  `CaseValidationError` with code `invalid_catalog` and the offending path.
- **Inputs/outputs:** case path/mapping and catalog in; solver objects or
  result dict out; `CaseValidationError` for input/catalog problems.
- **Dependencies:** `metron.case`, `metron.catalog`, `metron.solver`,
  `metron.report`, `metron.envelope`; standard library `pathlib`, `typing`.
- **Extension point:** API surface and catalog input normalization; keep in
  parity with the CLI. The facade does not duplicate beam formulas.
- **Tests:** `tests/test_api.py`, `tests/test_catalog_resolution.py`,
  `tests/test_uq.py` (uses `.evaluate()`).

### `hephaistos.cad`

- **Responsibility:** optional FreeCAD geometry and STEP export. FreeCAD and
  `Part` are imported lazily only when geometry is actually built.
  `export_case` selects via `Metron.from_file(...).evaluate()`, refuses
  no-selection cases before creating files, refuses existing target files,
  creates a parametric `Part::Box` named `Arm` (`Length` = beam length,
  `Width` = width, `Height` = selected thickness in mm), saves `<case_id>.FCStd`
  and re-exports `.step`; a failed export removes only files/directory created
  in that run.
- **Inputs/outputs:** case path, optional catalog, output directory in;
  `.FCStd`/`.step` paths out, or clear errors/exit codes (`0`/`1`/`2`).
- **Dependencies:** `hephaistos.api.Metron`, `metron.case`; optional external
  FreeCAD/Part. FreeCAD is not a pip/runtime dependency.
- **Extension point:** optional CAD adapters; selection and evidence logic
  remain in Metron. Do not import FreeCAD at module import time.
- **Tests:** `tests/test_cad_export.py` (selection-only tests run everywhere;
  five FreeCAD geometry tests skip when FreeCAD is unavailable).

### `hephaistos.uq`

- **Responsibility:** optional standard-library uncertainty analysis over
  inline cantilever cases: `Variation` relative uniform half-widths,
  `Design` margins, seeded Monte Carlo `simulate`, integrated `reliability`,
  `thickness_trials`, exact `sobol` indices, `select_stock`, and continuous
  `minimum_size`. `_probability.py` implements integration over thickness/load
  with fixed active-constraint breaks.
- **Inputs/outputs:** `Metron` model with inline materials only plus
  `Variation`, trials/seed, or probability target in; `Design`, `Simulation`,
  sensitivity dict, counts, or selected design/`None` out.
- **Dependencies:** `hephaistos.api.Metron`, local `_probability`; standard
  library `math`, `random`, `statistics`, `collections`, `dataclasses`,
  `fractions`, `typing`.
  `hephaistos.uq` is not imported by `hephaistos.__init__`; it is opt-in.
- **Extension point:** numerical reliability methods and the documented
  inline-only assumption. Any case with `catalog_id` is rejected by `designs`
  because thickness distributions can cross catalog intervals; no
  band-by-band evidence resolution exists.
- **Tests:** `tests/test_uq.py`; documented study `docs/examples/uq_study.py`.

### Repository examples, benchmarks, and verification infrastructure

- **`cases/`** holds JSON fixtures: the reference, material-choice, synthetic
  extrusion/sheet catalog-backed selections, and the withheld 10 mm evidence
  example. They are validation fixtures and teaching examples, not design
  data.
- **`benchmarks/cantilever/`** holds the FreeCAD/CalculiX numerical mesh study,
  the synthetic load-deflection comparison and a separate comparison with
  published third-party readings. The in-house three-cycle bench procedure
  is pending equipment under issue #5.
- **`examples/robocon_sensor_mount/`** is a standalone downstream study pinned
  to published `hephaistos-metron==0.2.0`. It imports only the installed
  package, keeps its own `study.py`, `test_study.py`, `case.json`, README, and
  committed outputs, and is described separately below.
- **`scripts/smoke_installed.py`** verifies installed package import paths,
  metadata/version agreement, packaged catalog use, API/report rendering, and
  optional release cases from outside the checkout. Its `--release-cases`
  checks require the v0.4.0 branch's `--envelope`, `Metron.envelope()` and
  per-pair diagnostics. The published v0.3.0 load envelope is inline-only.
- **`scripts/verify_portable_wheel.py`** builds a fresh development wheel,
  installs it into a clean venv, checks imports, runs `smoke_installed.py`,
  checks envelope CSV behavior, and runs `scripts/run_portability_tests.py`
  with zero skips/failures required.
- **`scripts/run_portability_tests.py`** loads `tests/test_portability.py` in
  an installed-wheel interpreter and fails on zero/skipped/failing tests.
- **`scripts/verify_standalone_example.py`** creates an isolated environment,
  installs pinned PyPI `hephaistos-metron==0.2.0`, runs the standalone
  example's tests, generates outputs twice, and compares with committed
  references (tolerance-aware CSV/normalized SVG/Markdown checks).
  `scripts/test_standalone_verifier.py` provides offline negative controls for
  that verifier.
- **`.github/workflows/ci.yml`** runs Ubuntu source matrix Python 3.10/3.13,
  Ubuntu packaging/sdist/installed-wheel smoke, Windows/macOS portability
  checks (Python 3.13), and Ubuntu standalone-example verification. These are
  repository infrastructure, not installed wheel features.

## Principal calculation workflow

The verified call path for the default calculation is:

```mermaid
flowchart TD
    CASE["JSON case file"] --> LOAD["metron.case.load_case_file"]
    LOAD --> PARSE["parse_case_document: strict validation + one-time SI conversion"]
    PARSE --> VALID["Validated Case in SI"]
    CAT["Optional catalog JSON"] --> CATLOAD["metron.catalog.load_catalog_file / validate_catalog"]
    CATLOAD --> CATVALID["Validated catalog mapping"]
    VALID --> EVAL["metron.solver.evaluate_case(case, catalog=catalog)"]
    CATVALID --> EVAL
    EVAL --> PAIR["For each material × thickness pair"]
    PAIR --> RESOLVE["Resolve elastic_modulus_gpa and density_kg_m3 from catalog or inline; reject ambiguous or unusable records"]
    RESOLVE --> BEAM["metron.beam: I, stress, tip deflection, mass"]
    BEAM --> YIELD["Resolve yield evidence and compute yield safety factor"]
    YIELD --> CHECKS["Check deflection limit, yield safety factor and catalog evidence eligibility"]
    CHECKS --> CAND["CandidateResult: values, checks, rejection codes, utilizations, yield_evidence"]
    CAND --> MORE{"More pairs?"}
    MORE -- yes --> PAIR
    MORE -- no --> SELECT["Feasible candidates: minimum mass; ties by material_id then thickness_m"]
    SELECT --> EVALRES["Evaluation: status, candidates, selected"]
    EVALRES --> REPORT["metron.report.report_dict"]
    REPORT --> ENVELOPE["Versioned JSON result envelope (schema 1.0)"]
    ENVELOPE --> CLI["python -m metron: LF-only JSON on stdout, exit 0 or 1"]
    ENVELOPE --> API["hephaistos.Metron.report(): Python dict"]
    ENVELOPE -. saved JSON, renderer never reruns solver .-> MD["metron.report_markdown / metron-report: LF-only Markdown to stdout or -o"]
    EVALRES --> CAD["hephaistos.cad / metron-export: optional FreeCAD + STEP export"]
    EVALRES --> UQ["hephaistos.uq: inline-only reliability, Monte Carlo, Sobol"]
    EVALRES --> ENV["metron.envelope._evaluated_pairs: inline or catalog-backed load limits"]
    ENV --> CSV["load_envelope: python -m metron.envelope CSV on stdout (CRLF records)"]
    ENV --> PAYLOAD["envelope_dict: load-envelope payload"]
    PAYLOAD --> JSONOUT["metron --envelope / python -m metron.envelope --json: LF-only JSON on stdout"]
    PAYLOAD --> ENVAPI["hephaistos.Metron.envelope(): Python dict"]
```

Case validation failures occur before the pair loop. An unresolvable modulus
or density catalog record ends evaluation immediately with
`CatalogResolutionError`, and no partial selection is returned. The CLI emits
an `invalid_input` JSON envelope and exits `2`; the API raises
`CaseValidationError` with `invalid_catalog` (direct
`metron.solver.evaluate_case` callers receive `CatalogResolutionError`). A
valid evaluation with no feasible candidate exits `1` with
`status = "no_feasible_candidate"` and reports every rejection. Markdown
rendering reads a saved envelope only; it never calls the solver.

## Optional uncertainty architecture

`hephaistos.uq` is a separate, opt-in package included in the v0.2.0 wheel and
main. It uses only the standard library and reads nominal candidates from
`Metron.evaluate()` via `designs(model)`. It rejects any case declaring
`catalog_id` so that varying thickness cannot silently cross catalog evidence
bands.

- `Variation` stores independent uniform relative half-widths for thickness,
  modulus, and load (`±5%` is `0.05`); values must be finite fractions in
  `[0, 1)` and nonzero values below `1e-8` are rejected.
- `Design` stores nominal material/thickness/mass/deflection and stiffness and
  yield margins; it provides `reliability()`, seeded `simulate()`, and
  continuous `minimum_size()` (bisection over `Design._scale`).
- `thickness_trials()` samples a thickness per material/stock option and
  counts the lightest passing specimen or `None`.
- `sobol()` computes exact first/total deflection-variance shares for the
  three independent multiplicative factors.
- `select_stock()` chooses minimum nominal mass among stock meeting a
  reliability target, returning `None` if none qualify.
- `_probability.py` integrates the capped load CDF over modulus with
  Gauss-Legendre quadrature split at active-constraint changes, handling the
  shared load between deflection and yield limits.

These probabilities describe the stated model and bounded uniform assumptions,
not physical measurements or material allowables. Tests are in
`tests/test_uq.py`; the worked script is `docs/examples/uq_study.py`.

## FreeCAD and STEP integration

`hephaistos.cad` is included in the wheel and source distribution but is
optional in execution: `_freecad()` imports `FreeCAD` and `Part` lazily and
raises `CadUnavailableError` with a clear message (CLI exit `2`) when they are
not importable. `export_case()` selects with `Metron` before importing
FreeCAD, so a withheld/no-feasible case writes nothing (CLI exit `1`), and
existing `.FCStd`/`.step` targets are refused before writing. Geometry is one
parametric `Part::Box` named `Arm`; `build_arm_document` verifies solid
validity/volume; `export_step`/`read_step` handle STEP exchange. Tests in
`tests/test_cad_export.py` run the five geometry checks only under an
interpreter where FreeCAD imports; they skip otherwise. See
[cad-export.md](cad-export.md).

## Load-envelope functionality

`metron.envelope` shipped in published v0.3.0 (PR #20) for validated inline
cases. The unreleased v0.4.0 branch adds catalog-backed evaluation: the same
entry point accepts `--catalog` and emits either CSV or a structured `--json`
payload. If any pair lacks applicable yield evidence, CSV refuses the whole
case before writing the header. JSON retains every pair and marks withheld
rows with `lacks_applicable_evidence` and null yield, governing and reserve
values. For a pair with applicable evidence, given reference load `F`,
predicted deflection `δ`, yield safety factor `SF`, and limits `δ_max`,
`SF_min`, the two linear limits are `F × δ_max / δ` and `F × SF / SF_min`; the
smaller governs, ties within relative tolerance `1e-12` are labeled `both`, and
reserve is `governing_limit / F`. These are deterministic teaching limits, not
rated loads or failure probabilities. `hephaistos.uq` remains inline-only.
Tests are `tests/test_envelope.py`.

## Standalone downstream example and reproducibility harness

`examples/robocon_sensor_mount/` is a self-contained downstream consumer
pinned to the published `hephaistos-metron==0.2.0` package. It has its own
README, case JSON, study script, regression tests, and committed results
(CSV, Markdown, SVG). It does not import repository modules; `study.py`
resolves its inputs relative to its own file and supports custom paths/output
directories. It is a repository example on `main` and the branches after it,
outside the installed package; the pinned `0.2.0` dependency is intentional.

The reproducibility harness lives in `scripts/`: `verify_standalone_example.py`
installs the pinned PyPI package in a clean environment, runs the example
tests, generates outputs twice, and compares against committed references;
`test_standalone_verifier.py` exercises offline negative controls;
`verify_portable_wheel.py` + `smoke_installed.py` +
`run_portability_tests.py` verify a freshly built development wheel from
outside the checkout. These scripts are repository infrastructure and are not
included in built distributions. CI runs them as separate jobs described in
[development.md](development.md#13-understanding-ci-failures-and-skips).

## Following one calculation through the code

This trace follows `cases/support_arm_reference.json` through the baseline
pipeline.

### 1. Input and validation

`python -m metron cases/support_arm_reference.json` runs `metron/__main__.py`,
which calls `metron.cli.main()`. The CLI calls `load_case_file()`, which reads
UTF-8 (accepting BOM) with `utf-8-sig`, parses JSON, and calls
`parse_case_document()`.

The case has `schema_version = "1.0"`, beam length `100 mm`, width `20 mm`,
tip force `10 N`, deflection limit `0.50 mm`, minimum yield safety factor
`2.0`, stock thicknesses `[3, 4, 5] mm`, and one inline synthetic material
`SYN-AL-01` with `E = 70 GPa`, `density = 2700 kg/m³`, and
`yield_strength = 150 MPa`. It has no `catalog_id`, so the CLI does not require
`--catalog` and passes `catalog=None` to the solver.

`metron/units.py` conversion at this single input boundary gives:

| Quantity | Case-file input | SI value used by the solver |
| --- | ---: | ---: |
| Length `L` | `100 mm` | `0.1 m` |
| Width `b` | `20 mm` | `0.02 m` |
| Tip force `F` | `10 N` | `10 N` |
| Max tip deflection `δ_max` | `0.50 mm` | `0.0005 m` |
| Stock thicknesses `t` | `3, 4, 5 mm` | `0.003, 0.004, 0.005 m` |
| Elastic modulus `E` | `70 GPa` | `70e9 Pa` |
| Density `ρ` | `2700 kg/m³` | `2700 kg/m³` |
| Yield strength `S_y` | `150 MPa` | `150e6 Pa` |

All subsequent calculations and comparisons use these SI binary64 values;
`*_display` strings are generated only for presentation and never drive a
decision.

### 2. Pair evaluation and implemented equations

`metron.solver.evaluate_case()` loops over one material × three thicknesses.
Because `catalog_id` is absent, `_resolve_property_from_catalog()` returns the
inline `E` and density directly, and `_resolve_yield_from_catalog()` returns
`YieldEvidence(value_pa=150e6, basis="inline", from_catalog=False,
applies=True)`. For each pair, `metron.beam` implements:

```text
I  = b t^3 / 12
σ  = F L (t/2) / I = 6 F L / (b t^2)
δ  = F L^3 / (3 E I) = 4 F L^3 / (E b t^3)
m  = ρ b t L
SF = S_y / σ
```

Checks are inclusive at the boundary: a candidate passes deflection when
`δ <= δ_max` and passes yield when `SF >= SF_min`. For the 4 mm candidate:

```text
L = 0.100 m, b = 0.020 m, t = 0.004 m, F = 10 N
E = 70e9 Pa, rho = 2700 kg/m^3, Sy = 150e6 Pa

I  = 0.020 * 0.004^3 / 12          = 1.0666666667e-10 m^4 = 106.6666667 mm^4
σ  = 10 * 0.100 * 0.002 / I        = 18.75e6 Pa          = 18.75 MPa
δ  = 10 * 0.100^3 / (3 * 70e9 * I) = 4.464285714e-4 m    = 0.4464285714 mm
m  = 2700 * 0.020 * 0.004 * 0.100  = 0.0216 kg           = 21.6 g
SF = 150e6 / 18.75e6               = 8
```

The evaluated outcomes are:

| `t` (mm) | Mass (g) | Max stress (MPa) | Yield SF | Tip deflection (mm) | Checks | Outcome |
| ---: | ---: | ---: | ---: | ---: | --- | --- |
| 3 | 16.2 | 33.3333 | 4.5 | 1.0582 | deflection fails; yield passes | rejected — `tip_deflection_exceeds_limit` |
| 4 | 21.6 | 18.75 | 8.0 | 0.446429 | both pass | feasible; lowest mass → selected |
| 5 | 27.0 | 12.0 | 12.5 | 0.228571 | both pass | feasible, but heavier |

`selection.selected` is the minimum unrounded `mass_kg` among feasible pairs;
exact mass ties are broken by `material_id` in ascending Unicode code-point
order, then `thickness_m` ascending. Here the 4 mm pair is selected at
**21.6 g**. The result envelope records `status = "feasible"`, all candidates,
their checks/rejection codes, and the selection summary.

### 3. Governing numerical constraint versus material evidence eligibility

These are separate concepts in the solver and report:

- **Governing numerical constraint:** `governing_constraint` compares the two
  checks against their limits using `deflection / δ_max` and
  `SF_min / SF`. The larger utilization controls the numerical margin. For the
  4 mm reference candidate, deflection utilization is
  `0.4464285714 / 0.50 = 0.892857...` and yield utilization is `2 / 8 = 0.25`;
  the governing constraint is `tip_deflection`. This is independent of
  whether catalog evidence is eligible.
- **Material evidence eligibility:** a catalog-backed material
  (`catalog_id` present) must have a uniquely applicable yield record with a
  stated `minimum` or `typical` basis and a nonempty applicability note (source
  metadata is reported when provided). Its thickness interval must contain the
  candidate thickness, and its `product_form`, when named, must match the
  case's declared form. If no usable record applies, the candidate is rejected
  with `lacks_applicable_evidence` even when its nominal deflection and yield
  checks pass. Inline-only materials such as `SYN-AL-01` use their inline yield
  value (`basis = "inline"`, `applies = true`).

The report deliberately separates **Governing constraint (numerical)** from
**Yield-evidence eligibility** and **Yield evidence**. `governing_property`
and `governing_source` retain descriptive compatibility metadata; they must
not be treated as a statement that evidence is eligible. For example, the
withheld 10 mm case can show nominal yield numbers under its nominal inline
yield while still being rejected for `lacks_applicable_evidence`.

### 4. Deterministic modulus and density resolution (PR #24)

PR #24, merged as `b4585df` after the v0.2.0 tag, changed how
`elastic_modulus_gpa` and `density_kg_m3` are resolved from a referenced
catalog record. Published v0.2.0 predates that change; it is present in
published v0.3.0 and in the current v0.4.0 branch. The rules implemented in
`metron/solver.py` are:

- An inline material (no `catalog_id`) uses its inline values. In a direct
  solver call, `catalog=None`, a missing catalog material record, or no rows
  for the property also use the inline values; the API and CLI separately
  reject a catalog-backed case with no catalog supplied as `catalog_required`.
- A row applies when its documented `thickness_interval_mm` contains the
  candidate thickness with exact endpoint inclusion, or when the interval is
  `null` (meaning all thicknesses). For example `"(0, 3]"` and `"(3, 6]"`
  assign 3 mm and 3.001 mm to different rows; `"(0, 3]"` and `"[3, 6]"` overlap
  at 3 mm. A broad `null` row overlaps every thickness.
- Exactly one applicable row uses its authoritative `value_gpa` (converted
  GPa → Pa) or `value_kg_m3` (unchanged), independent of row order.
- Two or more applicable rows raise `CatalogResolutionError` with code
  `ambiguous_property_record`; the solver does not pick first/last, average,
  or prefer the inline value. The API maps this to `CaseValidationError`
  (`invalid_catalog`), and the CLI emits `invalid_input` with exit code `2`.
  No partial selection is returned.
- A row with an unusable interval, or an applicable row whose authoritative
  value is missing, JSON `null`, non-numeric, boolean, non-finite,
  non-positive, or overflows when converted to SI, is rejected with
  `invalid_catalog` rather than silently falling back. A valid interval that
  excludes the candidate thickness is ignored.
- Only `value_gpa` and `value_kg_m3` are read; convenience fields `value_pa`
  and `value_g_cm3` never affect a calculation. Catalog material IDs must be
  unique.
- Yield evidence resolution keeps its separate withholding behavior: a pair
  without a unique applicable yield record gets `lacks_applicable_evidence`.
  The selection CLI returns `no_feasible_candidate` (exit `1`) only if no
  pair qualifies.

The full public contract is [json-contract.md](json-contract.md) and the
catalog authoring guide is [material-catalog.md](material-catalog.md).

## Where to begin when changing a subsystem

| If you are changing... | Start here | Also update/check |
| --- | --- | --- |
| Beam formulas, sign/units, safety factor | `metron/beam.py` | Independent hand check, `tests/test_beam.py`, [json-contract.md](json-contract.md), README derivation |
| Case schema, validation, unit conversion | `metron/case.py`, `metron/units.py` | [json-contract.md](json-contract.md), `tests/test_case.py`, `tests/test_api.py`; schema version rule |
| Catalog loading, applicability, modulus/density/yield resolution | `metron/solver.py`, `metron/catalog.py` | [material-catalog.md](material-catalog.md), [json-contract.md](json-contract.md), `tests/test_catalog_resolution.py`, `tests/test_solver.py` |
| Selection, rejection codes, utilization/governing fields | `metron/solver.py`, `metron/report.py` | `tests/test_solver.py`, `tests/test_report.py`, CLI/API parity tests |
| JSON result envelope and display strings | `metron/report.py` | [json-contract.md](json-contract.md), `tests/test_report.py`, `tests/test_api.py`, `tests/test_cli.py` |
| CLI flags/exit codes/error envelopes | `metron/cli.py` | `tests/test_cli.py`, `tests/test_api.py`, [development.md](development.md) |
| Public Python API | `hephaistos/api.py` | `tests/test_api.py`, `tests/test_catalog_resolution.py`, [python-api.md](python-api.md) |
| Markdown report layout/escaping | `metron/report_markdown.py` | [markdown-report.md](markdown-report.md), `tests/test_report_markdown.py`, worked report |
| UQ, Monte Carlo, Sobol, reliability sizing | `hephaistos/uq/__init__.py`, `hephaistos/uq/_probability.py` | [uncertainty.md](uncertainty.md), `tests/test_uq.py`, `docs/examples/uq_study.py` |
| FreeCAD/STEP export | `hephaistos/cad.py` | [cad-export.md](cad-export.md), `tests/test_cad_export.py` under FreeCAD |
| Load envelopes | `metron/envelope.py` | README envelope section, `tests/test_envelope.py` |
| Packaging, entry points, package data, CI | `pyproject.toml`, `MANIFEST.in`, `.github/workflows/ci.yml`, `scripts/` | [development.md](development.md), [release-availability.md](release-availability.md), packaging/portability checks |
| Standalone robotics study | `examples/robocon_sensor_mount/` | Its README and `test_study.py`; `scripts/verify_standalone_example.py`; pinned `requirements.txt` |
| Contributor/onboarding documentation | `CONTRIBUTING.md`, `README.md`, `docs/development.md`, this file, issue forms | Relative-link check, `git diff --check`; do not change runtime code for docs-only PRs |

## Existing architecture versus future proposals

The code and examples above describe the unreleased v0.4.0 branch. The
[roadmap](roadmap.md) lists future or pending work, including the Robocon
usability pilot, the physical three-cycle stiffness repeat under issue #5, a
pilot-driven follow-up release, traceable user-supplied material data, and
repeat downstream use. The roadmap also explicitly defers gears, bearings,
general optimization, a frontend, and Hermes integration until observed use
supports expanding scope. Nothing in those future proposals should be
described as implemented in this architecture, and the synthetic fixtures do
not constitute physical validation.
