# Hephaistos: Metron

**Metron — a transparent material and stock-thickness selector for a static cantilever.**

Metron answers one engineering question:

> For a rectangular cantilever under a static tip load, which supplied material and stock thickness meet both a tip-deflection limit and a yield safety factor at the lowest mass?

It is a small, offline Python tool. It opens a unit-explicit JSON case, evaluates every supplied material/thickness pair, reports every rejection reason, and returns the lightest feasible option. The decision is reproducible and can be checked by hand.
It is intended for students, robotics teams and engineers who need a transparent, inspectable starting point for a simple cantilever study. It is not a general FEA, structural-optimization or design-certification tool, and it has not been physically validated.

**Every bundled material record is synthetic.** No case describes a real alloy, product or
manufacturer. The catalog examples show both a supported selection and a candidate
withheld when no yield record applies to its requested stock thickness.

**Start here for the complete cantilever example:**
[`docs/cantilever-workflow.md`](docs/cantilever-workflow.md) walks from the requirement and
material evidence through the selection decision, CAD, simulation, the synthetic
measurement comparison and the bench repeat that is awaiting equipment.

> **Unreleased — v0.4.0 candidate; publication on hold.** The
> `feat/envelope-diagnostics-v040` development branch adds
> model-validity diagnostics and a catalog-backed, fail-closed load envelope. It is not merged,
> tagged or published. See the [draft v0.4.0 release notes](docs/release-notes/v0.4.0.md) and the
> [candidate checklist](docs/release-checklist-v0.4.0.md). Published availability remains
> [`hephaistos-metron==0.3.0`](https://pypi.org/project/hephaistos-metron/0.3.0/), which is what
> the quickstart below installs.

---

## Quickstart from PyPI

Use Python 3.10 or newer and an empty working folder. The
[Metron 0.3.0 wheel](https://pypi.org/project/hephaistos-metron/0.3.0/)
includes the CLI, Python API, Markdown report tool and uncertainty quantification
module (`hephaistos.uq`). The commands below download the
[matching synthetic case](https://raw.githubusercontent.com/yermukhamed0777/Hephaistos/v0.3.0/cases/support_arm_reference.json)
separately. After setup, the calculation and report run offline.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install hephaistos-metron==0.3.0
Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/yermukhamed0777/Hephaistos/v0.3.0/cases/support_arm_reference.json' -OutFile support_arm_reference.json
.\.venv\Scripts\python.exe -m metron .\support_arm_reference.json | Out-File -Encoding utf8 .\result.json
.\.venv\Scripts\python.exe -m metron.report_markdown .\result.json -o .\report.md
```

**Linux and macOS**

On Debian or Ubuntu, install your distribution's `python3-venv` package if
`venv` is missing.

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install hephaistos-metron==0.3.0
curl -fsSL https://raw.githubusercontent.com/yermukhamed0777/Hephaistos/v0.3.0/cases/support_arm_reference.json -o support_arm_reference.json
./.venv/bin/python -m metron support_arm_reference.json > result.json
./.venv/bin/python -m metron.report_markdown result.json -o report.md
```

Open `report.md`. The synthetic reference case selects **4 mm** stock at
**21.6 g**. The solver writes `"status": "feasible"` to `result.json` and exits
with code `0`. PowerShell's `Out-File -Encoding utf8` keeps the JSON readable
by the report command on Windows PowerShell 5.1.

Full onboarding, exit codes and troubleshooting: [docs/quick-start.md](docs/quick-start.md).

Load envelope (0.3.0): `python -m metron.envelope support_arm_reference.json` reports the 11.2 N / 40 N limits and a 1.12 reserve ratio at 10 N; it accepts inline properties only.

## Try uncertainty quantification in v0.3.0

How much mass does a higher reliability target cost? In the synthetic
two-material example, a 95% target selects 5 mm low-density stock at 18 g.
At 99%, Metron selects 5 mm aluminium-like stock at 27 g.

The wheel omits the example scripts and case files. Download and extract
[`hephaistos_metron-0.3.0.tar.gz` from the v0.3.0 release](https://github.com/yermukhamed0777/Hephaistos/releases/tag/v0.3.0).
With a Python 3.10+ virtual environment activated, run these commands from
the extracted folder containing `pyproject.toml`.

```sh
python -m pip install hephaistos-metron==0.3.0
python docs/examples/uq_study.py
```

See the [UQ guide](docs/uncertainty.md) and [release notes](docs/release-notes/v0.3.0.md)
for the assumptions. These probabilities describe the model. The
[physical stiffness test](https://github.com/yermukhamed0777/Hephaistos/issues/5)
still awaits equipment.

## Standalone example — robotics sensor mount

The [standalone study](https://github.com/yermukhamed0777/Hephaistos/tree/main/examples/robocon_sensor_mount)
runs with the published `hephaistos-metron==0.2.0` package, which the study pins deliberately. At 10 N, the lightest nominal choice weighs
18 g. Requiring 99% modeled reliability increases that to 27 g (+50%).
The [worked report](https://github.com/yermukhamed0777/Hephaistos/blob/main/examples/robocon_sensor_mount/results/engineering-report.md)
uses synthetic inputs. The study and report are repository-only; they are not included in the published wheel or sdist. Physical validation remains pending.

## Examples from a source checkout

The following examples use the files in a source checkout. Start in the
repository root with Python 3.10 or newer. Metron has no runtime dependencies.

Run the two-material example:

```powershell
python -m metron .\cases\support_arm_material_choice.json
```

Run the catalog-backed screening example separately.

```powershell
python -m metron .\cases\support_arm_withheld_10mm.json --catalog .\metron\data\materials_catalog.json
```

The 10 mm candidate uses a typical elastic modulus of **70 GPa** and predicts a nominal
tip deflection of **0.0285714 mm**.

The CLI exits 1 with `lacks_applicable_evidence`: the synthetic catalog record has no
documented thickness interval. Only one matching, bounded yield record with a source note,
a stated value basis and a matching product form can support a catalog-backed selection.

Run a supported catalog-backed selection:

```powershell
python -m metron .\cases\support_arm_synthetic_extrusion.json --catalog .\metron\data\materials_catalog.json
```

It selects 4 mm at 21.6 g. The worked case, catalog record and rejection checks are in
[`docs/synthetic-extrusion-selection.md`](docs/synthetic-extrusion-selection.md).

For your own material data, use the [stock catalog template and guide](docs/material-catalog.md).

Optional console-script installation:

```powershell
python -m pip install -e .
metron .\cases\support_arm_reference.json
```

Run the installed CLI or call the Python API to use Metron in a script.

### Python API

The same validated pipeline is available as a small public API:

```python
from hephaistos import Metron

result = Metron.from_file(
    "cases/support_arm_synthetic_extrusion.json",
    catalog="metron/data/materials_catalog.json",
).report()

print(result["status"])                                          # feasible
print(result["selection"]["selected"]["thickness_mm_display"])   # 4
print(result["selection"]["selected"]["mass_g_display"])         # 21.6
```

`catalog` may be a path, an already-loaded mapping, or omitted for inline-only cases.
`Metron.from_dict(document, catalog=...)` accepts a parsed case, and `.evaluate()` and
`.select()` expose the solver objects. See [`docs/python-api.md`](docs/python-api.md) for
errors and the result fields a report can rely on. The CLI remains `python -m metron`.

### Optional uncertainty analysis

The [UQ guide](docs/uncertainty.md) and [worked study](docs/examples/uq_study.py)
cover thickness sweeps, Monte Carlo failure rates, Sobol indices and reliability-based
sizing. Install this checkout to use `hephaistos.uq`. It uses inline synthetic cases
and needs no additional dependencies. Physical validation is pending equipment.

### Markdown report

Render a saved result envelope to Markdown:

```powershell
python -m metron .\cases\support_arm_synthetic_extrusion.json --catalog .\metron\data\materials_catalog.json | Out-File -Encoding utf8 .\result.json
python -m metron.report_markdown result.json -o report.md
```

The output is deterministic, shows the inputs, limits, assumptions, every candidate with its
governing constraint and the yield evidence actually used, and the selection or the reason
none qualified. See [`docs/markdown-report.md`](docs/markdown-report.md) and the
[worked example](docs/examples/support_arm_synthetic_extrusion.report.md).

### CAD and STEP export

With FreeCAD's bundled Python (FreeCAD is optional for everything else):

```powershell
& "$freecadBin\python.exe" -B -m hephaistos.cad .\cases\support_arm_reference.json --output .\cad-output
```

This writes an editable parametric `.FCStd` document and a `.step` file for the selected
candidate. A case with no qualifying candidate exits 1 and writes neither file. See
[`docs/cad-export.md`](docs/cad-export.md).

---

## Load envelope (published in v0.3.0)

How much tip load can each stock option carry under the two model limits?
The published 0.3.0 wheel, sdist and GitHub release include `metron.envelope`; it is not in v0.2.0. Run this example from the repository root with Python 3.10+.

```sh
python -m metron.envelope cases/support_arm_reference.json
```

The UTF-8 CSV includes every material and thickness pair, even those that fail at
the specified load. For the synthetic 4 mm arm, the deflection limit permits
11.2 N and the required yield safety factor permits 40 N. The smaller limit
governs. At a 10 N reference load, the reserve ratio is 11.2 / 10 = 1.12.
A ratio below 1 means the requested load exceeds a model limit.

For positive reference load F, predicted deflection δ and yield safety factor SF,
the two limits are F × δ_max / δ and F × SF / SF_min. This assumes linear
elastic bending with an ideal clamp and a static tip load. The CSV labels
the controlling constraint `deflection`, `yield` or `both` (relative tolerance
1e-12). It always uses the smaller numerical limit.

Use inline properties only. A case containing any `catalog_id` exits with
code 2 and no CSV, so this example cannot bypass catalog evidence checks.
These deterministic teaching results do not establish a rated load or
failure probability. [Physical validation](https://github.com/yermukhamed0777/Hephaistos/issues/5)
awaits equipment.

## The support-arm question

This is an illustrative teaching example, not a real Robocon part.

- A straight support arm of length **L = 100 mm** and width **b = 20 mm**.
- One end is an ideal clamp; a **F = 10 N** downward point load acts at the free end.
- Stock thickness **t** is available in **3, 4 and 5 mm**.
- The tip may deflect at most **0.50 mm**.
- The yield safety factor must be at least **2.0**.

The synthetic reference fixture is `SYN-AL-01`: **E = 70 GPa**, **density = 2700 kg/m³**, **illustrative yield strength = 150 MPa**. These values make the first check match a hand calculation. They are not the properties of a named alloy.

### Bending orientation

`t` is the cross-section dimension **in the bending direction** — the direction the tip moves. `b` is perpendicular to the load. The arm is loaded on its narrow edge as drawn.

```text
SIDE VIEW (x-y bending plane)

  clamp
   ||====================================> x
   ||   L = 100 mm                   F = 10 N
   ||                                  |
   ||                                  v  (downward at the free end)

CROSS-SECTION (looking along the arm)

  +----------------------+  ^
  |                      |  |  t = 3, 4 or 5 mm
  |                      |  |  (bending direction)
  +----------------------+  v
  <------ b = 20 mm ------>

  into the page: width b; vertical: thickness t
```

The load convention, sign conventions and supported model are also emitted in every JSON result under `assumptions`.

---

## Result for the 3 / 4 / 5 mm case

Bundled case: [`cases/support_arm_reference.json`](cases/support_arm_reference.json).

| Material | t (mm) | Mass (g) | Max stress (MPa) | Yield SF | Tip deflection (mm) | Strength | Deflection | Decision |
|---|---:|---:|---:|---:|---:|:---:|:---:|---|
| SYN-AL-01 | 3 | 16.2 | 33.3333 | 4.5 | 1.0582 | pass | **fail** | rejected — too flexible |
| SYN-AL-01 | 4 | **21.6** | **18.75** | **8.0** | **0.446429** | pass | pass | **selected** |
| SYN-AL-01 | 5 | 27.0 | 12.0 | 12.5 | 0.228571 | pass | pass | feasible, but 5.4 g heavier |

**Why 3 mm loses despite passing strength.** Its stress is 33.3333 MPa and its safety factor is 4.5, comfortably above the required 2.0. But deflection scales as `1/t³`: the 3 mm tip moves 1.0582 mm, which is more than twice the 0.50 mm permitted. Strength alone is not the governing constraint.

**Why 5 mm loses despite passing both constraints.** It deflects only 0.228571 mm and has a safety factor of 12.5, so it is genuinely feasible. It simply weighs 27.0 g, versus 21.6 g for the 4 mm option. The selection is driven by mass among feasible candidates.

The 4 mm option is feasible and is the lightest feasible pair. That is the whole decision.

### Selection across two materials

Bundled case: [`cases/support_arm_material_choice.json`](cases/support_arm_material_choice.json). The second fixture, `SYN-LD-02`, is synthetic and has **E = 40 GPa**, **density = 1800 kg/m³** and **illustrative yield strength = 120 MPa**.

| Material | t (mm) | Mass (g) | Max stress (MPa) | Yield SF | Tip deflection (mm) | Constraints | Decision |
|---|---:|---:|---:|---:|---:|:---:|---|
| SYN-AL-01 | 3 | 16.2 | 33.3333 | 4.5 | 1.0582 | deflection fails | rejected |
| SYN-AL-01 | 4 | 21.6 | 18.75 | 8.0 | 0.446429 | pass | feasible |
| SYN-AL-01 | 5 | 27.0 | 12.0 | 12.5 | 0.228571 | pass | feasible |
| SYN-LD-02 | 3 | 10.8 | 33.3333 | 3.6 | 1.85185 | deflection fails | rejected |
| SYN-LD-02 | 4 | 14.4 | 18.75 | 6.4 | 0.78125 | deflection fails | rejected |
| **SYN-LD-02** | **5** | **18.0** | **12.0** | **10.0** | **0.4** | **pass** | **selected** |

The lighter 3 mm and 4 mm versions of the low-density material are rejected on deflection. Its 5 mm version is still the lightest feasible option at **18.0 g**, 3.6 g lighter than the reference material at 4 mm. This is a material-and-thickness interaction, not a material-only ranking.

---

## Portfolio visuals

The teaching arm can also be screened with cited public properties for
**6061-T6**, **5052-H32** and **mild steel represented by ASTM A36**. Those
values are handbook screening numbers, not catalog records and not design
allowables. The bundled catalogs remain synthetic.

![Mass versus thickness for 6061-T6, 5052-H32 and mild steel](docs/portfolio/mass-vs-thickness.svg)

![Deflection-governed and yield-governed regions](docs/portfolio/governing-regions.svg)

At the 10 N teaching load, deflection sets the minimum thickness for all three
materials. On the 3/4/5 mm set, 6061-T6 and 5052-H32 select 4 mm; A36 already
passes at 3 mm and is heavier because of density. Sources, the hand check and
the governing-region chart are in
[`docs/portfolio/selection-charts.md`](docs/portfolio/selection-charts.md).

A real-versus-synthetic stiffness comparison **cannot be made from the current
repository**. The left panel below is the invented workflow data; the right
panel has no real curve because issue #5 readings are missing. See
[`docs/portfolio/real-vs-synthetic.md`](docs/portfolio/real-vs-synthetic.md).

![Synthetic comparison beside the missing real bench curve](docs/portfolio/real-vs-synthetic.svg)

---

## Derivation

For a straight, slender, homogeneous, isotropic, linearly elastic beam with an ideal clamp and a transverse point load at the free end, Euler–Bernoulli beam theory gives:

```text
Second moment of area:        I  = b t^3 / 12
Maximum bending stress:       σ  = F L (t/2) / I  = 6 F L / (b t^2)
Tip deflection:               δ  = F L^3 / (3 E I) = 4 F L^3 / (E b t^3)
Mass:                         m  = ρ b t L
Yield safety factor:          SF = S_y / σ
```

`σ` is the nominal maximum bending stress at the fixed end, at the outer fibres (`y = ±t/2`). `δ` is the downward tip displacement. The model assumes small deflections; it does not include shear deformation, self-weight, stress concentrations, buckling, fatigue or plastic redistribution.

### Hand check of the 4 mm reference case

```text
L = 0.100 m, b = 0.020 m, t = 0.004 m, F = 10 N
E = 70e9 Pa, rho = 2700 kg/m^3, Sy = 150e6 Pa

I  = 0.020 * 0.004^3 / 12            = 1.0666667e-10 m^4
σ  = 10 * 0.100 * 0.002 / I           = 18.75e6 Pa   = 18.75 MPa
δ  = 10 * 0.100^3 / (3 * 70e9 * I)    = 4.4642857e-4 m = 0.446429 mm
m  = 2700 * 0.020 * 0.004 * 0.100     = 0.0216 kg     = 21.6 g
SF = 150e6 / 18.75e6                  = 8.0
```

Those are the values printed in `max_bending_stress_pa`, `tip_deflection_m`, `mass_kg` and `yield_safety_factor`. The `_display` fields are six-significant-digit strings for humans. All comparisons and the selection use the unrounded binary64 values; display rounding never changes a decision.

### Why thickness can matter more than a higher-yield-strength material

Two different constraints are in play:

- **Stiffness:** `δ ∝ 1/t³` and `δ ∝ 1/E`. Yield strength does not appear. A higher `S_y` cannot rescue a deflection failure.
- **Strength:** `σ ∝ 1/t²`, so `SF ∝ S_y t²`. Thickness is very effective here as well, but it also adds mass linearly, `m ∝ t`.

Going from 3 mm to 4 mm reduces deflection by a factor of `(4/3)³ = 2.37` and stress by `(4/3)² = 1.78`, while adding only 33% mass. A higher-yield-strength material can avoid a strength failure, but if deflection governs, increasing `E`, increasing `t`, shortening `L`, or reducing `F` is what matters. In the two-material case, the low-density material has a lower modulus and needs 5 mm to meet stiffness, but it still wins on total mass.

### Selection and ties

Every supplied material × stock-thickness pair is evaluated. A candidate is feasible when **both** checks pass. Boundary equality passes (`δ <= limit`, `SF >= minimum`). The selected candidate is the one with the lowest unrounded `mass_kg`.

Exact mass ties are resolved deterministically by `material_id` in ascending Unicode code-point order, then `thickness_m` ascending. The rule is included in the JSON output.

If no candidate qualifies, Metron still returns a valid JSON engineering result with `status = "no_feasible_candidate"`, every candidate's rejection reasons and a `failed_constraints` summary. That is different from invalid input, which returns `status = "invalid_input"` and structured validation errors.

---

## Input and output

A case is one JSON object. **Units live in the field names; there is no generic `units` setting.** Supported input fields:

| Field | Unit | Meaning |
|---|---|---|
| `beam.length_mm` | mm | Cantilever length `L` |
| `beam.width_mm` | mm | Width `b`, perpendicular to the load |
| `beam.tip_force_n` | N | Downward static point load at the free end |
| `constraints.max_tip_deflection_mm` | mm | Maximum permitted tip deflection |
| `constraints.min_yield_safety_factor` | — | Minimum permitted yield safety factor |
| `stock_thicknesses_mm` | mm | Unique positive stock thicknesses to evaluate |
| `materials[].id` | — | Unique material identifier included in the output |
| `materials[].name` | — | Human-readable label |
| `materials[].provenance` | — | Source/limitations label; required |
| `materials[].elastic_modulus_gpa` | GPa | Young's modulus `E` |
| `materials[].density_kg_m3` | kg/m³ | Density `ρ` |
| `materials[].yield_strength_mpa` | MPa | Yield strength `S_y` |
| `materials[].catalog_id` (optional) | — | Catalog record used for applicable yield evidence |
| `materials[].product_form` (optional) | — | Stock form such as `extrusion` or `plate`; must match a catalog yield record that names a form |

The parser rejects unknown fields (including ambiguous `length` or `units`), numeric strings, booleans, non-finite values, non-positive dimensions, out-of-range unit conversions and duplicate IDs/thicknesses. All conversions to SI happen at this one input boundary. A finite input whose calculation cannot be represented is reported as structured invalid input (`numerical_range`, exit code `2`), not as a crash or a false "no feasible candidate". UTF-8 case files with or without a byte-order mark are accepted. See [`docs/json-contract.md`](docs/json-contract.md) for the full schema and output fields.

The CLI is one entry point:

```text
python -m metron CASE_FILE [--compact] [--catalog CATALOG_FILE]
```

Exit codes:

| Code | Meaning |
|---:|---|
| `0` | `status = "feasible"`; a selected candidate is present |
| `1` | `status = "no_feasible_candidate"`; valid result, no qualifying pair |
| `2` | `status = "invalid_input"`; malformed JSON, missing file or validation failure |

The CLI prints JSON to stdout in both success and validation-failure cases. For a Hermes/Ollama integration, call `python -m metron <case>` (or the installed `metron`) and parse stdout. No LLM is needed for the calculation.

---

## Verification

The [FreeCAD and CalculiX cantilever benchmark](benchmarks/cantilever/README.md) is a numerical
solid-model study. The [synthetic load–deflection comparison](benchmarks/cantilever/synthetic-comparison.md)
uses invented readings to exercise the comparison workflow, not a Hephaistos bench test; an
in-house repeat is pending. Both check tip stiffness only, not yield strength.

The suite uses only Python's standard library. Its expected physics values are computed independently rather than read from the solver's output.

```powershell
python -m unittest discover -s tests -t . -v
```

Coverage includes:

- the reference values `I = 1.0666667e-10 m⁴`, `σ = 18.75 MPa`, `δ = 0.446429 mm`, `m = 21.6 g`, `SF = 8`;
- doubling force doubles both stress and deflection;
- doubling thickness reduces stress by four and deflection by eight;
- inclusive equality at the safety-factor boundary;
- missing properties, invalid dimensions, ambiguous units, non-finite values and booleans;
- out-of-range conversions, overflow/underflow numeric failures and UTF-8 BOM input;
- selection across materials, exact-mass tie-breaking and no-feasible-candidate outcomes;
- the normal CLI entry point, all three exit codes and machine-readable validation errors;
- the synthetic catalog-backed selection, product-form and thickness rejection, and Python/CLI agreement;
- the synthetic cantilever comparison workflow and the FreeCAD/CalculiX mesh study;
- the portfolio selection-chart calculations and the labeled real-vs-synthetic figure.

The local result and exact commands are recorded in [`docs/verification.md`](docs/verification.md). GitHub Actions runs the same tests on push and pull request via [`.github/workflows/ci.yml`](https://github.com/yermukhamed0777/Hephaistos/blob/main/.github/workflows/ci.yml); the workflow file is repository-only and is not included in the sdist.

**What the checks establish:** agreement between the implementation and the stated Euler–Bernoulli beam model. They do **not** establish that a physical arm behaves this way. Physical validation would require measured dimensions, measured material properties, a characterized clamp, controlled loading and deflection/strain measurements. The synthetic fixtures are not a substitute for any of that.

---

## Assumptions and limitations

- Static, uniaxial, small-deflection Euler–Bernoulli bending only; no shear deformation or large-displacement effects.
- Ideal rigid clamp at one end; a single transverse point load at the free end.
- Straight, prismatic, rectangular section; constant homogeneous isotropic properties.
- Nominal stress only. No stress concentration at the clamp, surface finish, holes, welds, threads or contact effects.
- No self-weight, dynamic load, vibration, fatigue, creep, buckling, local crippling or plastic redistribution.
- Material fixtures are synthetic and not design data; density and modulus are treated as deterministic constants.
- Stock thickness is exact; no mill tolerance, corrosion allowance, coating or surface treatment.
- The mass is the beam only, excluding clamp hardware, fasteners and non-structural material.
- A yield safety factor is not a complete design code check.

Deferred beyond this milestone: real material databases, model adapters, Hermes/Ollama integration code, persistence and any frontend.

---

## Repository map

```text
Hephaistos/
├── benchmarks/
│   └── cantilever/                      # CAD/FEA study, synthetic comparison, bench procedure
├── cases/
│   ├── support_arm_reference.json       # 3/4/5 mm reference case
│   ├── support_arm_material_choice.json # two-material comparison
│   ├── support_arm_withheld_10mm.json   # withheld 10 mm example
│   ├── support_arm_synthetic_extrusion.json # synthetic extrusion-like selection
│   └── support_arm_synthetic_sheet.json # synthetic sheet-like selection
├── docs/
│   ├── portfolio/                      # selection charts and real-vs-synthetic report
│   ├── synthetic-extrusion-selection.md # worked synthetic selection
│   ├── cantilever-workflow.md          # end-to-end entry point
│   ├── markdown-report.md              # report command and behavior
│   ├── python-api.md                   # API example and report fields
│   ├── roadmap.md                      # released scope and next milestones
│   ├── json-contract.md
│   └── verification.md
├── hephaistos/
│   ├── api.py                           # public Metron facade (from hephaistos import Metron)
│   └── cad.py                           # optional FreeCAD/STEP export command
├── metron/
│   ├── beam.py                          # closed-form SI calculations
│   ├── case.py                          # validation and one-time SI conversion
│   ├── catalog.py                       # catalog loading shared by API and CLI
│   ├── solver.py                        # pair evaluation and selection
│   ├── report.py                        # stable JSON result contract
│   ├── cli.py                           # command-line entry point
│   └── __main__.py
├── tests/
├── .github/workflows/ci.yml
├── pyproject.toml
└── README.md
```

## License

Hephaistos's original code, documentation and generated outputs are released
under the MIT license; see [LICENSE](LICENSE). The bundled material catalog and
comparison data are synthetic. Files generated with FreeCAD, CalculiX and
matplotlib are inventoried in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md); those tools are not
distributed.

## Contributing and maintenance

[CONTRIBUTING.md](https://github.com/yermukhamed0777/Hephaistos/blob/main/CONTRIBUTING.md) explains how to report bugs and propose
engineering, documentation, or template changes. [docs/development.md](docs/development.md)
covers reproducible setup, tests, reports, packaging, and installed-wheel checks
on Windows, Linux, and macOS; [docs/architecture.md](docs/architecture.md) maps
the code and follows the reference calculation; and
[docs/release-availability.md](docs/release-availability.md) distinguishes
published releases from unreleased main-only features. Report security concerns
as described in [SECURITY.md](https://github.com/yermukhamed0777/Hephaistos/blob/main/SECURITY.md), not in a public issue.
CONTRIBUTING.md, SECURITY.md and `.github/workflows/ci.yml` are repository-only
files, not included in the sdist; links open the GitHub source.

## Next milestones

The [roadmap](docs/roadmap.md) tracks the Robocon usability pilot, the physical
stiffness repeat and the next release. See the [pilot packet](docs/pilot/README.md)
to try Metron on a team task, or the [contribution guide](https://github.com/yermukhamed0777/Hephaistos/blob/main/CONTRIBUTING.md) to
report a reproducible issue.
