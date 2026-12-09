# Synthetic cantilever comparison (workflow demonstration)

**All data on this page is invented.** It is not a measurement of any real beam, material or
product. The page demonstrates the comparison workflow: subtract the unloaded baseline,
predict with Euler-Bernoulli, then report residuals and slopes.

## Specimen and data

An invented rectangular beam, clamped at one end, loaded 200 mm from the clamp. Width
20.0 mm, thickness 3.0 mm, modulus 70 GPa. The unloaded indicator reading is 2.50 mm and is
subtracted from every reading before comparison.

The five dial readings (3.37, 4.18, 5.07, 5.90 and 6.77 mm at 1–5 N) were constructed as
`2.50 mm + prediction + chosen residual`, rounded to 0.01 mm. They are not independent
measurements, and the residuals below are not evidence about any real beam.

## Comparison

The residual is measured minus predicted. Predictions use the invented dimensions in
Metron's Euler–Bernoulli calculation.

| Load (N) | Indicator reading (mm) | Measured displacement (mm) | Metron prediction (mm) | Residual (mm) |
| ---: | ---: | ---: | ---: | ---: |
| 1.0 | 3.37 | 0.87 | 0.847 | +0.023 |
| 2.0 | 4.18 | 1.68 | 1.693 | −0.013 |
| 3.0 | 5.07 | 2.57 | 2.540 | +0.030 |
| 4.0 | 5.90 | 3.40 | 3.386 | +0.014 |
| 5.0 | 6.77 | 4.27 | 4.233 | +0.037 |

The root-mean-square residual is **0.0254 mm** (largest 0.0372 mm). The measured slope,
fitted through the tared origin, is **0.85255 mm/N** versus **0.84656 mm/N** from Metron,
**+0.707%**. Because the readings were built from the prediction, these metrics only show
that the workflow runs; they say nothing about clamp compliance or material behavior.

## Reproduce

```powershell
python benchmarks/cantilever/synthetic_comparison.py
```

The script prints the table and draws
[`synthetic-load-deflection.svg`](synthetic-load-deflection.svg) and the PNG version, with
prediction and measured points on one set of axes and the data labeled synthetic.
matplotlib is needed for the plot only; the table prints without it. The script also does
the baseline subtraction and slope fit shown above.

## Physical repeat

**Awaiting equipment.** The recording procedure and the blank three-cycle loading/unloading
table are in [`bench-procedure.md`](bench-procedure.md). The separate FreeCAD/CalculiX mesh
study in [`README.md`](README.md) is a simulation, not a measurement.
