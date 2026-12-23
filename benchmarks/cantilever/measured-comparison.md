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

## Tolerance

The source report states no acceptance band, so the one used here is written down rather than implied: the prediction counts as consistent with these readings when the RMSE is at or below **0.10 mm** and the fitted slope is within **±5%** of the measured slope. The observed RMSE of 0.099 mm and slope difference of +3.46% fall inside that band, with the slope close to its edge. The band is sized for the 0.01 mm dial resolution, a single reading per load, the tared baseline, and the unquantified clamp compliance described above. It is a working criterion for this page, not a figure taken from the source.

Run from the repository root to reproduce the comparison using the existing Metron calculation.

```python
from math import sqrt

from metron.beam import tip_deflection

loads_n = (0.98, 1.96, 2.94, 3.92, 4.90)
indicator_mm = (4.34, 5.14, 6.02, 6.92, 7.69)
measured_mm = [reading - 3.48 for reading in indicator_mm]
predicted_mm = [
    1000 * tip_deflection(load, 0.200, 0.01899, 0.00308, 69e9)
    for load in loads_n
]
residuals_mm = [actual - predicted for actual, predicted in zip(measured_mm, predicted_mm)]
for load, actual, predicted, residual in zip(loads_n, measured_mm, predicted_mm, residuals_mm):
    print(f"{load:.2f} N  {actual:.2f} mm  {predicted:.3f} mm  {residual:+.3f} mm")

rmse_mm = sqrt(sum(residual**2 for residual in residuals_mm) / len(residuals_mm))
measured_slope = sum(load * actual for load, actual in zip(loads_n, measured_mm)) / sum(
    load**2 for load in loads_n
)
predicted_slope = predicted_mm[-1] / loads_n[-1]
print(f"RMSE {rmse_mm:.3f} mm, measured slope {measured_slope:.3f} mm/N, "
      f"predicted slope {predicted_slope:.3f} mm/N, "
      f"difference {(measured_slope / predicted_slope - 1):+.2%}")
```

## Physical repeat

When a campus lab or makerspace has the equipment, identify the stock and measure thickness and width at several points. Record the clamp, the load station measured from the clamp face, and the indicator’s resolution. Calculate the prediction before loading. With the empty hanger in place, record the baseline, load in five increments up to roughly 4.9 N for the source geometry, and unload in reverse order. Log the raw indicator reading at each step, including the return to zero. Do three cycles without moving the clamp. Report the spread, any zero drift or loading–unloading difference, and the comparison of slopes. If the stock or dimensions differ from the source, set the load range for that specimen and recalculate its own prediction. [MIT OpenCourseWare cantilever lab procedure](https://ocw.mit.edu/courses/16-001-unified-engineering-materials-and-structures-fall-2021/mit16_001s_f21_lab02.pdf#page=2)
