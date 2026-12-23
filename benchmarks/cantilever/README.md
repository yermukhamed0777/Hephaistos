# 4 mm support-arm benchmark

Open [reference-arm.FCStd](reference-arm.FCStd) in FreeCAD. The arm is a parametric box. Its Length, Width, and Height properties are the 100 mm span, 20 mm width, and 4 mm bending thickness. The CAD document contains the editable geometry. The benchmark script generates the CalculiX mesh, loads, and result files separately using the same dimensions.

## Verification tiers

This folder holds three different kinds of evidence. They answer different questions and are not interchangeable; a `synthetic-*` filename never denotes a published measurement.

| Tier | Evidence | Files | What it validates |
| --- | --- | --- | --- |
| 1 | 3D solid FEM convergence | [reference-arm.FCStd](reference-arm.FCStd), [mesh-study.csv](mesh-study.csv), [run.py](run.py) | Mesh convergence and the size of the 3D-to-1D gap. The converged C3D8I result stays **1.93% stiffer** than Metron's own Euler–Bernoulli tip deflection. Poisson anticlastic curvature and the clamped-root restraint exist in the solid model but not in the 1D beam, so that residual measures the model gap rather than a solver error. |
| 2 | Published physical measurements | [measured-comparison.md](measured-comparison.md) | Agreement with an external lab report: RMSE 0.099 mm and a fitted slope 3.46% above Metron's on one aluminum cantilever. This is the only tier in the folder that contains measured data. |
| 3 | Synthetic workflow demonstration | [synthetic-comparison.md](synthetic-comparison.md) | The comparison machinery itself — baseline subtraction, Euler–Bernoulli prediction, residuals, slope fitting. **The readings are invented**, so nothing in that tier supports a physical claim. |

## Setup

- The x = 0 mm face is fixed in all three translation directions.
- A total load of 10 N points along −z and is distributed uniformly over the x = 100 mm end face. Tip displacement is sampled at the center of that face.
- The model uses linear isotropic elasticity with the teaching modulus of 70 GPa and an assumed Poisson ratio of 0.33. Self-weight is omitted to match the [Metron reference case](../../cases/support_arm_reference.json).
- The mesh uses structured C3D8I solid elements. Each refinement doubles the element count along each axis. See [CalculiX manual, section 6.2.3](https://www.dhondt.de/ccx_2.21.pdf#page=96).

## Observed results

FreeCAD 1.1.4 and CalculiX 2.22 on Windows. Positive values below give the magnitude of downward movement. Metron gives **0.446429 mm**.

| Elements along length × width × thickness | Elements | Tip deflection (mm) | Difference from Metron |
| --- | ---: | ---: | ---: |
| 20 × 4 × 2 | 160 | 0.434329 | −2.71% |
| 40 × 8 × 4 | 1,280 | 0.436635 | −2.19% |
| 80 × 16 × 8 | 10,240 | 0.437814 | −1.93% |

The last refinement changes the predicted displacement by 0.27%. The summed vertical support reaction is 10 N in each run. The remaining −1.93% gap to Metron is a known difference between the two theories: a 3D solid carries Poisson anticlastic curvature across its width and a clamped root restrains that curvature, both of which stiffen the arm relative to a 1D Euler–Bernoulli beam. Tightening the mesh therefore converges to the 3D answer, not to Metron's. This is a numerical model comparison, not a bench measurement. It checks tip displacement and force balance for an idealized arm. It does not check peak stress, yield, or a physical clamp, and it uses a different geometry from the [synthetic load–deflection comparison](synthetic-comparison.md). For deflection against published lab measurements, see [measured-comparison.md](measured-comparison.md). The [CSV](mesh-study.csv) records the numerical results.

## Reproduce

Run from the repository root and pick a new output directory for each run. Change the executable paths if FreeCAD is installed elsewhere.

```powershell
$freecadBin = 'C:\Program Files\FreeCAD 1.1\bin'
& "$freecadBin\python.exe" -B benchmarks/cantilever/run.py `
  --ccx "$freecadBin\ccx.exe" .verify/cantilever-rerun
python -m metron cases/support_arm_reference.json
```

The output includes the CAD document and a folder per mesh with `arm.inp`, `arm.dat`, `arm.frd`, and `solver.log`. The `.frd` stores displacement and stress fields for viewing in a CalculiX-compatible postprocessor.
