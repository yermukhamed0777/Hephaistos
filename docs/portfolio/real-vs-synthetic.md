# Real versus synthetic cantilever comparison

This note is the side-by-side report for the README. It compares what the
repository can show today with what a real bench comparison would require.

![Synthetic comparison beside the missing real bench curve](real-vs-synthetic.svg)

## Side-by-side status

| Item | Synthetic workflow (in the repository) | Real / in-house measurement |
| --- | --- | --- |
| Specimen | Invented 20.0 mm × 3.0 mm beam, 200 mm span, E = 70 GPa | None identified or measured |
| Readings | Five invented dial readings, constructed from the prediction plus chosen residuals | **Not in the repository** |
| Baseline | Invented unloaded reading 2.50 mm, subtracted before comparison | No raw zeros |
| Plot | Left panel, and [`synthetic-load-deflection.svg`](../../benchmarks/cantilever/synthetic-load-deflection.svg) | **No real curve is plotted** |
| Purpose | Exercise tare, prediction, residual and slope calculations | Physical stiffness check under [issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5) |
| Status | Workflow demonstration only | Awaiting equipment; [`bench-procedure.md`](../../benchmarks/cantilever/bench-procedure.md) is still blank |

A real-versus-synthetic numerical comparison **cannot be made honestly** from
the current tree. There is no committed `bench-readings.csv`, no filled
three-cycle table, and no in-house slope, residual or RMSE. Drawing a second
"measured" curve would invent data.

## What the synthetic panel shows

The left panel repeats the invented comparison in
[`synthetic-comparison.md`](../../benchmarks/cantilever/synthetic-comparison.md).
The readings 3.37, 4.18, 5.07, 5.90 and 6.77 mm at 1–5 N were built as
`2.50 mm + prediction + chosen residual`, then rounded. After tare:

| Load (N) | Synthetic displacement (mm) | Metron prediction (mm) | Residual (mm) |
| ---: | ---: | ---: | ---: |
| 1.0 | 0.87 | 0.847 | +0.023 |
| 2.0 | 1.68 | 1.693 | −0.013 |
| 3.0 | 2.57 | 2.540 | +0.030 |
| 4.0 | 3.40 | 3.386 | +0.014 |
| 5.0 | 4.27 | 4.233 | +0.037 |

RMSE 0.0254 mm; invented slope 0.85255 mm/N versus predicted 0.84656 mm/N.
Because the readings were constructed from the prediction, those metrics show
that the comparison script runs. They are not evidence about clamp compliance,
repeatability, or any real beam.

The synthetic specimen is also a **different geometry** from the 4 mm teaching
arm used in the selection charts. The two figures must not be overlaid as if
they were one test.

## What is missing on the real side

Issue #5 asks for raw three-cycle load and unload readings, zero drift,
hysteresis, cycle spread, and per-cycle slopes compared with Metron. None of
that data is in the repository. The procedure file still says that no
Hephaistos specimen has been measured.

On 2026-12-09, commit `1d99778` replaced earlier published comparison files
with the synthetic workflow. Those historical files are not restored here.
Current contribution rules keep bundled readings synthetic until a real repeat
exists, and they say that a numerical check is not physical validation.

Until the bench repeat is recorded, the only honest real-side entry is the
empty panel: **no real curve**.
