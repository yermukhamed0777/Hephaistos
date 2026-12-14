# Robocon pilot participant guide for Metron v0.2.0

Set aside 30–45 minutes to turn a real design question into a Metron case and
explain the result. Try the guide independently and record where you need help.

Use a real, **non-safety-critical** small support arm or mount you are already
considering, such as a sensor mount or cable-guide bracket. Treat the result
as preliminary screening.

## 1. Install Metron and run the warm-up

Start a timer before setup. Follow the
[PyPI quickstart](../../README.md#quickstart-from-pypi) in an empty
pilot folder. The quickstart installs `hephaistos-metron==0.2.0`, downloads
the matching synthetic case and creates `report.md`. Record the time to your
first report and any help needed. Rename `report.md` to `warmup.md` before running
your own case. This pilot uses the deterministic solver. UQ is optional.

The reference case should select **4 mm** stock at **21.6 g**. The reference
properties and bundled catalog are synthetic teaching data.

## 2. Fill in your real part

Use the blank [intake form](intake-form.md). Record the part's purpose, a sketch, unsupported
span, width, available stock thicknesses, load magnitude and location, deflection limit,
required yield safety factor, material, and **where each property came from**.

Use documented properties for the actual stock (grade, product form and thickness). Do **not**
use the bundled synthetic catalog's numbers for a real decision. If a required input or a
yield source is missing, leave it blank, run the case if you can, and record the blocker or
evidence rejection as a finding — that is useful pilot data.

## 3. Write the case JSON

Use the field names shown below. Replace every zero, empty string, and empty
array with the documented values for your part. If you cannot fill a field,
record what is missing in the intake form.

```json
{
  "schema_version": "1.0",
  "case_id": "my-sensor-mount",
  "title": "Sensor mount: stock-thickness check",
  "description": "Idealized as a rectangular cantilever; real clamp is more compliant.",
  "beam": {
    "length_mm": 0,
    "width_mm": 0,
    "tip_force_n": 0
  },
  "constraints": {
    "max_tip_deflection_mm": 0,
    "min_yield_safety_factor": 0
  },
  "stock_thicknesses_mm": [],
  "materials": [
    {
      "id": "REAL-STOCK-01",
      "name": "",
      "provenance": "",
      "elastic_modulus_gpa": 0,
      "density_kg_m3": 0,
      "yield_strength_mpa": 0
    }
  ]
}
```

`provenance` is mandatory: put the datasheet identity, URL and page/table/row there. If your
material references a catalog record with `catalog_id`, you must supply that catalog with
`--catalog`; a catalog-backed case without it returns `catalog_required`.

## 4. Run your case and make a report

Save your case as `my_case.json` in the pilot folder. Keep the same virtual
environment from the quickstart.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m metron .\my_case.json | Out-File -Encoding utf8 .\result.json
.\.venv\Scripts\python.exe -m metron.report_markdown .\result.json -o .\report.md
```

**Linux and macOS**

```bash
./.venv/bin/python -m metron my_case.json > result.json
./.venv/bin/python -m metron.report_markdown result.json -o report.md
```

Add `--catalog my_catalog.json` to the solver command before the pipe or
redirection if your case uses a catalog. Solver exit code `0` is a feasible
selection. Exit code `1` is a valid `no_feasible_candidate` result. The report
command can also render an invalid-input result. If the solver exits with
code `2`, read the errors in the report and record any blocker.

FreeCAD is optional for this exercise. See the [CAD export guide](../cad-export.md)
if you also want to export a feasible candidate.

## 5. Hand back

1. The filled case JSON.
2. The generated `report.md`.
3. The catalog JSON you used with `--catalog` — **inline-only cases need no catalog handback**.
4. The selected thickness and mass, **or** the rejection reason if nothing qualified.
5. A few sentences on which **numerical** constraint governed (tip deflection or yield safety
   factor) and, separately, whether missing applicable yield evidence made the candidate
   ineligible (`lacks_applicable_evidence`); include what supported the yield check
   (`provenance` / catalog source). If `invalid_input` prevented a numerical result, say so
   and include the error codes.

If a blocker prevented a report, send the command and exact error you saw.
Complete the [feedback form](feedback-form.md) and share it within the team.

## Does the part fit the model?

Metron models a straight, slender rectangular cantilever with an ideal clamp, a static
transverse point load at the free end, small deflections, and a homogeneous, isotropic,
linear-elastic material. Flag it as a finding if your part has any of: a tapered or non-solid
cross-section, holes or gussets, a load away from the free end, a distributed or impact load,
fatigue or cyclic loading, a compliant/bolted clamp, large deflection, anisotropic or
non-linear material, or significant self-weight. Use an explicitly documented idealization
or stop and record the mismatch — do not silently treat a poor fit as a valid result.
