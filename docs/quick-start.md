# Hephaistos quick start

Hephaistos is an open-source Python engineering toolkit for evaluating and comparing static rectangular cantilever designs. Its Metron module selects the lightest supplied combination of material and stock thickness that satisfies the applicable mechanical constraints and material-evidence requirements.

This path installs the published **0.3.0** package from PyPI and runs the official reference case. It is a teaching and demonstration workflow, not a design-certification workflow. Physical validation is pending under [issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5).

## Before you start

- Python 3.10 or newer. Check with `python --version` (Windows) or `python3 --version` (macOS/Linux).
- No FreeCAD is required for the commands below. FreeCAD is optional for CAD export.
- Internet access is needed for the first install and case download; the installed solver runs offline afterwards.
- Windows: PowerShell 5.1 or later. macOS/Linux: bash or zsh.
- A virtual environment is recommended. The examples use `python`; if that is not the interpreter you installed into, use the full path or `py -3.12` on Windows.

## 1. Install Hephaistos 0.3.0

Windows PowerShell:

```powershell
python -m pip install --no-cache-dir --index-url https://pypi.org/simple hephaistos-metron==0.3.0
python -m metron --version
python -m pip check
```

Expected output includes `metron 0.3.0` and `No broken requirements found.`

macOS/Linux:

```bash
python3 -m pip install --no-cache-dir --index-url https://pypi.org/simple hephaistos-metron==0.3.0
python3 -m metron --version
python3 -m pip check
```

If `python` is not the interpreter that received the package, use the virtual environment's interpreter or the launcher for your Python. Avoid running the command from a repository checkout that can shadow the installed package.

## 2. Download the official reference case

Windows PowerShell:

```powershell
Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/yermukhamed0777/Hephaistos/v0.3.0/cases/support_arm_reference.json' -OutFile support_arm_reference.json
```

macOS/Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/yermukhamed0777/Hephaistos/v0.3.0/cases/support_arm_reference.json -o support_arm_reference.json
```

The file is the case used by the published release. Its SHA-256 is `2b8d4dde1911bc60dec2467f7b0270e1fc37f6c173b52ce1bdb933229623b733`, which equals the `v0.3.0` Git blob for `cases/support_arm_reference.json`.

## 3. Run the reference selection

```powershell
python -m metron support_arm_reference.json
```

Expected: `status` is `feasible`, the selected material is `SYN-AL-01`, the selected thickness is `4 mm`, the mass is `21.6 g`, tip deflection is about `0.446429 mm`, maximum bending stress is `18.75 MPa`, and the yield safety factor is `8.0`. The command exits `0`.

To save the full JSON report:

- POSIX: `python -m metron support_arm_reference.json > result.json`
- Windows PowerShell: `python -m metron support_arm_reference.json | Out-File -FilePath result.json -Encoding utf8`

> Windows PowerShell note: plain `>` writes UTF-16, and the Markdown report command rejects that file (`'utf-8' codec can't decode byte 0xff`). Use `Out-File -Encoding utf8` or write with `[System.IO.File]::WriteAllText` using a UTF-8 encoder without a BOM. Both were verified: `Out-File -Encoding utf8` produces a report-readable JSON file.

## 4. Run the load envelope

```powershell
python -m metron.envelope support_arm_reference.json
```

Expected CSV (abridged):

```csv
material_id,thickness_mm,mass_g,deflection_limit_n,yield_limit_n,governing_limit_n,governing_constraint,load_reserve_ratio
SYN-AL-01,3.0,16.2,4.725,22.5,4.725,deflection,0.4725
SYN-AL-01,4.0,21.6,11.2,40.0,11.2,deflection,1.12
SYN-AL-01,5.0,27.0,21.875,62.5,21.875,deflection,2.1875
```

The 4 mm row is the reference selection: 21.6 g, 11.2 N deflection-limited load, 40 N yield-limited load, governing 11.2 N, and a 1.12 reserve ratio at 10 N. The envelope command accepts inline teaching properties only. A catalog-backed case exits `2` with an inline-properties error; the published 0.3.0 distribution includes the envelope, while v0.2.0 does not.

## 5. Generate the Markdown report

From the JSON saved in step 3:

```powershell
python -m metron.report_markdown result.json -o report.md
```

macOS/Linux:

```bash
python3 -m metron.report_markdown result.json -o report.md
```

Verified on the reference case: the report is generated and contains the `4 mm` / `21.6 g` selection.

## 6. Use the Python API with the packaged catalog

The installed package ships its material catalog. This example uses the bundled synthetic extrusion case and the packaged catalog, so no repository checkout is needed:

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
    "selected_thickness_mm": result["selection"]["selected"]["thickness_mm_display"],
    "selected_mass_g": result["selection"]["selected"]["mass_g_display"],
}, indent=2))
```

With the bundled case, this selects `SYN-AL-B`, `4 mm`, and `21.6 g`.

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

- **`python` not found / wrong interpreter:** use the virtual environment's `python`, `py -3.12`, or the full path. Verify with `python -m metron --version`.
- **Installed package not found:** confirm the install target and that no repository checkout is shadowing it. Run from a clean directory and check `python -c "import metron; print(metron.__file__)"`.
- **`catalog_required` (exit 2):** the case references a catalog ID and no catalog was supplied, or the envelope command was given a catalog-backed case. Use a catalog with the API/CLI or inline properties.
- **Report command cannot read the JSON:** Windows PowerShell `>` produced UTF-16. Re-save with `Out-File -Encoding utf8` or a UTF-8 no-BOM writer, then run `report_markdown`.
- **`pip check` reports missing requirements:** use a clean virtual environment and avoid mixing system packages.

## Links

- [Hephaistos v0.3.0 GitHub release](https://github.com/yermukhamed0777/Hephaistos/releases/tag/v0.3.0)
- [hephaistos-metron 0.3.0 on PyPI](https://pypi.org/project/hephaistos-metron/0.3.0/)
- [Python API](python-api.md)
- [JSON contract](json-contract.md)
- [Development and build notes](development.md)
- [Physical validation issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5)

## Verification note

This quick start was rehearsed on Windows with Python 3.12.13 in a clean virtual environment. The published wheel installed in about 3.1 s, and the reference selection, envelope, report, API, invalid-input, infeasible-input, and PowerShell checks completed successfully. Those are automated verification times, not an independent human onboarding time. The approximately five-minute onboarding target has not been demonstrated by a participant.
