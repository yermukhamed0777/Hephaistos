# Hephaistos quick start

Hephaistos is an open-source Python engineering toolkit for evaluating and comparing static rectangular cantilever designs. Its Metron module selects the lightest supplied combination of material and stock thickness that satisfies the applicable mechanical constraints and material-evidence requirements.

This path installs the published **0.3.0** package from PyPI and runs the official reference case. It is a teaching and demonstration workflow, not a design-certification workflow. Physical validation is pending under [issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5).

## Before you start

- Python 3.10 or newer. Check with `python --version` (Windows) or `python3 --version` (macOS/Linux).
- No FreeCAD is required for the commands below. FreeCAD is optional for CAD export.
- Internet access is needed for the first install and case download; the installed solver runs offline afterwards.
- Windows: PowerShell 5.1 or later. macOS/Linux: bash or zsh.
- The commands write files into the current directory. Step 1 creates a new folder and a virtual environment inside it. Run every later step from that folder with the virtual-environment interpreter shown; activation is not required, so the PowerShell execution policy does not matter.

## 1. Create a folder, a virtual environment and install Hephaistos 0.3.0

Windows PowerShell:

```powershell
mkdir hephaistos-quickstart
cd hephaistos-quickstart
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-cache-dir --index-url https://pypi.org/simple hephaistos-metron==0.3.0
.\.venv\Scripts\python.exe -m metron --version
.\.venv\Scripts\python.exe -m pip check
```

macOS/Linux:

```bash
mkdir -p hephaistos-quickstart
cd hephaistos-quickstart
python3 -m venv .venv
./.venv/bin/python -m pip install --no-cache-dir --index-url https://pypi.org/simple hephaistos-metron==0.3.0
./.venv/bin/python -m metron --version
./.venv/bin/python -m pip check
```

Expected output includes `metron 0.3.0` and `No broken requirements found.`

If `python` (Windows) or `python3` (macOS/Linux) is not the interpreter you want to base the environment on, create the environment with an explicit one, for example `py -3.12 -m venv .venv` on Windows or `python3.12 -m venv .venv` on macOS/Linux. Every later command calls the `.venv` interpreter directly, so the global interpreter is not used after this step.

## 2. Download the official reference case

Run this and every later command from the `hephaistos-quickstart` folder created in step 1.

Windows PowerShell:

```powershell
Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/yermukhamed0777/Hephaistos/v0.3.0/cases/support_arm_reference.json' -OutFile support_arm_reference.json
```

macOS/Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/yermukhamed0777/Hephaistos/v0.3.0/cases/support_arm_reference.json -o support_arm_reference.json
```

The file is the case used by the published release. Its SHA-256 is `2b8d4dde1911bc60dec2467f7b0270e1fc37f6c173b52ce1bdb933229623b733`, the SHA-256 of the file contents at tag `v0.3.0` (the Git blob object id for `cases/support_arm_reference.json` is the SHA-1 `9fbd841c6419571eef719f5e30eb2acb7e11da05`). `Invoke-WebRequest -OutFile` and `curl -o` overwrite an existing file with the same name, so use a fresh folder rather than reusing one that holds a different file with this name.

## 3. Run the reference selection

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m metron support_arm_reference.json
```

macOS/Linux:

```bash
./.venv/bin/python -m metron support_arm_reference.json
```

Expected: `status` is `feasible`, the selected material is `SYN-AL-01`, the selected thickness is `4 mm`, the mass is `21.6 g`, tip deflection is about `0.446429 mm`, maximum bending stress is `18.75 MPa`, and the yield safety factor is `8.0`. The command exits `0`.

To save the full JSON report:

- Windows PowerShell: `.\.venv\Scripts\python.exe -m metron support_arm_reference.json | Out-File -FilePath result.json -Encoding utf8`
- macOS/Linux: `./.venv/bin/python -m metron support_arm_reference.json > result.json`

> Windows PowerShell note: plain `>` writes UTF-16, and the Markdown report command rejects that file (`'utf-8' codec can't decode byte 0xff`). Use `Out-File -Encoding utf8` or write with `[System.IO.File]::WriteAllText` using a UTF-8 encoder without a BOM. Both were verified: `Out-File -Encoding utf8` produces a report-readable JSON file.

## 4. Run the load envelope

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m metron.envelope support_arm_reference.json
```

macOS/Linux:

```bash
./.venv/bin/python -m metron.envelope support_arm_reference.json
```

Expected CSV (rounded for display; raw stdout carries full float precision, for example the 4 mm reserve prints `1.1199999999999999` and the 3 mm mass prints `16.200000000000003`):

```csv
material_id,thickness_mm,mass_g,deflection_limit_n,yield_limit_n,governing_limit_n,governing_constraint,load_reserve_ratio
SYN-AL-01,3.0,16.2,4.725,22.5,4.725,deflection,0.4725
SYN-AL-01,4.0,21.6,11.2,40.0,11.2,deflection,1.12
SYN-AL-01,5.0,27.0,21.875,62.5,21.875,deflection,2.1875
```

The 4 mm row is the reference selection: 21.6 g, 11.2 N deflection-limited load, 40 N yield-limited load, governing 11.2 N, and a reserve ratio of 1.12 (12% headroom at the 10 N applied load). The envelope command accepts inline teaching properties only. A catalog-backed case exits `2` with an inline-properties error; the published 0.3.0 distribution includes the envelope, while v0.2.0 does not.

## 5. Generate the Markdown report

From the JSON saved in step 3:

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m metron.report_markdown result.json -o report.md
```

macOS/Linux:

```bash
./.venv/bin/python -m metron.report_markdown result.json -o report.md
```

Verified on the reference case: the report is generated and contains the `4 mm` / `21.6 g` selection.

## 6. Use the Python API with the packaged catalog

The installed package ships its material catalog but does not ship case files. Download the synthetic extrusion case from the `v0.3.0` tag first; this example uses the downloaded case and the packaged catalog, so no repository checkout is needed.

Windows PowerShell:

```powershell
Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/yermukhamed0777/Hephaistos/v0.3.0/cases/support_arm_synthetic_extrusion.json' -OutFile support_arm_synthetic_extrusion.json
```

macOS/Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/yermukhamed0777/Hephaistos/v0.3.0/cases/support_arm_synthetic_extrusion.json -o support_arm_synthetic_extrusion.json
```

The case is `cases/support_arm_synthetic_extrusion.json` at `v0.3.0`. Its SHA-256 is `0e41dc49651bc64344a448e8998e93db96a7bd2dd437daa105bee4613dc10fd1`, the SHA-256 of the file contents at that tag (the Git blob object id for that path is the SHA-1 `29de0190cfbc52b8a1ece7b237880b0e2c446186`). If a copy is already present, confirm its SHA-256 before using it; a stale or partial file will not produce the documented selection.

Save the following as `api_example.py` (UTF-8) in the same folder, then run it with the virtual-environment interpreter as shown.

```python
import json
from importlib import resources
from hephaistos import Metron

catalog_resource = resources.files("metron").joinpath("data/materials_catalog.json")
catalog = json.loads(catalog_resource.read_text(encoding="utf-8"))
result = Metron.from_file("support_arm_synthetic_extrusion.json", catalog=catalog).report()
print(json.dumps({
    "status": result["status"],
    "selected_material": result["selection"]["selected"]["material_id"],
    "selected_thickness_mm": result["selection"]["selected"]["thickness_mm_display"] + " mm",
    "selected_mass_g": result["selection"]["selected"]["mass_g_display"] + " g",
}, indent=2))
```

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe api_example.py
```

macOS/Linux:

```bash
./.venv/bin/python api_example.py
```

Expected output:

```json
{
  "status": "feasible",
  "selected_material": "SYN-AL-B",
  "selected_thickness_mm": "4 mm",
  "selected_mass_g": "21.6 g"
}
```

With the downloaded case, this selects `SYN-AL-B`, `4 mm`, and `21.6 g`.

## Exit codes

| Code | Meaning for the main selection command |
|---:|---|
| 0 | A feasible selection was found. |
| 1 | No candidate satisfies the constraints. |
| 2 | Invalid input or catalog. |

These meanings apply to the main selection command. Do not generalise them to every optional CLI; check `python -m metron.envelope --help` and the relevant command's documentation.

## Interpret the result

The reference case is a 100 mm long, 20 mm wide arm with a 10 N downward tip load. The constraints are a maximum tip deflection of 0.50 mm and a minimum yield safety factor of 2.0. The synthetic material has E = 70 GPa, density = 2700 kg/m³, and yield strength = 150 MPa. Available thicknesses are 3, 4 and 5 mm.

- The 3 mm candidate is lighter (16.2 g) but its deflection-limited load is only 4.725 N, so 10 N exceeds the limit.
- The 4 mm candidate is the lightest eligible option: 21.6 g, 11.2 N deflection limit, 40 N yield limit, governing 11.2 N, reserve ratio 1.12.
- The 5 mm candidate also satisfies the constraints (27.0 g, 21.875 N deflection limit, 62.5 N yield limit), but it carries more mass.
- Increasing the applied load eventually makes the 4 mm option exceed the analytical deflection requirement; the yield limit remains much higher.

The selection is deterministic for the supplied inputs. Material-evidence eligibility, deterministic selection, load-envelope calculation, and uncertainty-based reliability are separate concepts. The load-envelope numbers are an idealized model: the reserve ratio applies to that model, and the result is not a certified safe-operating claim.

## Limitations

- Material properties are synthetic teaching data, not real alloy or manufacturer data.
- Loading is static; the model does not analyse fatigue, dynamics, or impact.
- The beam is treated as a rectangular cantilever with idealized boundary conditions.
- The tool is not a general FEA, structural-optimization, or design-certification package.
- The load envelope supports inline properties only; catalog-backed envelope calculations are not currently supported.
- Uncertainty-based reliability is not claimed by this workflow.
- No physical validation or certification is claimed. See [issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5).

## Troubleshooting

- **`python` or `python3` not found, or the wrong interpreter:** create the virtual environment with an explicit interpreter (`py -3.12 -m venv .venv` on Windows, `python3.12 -m venv .venv` on macOS/Linux), then re-run the rest of step 1. Every later command calls `.venv` directly; check with `.\.venv\Scripts\python.exe -m metron --version` (Windows) or `./.venv/bin/python -m metron --version` (macOS/Linux).
- **Installed package not found:** confirm you are in the `hephaistos-quickstart` folder and that the command uses the `.venv` interpreter. Check with `.\.venv\Scripts\python.exe -c "import metron; print(metron.__file__)"` (Windows) or `./.venv/bin/python -c "import metron; print(metron.__file__)"` (macOS/Linux); the path must be inside the folder's `.venv`, not a repository checkout.
- **`CaseValidationError: Case file not found: <name>.json`:** the case file is not in the current folder. Download it as shown in steps 2 and 6, or run the command from the folder that contains it.
- **`catalog_required` (exit 2):** the case references a catalog ID and no catalog was supplied, or the envelope command was given a catalog-backed case. Use a catalog with the API/CLI or inline properties.
- **`lacks_applicable_evidence` (exit 1, `no_feasible_candidate`):** the case references a catalog material whose yield evidence has no uniquely applicable record at that thickness. This is a material-evidence rejection, not a numerical deflection or yield failure and not invalid input; check the catalog record's product form, thickness interval and source.
- **Report command cannot read the JSON:** Windows PowerShell `>` produced UTF-16. Re-save with `Out-File -Encoding utf8` or a UTF-8 no-BOM writer, then run `report_markdown`.
- **`pip check` reports missing requirements:** recreate the virtual environment as in step 1 and install only into it.

## Links

- [Hephaistos v0.3.0 GitHub release](https://github.com/yermukhamed0777/Hephaistos/releases/tag/v0.3.0)
- [hephaistos-metron 0.3.0 on PyPI](https://pypi.org/project/hephaistos-metron/0.3.0/)
- [Python API](python-api.md)
- [JSON contract](json-contract.md)
- [Development and build notes](development.md)
- [Physical validation issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5)

## Verification note

This quick start was rehearsed on Windows with PowerShell 5.1 in fresh folders and virtual environments with Python 3.12.13 and 3.14.6. The step 1 block (folder, virtual environment, published wheel install and two checks) completed in about 30 s. The reference selection, envelope, report, API example (after downloading the case as documented), invalid-input, infeasible-input, missing-case, catalog-required, withheld-evidence and PowerShell encoding checks completed successfully. The macOS/Linux command blocks were syntax-checked with `bash -n` but not executed on macOS or Linux. Those are automated verification times, not an independent human onboarding time. The approximately five-minute onboarding target has not been demonstrated by a participant.
