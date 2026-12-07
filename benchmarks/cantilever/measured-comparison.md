# Cantilever deflection against published measurements

Metron’s predictions were within **0.164 mm** of five measured values for one aluminum cantilever. The measured load–deflection slope was **3.46% higher** than the prediction. This comparison uses readings recorded by the authors of a 2013 lab report. An in-house test of the Hephaistos arm remains pending.

## Specimen and measurement

The report describes a rectangular aluminum beam clamped at one end, with weights applied 200 mm from the clamp. It reports a width of 18.99 mm, a thickness of 3.08 mm, and a modulus of 69 GPa. The modulus is a reported input and was kept fixed throughout the comparison. Metron treats the load and measurement stations as coincident at 200 mm and assumes an ideal clamp. The report lists one dial-indicator reading per load. [Peng, Giammarino, Totaram, and Scelza, *The Deflection of Beams*, §3.4.1 and Tables 7–8](https://study-notes-pdfs.s3.us-west-2.amazonaws.com/24712662.pdf#page=8)

## Comparison

The unloaded indicator read 3.48 mm. Subtracting that baseline gives the displacement due to the added weight. The predicted values use the reported loads and the measured section dimensions in Metron’s Euler–Bernoulli calculation. The residual is measured minus predicted.

| Added load (N) | Indicator reading (mm) | Measured displacement (mm) | Metron prediction (mm) | Residual (mm) |
| ---: | ---: | ---: | ---: | ---: |
| 0.98 | 4.34 | 0.86 | 0.819 | +0.041 |
| 1.96 | 5.14 | 1.66 | 1.638 | +0.022 |
| 2.94 | 6.02 | 2.54 | 2.457 | +0.083 |
| 3.92 | 6.92 | 3.44 | 3.276 | +0.164 |
| 4.90 | 7.69 | 4.21 | 4.096 | +0.114 |

The root-mean-square residual was **0.099 mm**. The measured slope, fitted through the tared origin, was **0.865 mm/N**, compared with **0.836 mm/N** from Metron. The beam moved farther than predicted at every load. Clamp compliance, the exact distance from the clamp to the measurement point, and uncertainty in thickness or modulus could contribute. The published readings cannot distinguish among these effects or establish repeatability. This comparison addresses static elastic deflection on the published specimen. The [FreeCAD benchmark](README.md) uses a different geometry.

Run from the repository root to reproduce the table and draw the labeled plot with the
same script:

```powershell
python benchmarks/cantilever/published_comparison.py
```

It prints the measured, predicted and residual values and writes
[`published-load-deflection.svg`](published-load-deflection.svg) and the PNG version, with
prediction and measured points on one set of axes. matplotlib is needed for the plot only;
the table prints without it. Use `--no-png` to skip the PNG or `--svg`/`--png` to choose
other output paths.

## Physical repeat

**Awaiting equipment.** The recording procedure and the blank three-cycle loading/unloading
table are in [`bench-procedure.md`](bench-procedure.md). It captures stock identification,
measured dimensions, clamp setup, load location, instrument resolution, raw readings and
zero drift, and specifies how to compare slopes and report spread across cycles. If the
stock or dimensions differ from the source, set the load range for that specimen and
recalculate its own prediction. [MIT OpenCourseWare cantilever lab procedure](https://ocw.mit.edu/courses/16-001-unified-engineering-materials-and-structures-fall-2021/mit16_001s_f21_lab02.pdf#page=2)
