# One cantilever workflow, end to end

This is the entry point for the complete Metron cantilever example: from engineering
requirements and material evidence, through a selection decision, CAD and simulation,
to a comparison with published measurements and a bench repeat that is ready to run.

Every stage below states its specimen, inputs and evidence source. The 4 mm teaching arm
and the published cantilever are **different specimens** and are never compared to each
other directly.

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

## Stage 2: selection with traceable material evidence

The catalog holds a 6061-T6 extrusion record: Hydro's datasheet gives a **240 MPa minimum**
0.2% offset yield for T6/T6511 extrusions up to 6.30 mm wall thickness, scoped to product
form `extrusion`. Modulus and density are typical VTECH screening values.

```powershell
python -m metron .\cases\support_arm_6061_t6_extrusion.json --catalog .\metron\data\materials_catalog.json
```

Expected: exit code `0`, selected at **4 mm, 21.6 g**, `yield_safety_factor = 12.8`,
`uses_typical = false`, and a reference note citing Hydro. The detailed arithmetic is in
[`6061-t6-extrusion-selection.md`](6061-t6-extrusion-selection.md).

Now run the same 10 mm example whose catalog evidence does **not** establish yield at that
thickness:

```powershell
python -m metron .\cases\support_arm_6061_t6_10mm.json --catalog .\metron\data\materials_catalog.json
```

Expected: exit code `1`, `status = "no_feasible_candidate"`, rejection
`lacks_applicable_evidence`. The nominal calculation still prints: deflection
**0.0289855 mm**, mass 54 g, nominal safety factor 92. The nominal numbers are not a
selection, because no yield record applies at 10 mm.

A second evidence-backed stock decision covers sheet instead of extrusion, using
Hulamin's banded 5052-H32 minimum yield for rolled products:

```powershell
python -m metron .\cases\support_arm_5052_h32_sheet.json --catalog .\metron\data\materials_catalog.json
```

Expected: exit code `0`, selected 0.1875 in (4.7625 mm) at **25.53 g**; the 0.100 in and
0.125 in options fail deflection and the 0.250 in option is outside every documented
thickness band, so it is rejected despite passing both nominal checks. Declaring a
different product form rejects every candidate. Source details are in
[`docs/verification.md`](verification.md).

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

## Stage 5: comparison with published measurements

A different specimen: a 3.08 mm × 18.99 mm aluminum beam with a 200 mm span, `E = 69 GPa`,
tested by the authors of a 2013 lab report. The unloaded indicator read **3.48 mm**, so each
measured displacement is `reading - 3.48 mm`; the baseline is subtracted, never ignored.

```powershell
python benchmarks/cantilever/published_comparison.py
```

Expected table (measured = published readings, tared):

| Load (N) | Measured (mm) | Metron prediction (mm) | Residual (mm) |
| ---: | ---: | ---: | ---: |
| 0.98 | 0.86 | 0.819 | +0.041 |
| 1.96 | 1.66 | 1.638 | +0.022 |
| 2.94 | 2.54 | 2.457 | +0.083 |
| 3.92 | 3.44 | 3.276 | +0.164 |
| 4.90 | 4.21 | 4.096 | +0.114 |

RMSE 0.099 mm; measured slope 0.865 mm/N versus predicted 0.836 mm/N, **+3.46%**. The plot
[`published-load-deflection.svg`](../benchmarks/cantilever/published-load-deflection.svg)
shows prediction and measured points on the same axes. The comparison checks stiffness on
the published specimen; it does not test yield and says nothing about the 4 mm arm.
matplotlib is needed only for the plot; the table prints without it.

## Stage 6: the in-house bench repeat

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
| 5 published comparison | The beam model tracks one published specimen within 0.164 mm | Repeatability, the Hephaistos arm, or yield |
| 6 bench repeat | (pending) | — |
