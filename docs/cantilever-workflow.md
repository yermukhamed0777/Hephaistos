# One cantilever workflow, end to end

This is the entry point for the complete Metron cantilever example: from engineering
requirements and material evidence, through a selection decision, CAD and simulation,
to a synthetic comparison workflow and a bench repeat that is ready to run.

Every stage below states its specimen, inputs and evidence source. The 4 mm teaching arm
and the synthetic comparison specimen are **different specimens** and are never compared
to each other directly.

## Stage 0: the requirement

A straight rectangular cantilever, length `L = 100 mm`, width `b = 20 mm`, tip load
`F = 10 N`, maximum tip deflection `0.50 mm`, minimum yield safety factor `2.0`. Stock is
available in 3, 4 and 5 mm. This is [`cases/support_arm_reference.json`](../cases/support_arm_reference.json).

The closed-form model is Euler–Bernoulli bending:

```text
I  = b t^3 / 12          sigma = 6 F L / (b t^2)
delta = F L^3 / (3 E I)  m = rho b t L          SF = S_y / sigma
```

## Stage 1: selection with synthetic teaching properties

```powershell
python -m metron .\cases\support_arm_reference.json
```

Expected: exit code `0`, `status = "feasible"`, selected `SYN-AL-01` at **4 mm, 21.6 g**
(`tip_deflection_mm_display = 0.446429`). The 3 mm option passes strength but deflects
1.0582 mm, over the limit; the 5 mm option passes both but weighs 27.0 g.

## Stage 2: selection with catalog evidence

All catalog records are synthetic. No value describes a real alloy, product or manufacturer.
The catalog record `SYN-AL-B` supplies a **220 MPa minimum** 0.2% offset yield for an
invented extrusion-like stock in `(0, 6.30]` mm.

```powershell
python -m metron .\cases\support_arm_synthetic_extrusion.json --catalog .\metron\data\materials_catalog.json
```

Expected: exit code `0`, selected at **4 mm, 21.6 g**, `yield_safety_factor = 11.7333`,
`uses_typical = false`, and a reference note citing the synthetic source. The detailed
arithmetic is in [`synthetic-extrusion-selection.md`](synthetic-extrusion-selection.md).

Now run the 10 mm example whose catalog record has **no** thickness interval:

```powershell
python -m metron .\cases\support_arm_withheld_10mm.json --catalog .\metron\data\materials_catalog.json
```

Expected: exit code `1`, `status = "no_feasible_candidate"`, rejection
`lacks_applicable_evidence`. The nominal calculation still prints: deflection
**0.0285714 mm**, mass 54 g, nominal safety factor 66.6667. The nominal numbers are not a
selection, because no yield record applies at 10 mm.

A second catalog-backed decision covers sheet-like stock instead of extrusion:

```powershell
python -m metron .\cases\support_arm_synthetic_sheet.json --catalog .\metron\data\materials_catalog.json
```

Expected: exit code `0`, selected 4.7625 mm at **25.527 g**; the 2.54 mm and 3.175 mm options
fail deflection and the 6.35 mm option is outside every documented thickness band, so it is
rejected despite passing both nominal checks. Declaring a different product form rejects
every candidate. Details are in [`docs/verification.md`](verification.md).

## Stage 3: CAD geometry

[`benchmarks/cantilever/reference-arm.FCStd`](../benchmarks/cantilever/reference-arm.FCStd)
is the editable FreeCAD model of the 4 mm teaching arm: a parametric box with Length
100 mm, Width 20 mm and Height 4 mm. Open it in FreeCAD, or regenerate it with the solver
script below.

**Extra tools required:** FreeCAD 1.1 (or later) with its bundled Python. No CAD tool is
needed for stages 0–2.

## Stage 4: finite-element simulation

The mesh study uses the same 4 mm × 20 mm × 100 mm arm, a fixed root face, a uniform 10 N
load on the tip face, `E = 70 GPa` and `nu = 0.33`.

```powershell
$freecadBin = 'C:\Program Files\FreeCAD 1.1\bin'
& "$freecadBin\python.exe" -B benchmarks/cantilever/run.py `
  --ccx "$freecadBin\ccx.exe" .verify/cantilever-rerun
```

**Extra tools required:** FreeCAD and CalculiX (`ccx.exe`). The rerun on 2026-12-07
reproduced the recorded study exactly:

| Mesh (length × width × thickness) | Elements | Tip deflection (mm) | Reaction (N) | Difference from Metron 0.446429 mm |
| --- | ---: | ---: | ---: | ---: |
| 20 × 4 × 2 | 160 | 0.4343294 | 10.0 | −2.71% |
| 40 × 8 × 4 | 1,280 | 0.4366351 | 10.0 | −2.19% |
| 80 × 16 × 8 | 10,240 | 0.4378135 | 10.0 | −1.93% |

The model is stiffer than the beam solution and converges upward with refinement. This is a
numerical check of an idealized arm, not a bench measurement; it does not include the
clamp, and it does not test yield. Details: [`benchmarks/cantilever/README.md`](../benchmarks/cantilever/README.md).

## Stage 5: synthetic comparison workflow

A separate, invented specimen demonstrates the comparison workflow: a 20.0 mm × 3.0 mm beam
with a 200 mm span and `E = 70 GPa`. The unloaded indicator reading is **2.50 mm**, so each
displacement is `reading - 2.50 mm`; the baseline is subtracted, never ignored. The readings
are constructed from the prediction plus chosen residuals, so this is not a measurement.

```powershell
python benchmarks/cantilever/synthetic_comparison.py
```

Expected table (all values invented):

| Load (N) | Measured (mm) | Metron prediction (mm) | Residual (mm) |
| ---: | ---: | ---: | ---: |
| 1.0 | 0.87 | 0.847 | +0.023 |
| 2.0 | 1.68 | 1.693 | −0.013 |
| 3.0 | 2.57 | 2.540 | +0.030 |
| 4.0 | 3.40 | 3.386 | +0.014 |
| 5.0 | 4.27 | 4.233 | +0.037 |

RMSE 0.0254 mm; measured slope 0.85255 mm/N versus predicted 0.84656 mm/N, **+0.707%**. The
plot [`synthetic-load-deflection.svg`](../benchmarks/cantilever/synthetic-load-deflection.svg)
shows prediction and measured points on the same axes and is labelled synthetic. The
comparison demonstrates the workflow; it does not test yield and says nothing about the
4 mm arm. matplotlib is needed only for the plot; the table prints without it.

## Stage 6: the in-house bench repeat

The side-by-side status of this synthetic workflow and the missing real curve is
in [`docs/portfolio/real-vs-synthetic.md`](../docs/portfolio/real-vs-synthetic.md).
Cited screening charts for 6061-T6, 5052-H32 and ASTM A36 are in
[`docs/portfolio/selection-charts.md`](../docs/portfolio/selection-charts.md).
Those charts are not a catalog selection and not a bench result.

**Awaiting equipment.** The procedure and blank three-cycle recording table are in
[`benchmarks/cantilever/bench-procedure.md`](../benchmarks/cantilever/bench-procedure.md).
It records stock identity, measured dimensions, clamp setup, load location, instrument
resolution, raw loading and unloading readings for three cycles, zero drift, hysteresis
and cycle spread. No Hephaistos specimen has been measured yet, so there is no
repeatability result to report.

## What each stage establishes

| Stage | Establishes | Does not establish |
| --- | --- | --- |
| 1–2 selection | The decision follows from the inputs under the stated evidence rules | Real material properties or a design-code check |
| 3–4 CAD/FEA | The solid model matches the beam solution within ~2% for an ideal clamp | Physical clamp behavior, yield, or peak stress |
| 5 synthetic comparison | The comparison workflow runs end to end on invented data | Any real beam, repeatability, or yield |
| 6 bench repeat | (pending) | — |
