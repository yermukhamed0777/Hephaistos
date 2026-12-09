# Bench procedure: cantilever stiffness repeat (awaiting equipment)

**Status: awaiting equipment and readings. No in-house measurement exists yet.**
Fill the table below only with values you actually measure. Leave cells blank otherwise.

The goal is to compare Metron's predicted tip stiffness with a physical rectangular
cantilever, and to see clamp slip or indicator drift in the raw data, not just in an
averaged slope. This checks **stiffness only**; it says nothing about yield strength.

## 1. Record the setup before loading

| Item | Record |
|---|---|
| Date / operator / location | |
| Stock identification (alloy, temper, product form, catalog ID if known) | |
| Mill certificate or purchase specification, if available | |
| Nominal thickness t (mm) | |
| Nominal width b (mm) | |
| Free length / load station L (mm), measured from the clamp face | |
| Indicator station (mm from clamp face), if different from the load station | |
| Indicator type and resolution (mm) | |
| Clamp type and how far the specimen is inserted | |
| Masses used and their tolerance | |
| Photograph of the setup | |

Measure width and thickness at five stations along the free length. The prediction uses
the mean; keep every reading.

| Station | 1 | 2 | 3 | 4 | 5 | Mean | Spread max-min |
|---|---:|---:|---:|---:|---:|---:|---:|
| Width b (mm) | | | | | | | |
| Thickness t (mm) | | | | | | | |

**Write the Metron prediction down before loading** so it cannot be tuned to the readings:

```python
from metron.beam import tip_deflection
# Use the measured mean b, t and L and the stock modulus.
print(4 * load_n * L_m**3 / (E_pa * b_m * t_m**3))   # metres
```

## 2. Raw readings (three cycles, clamp not moved)

With the empty hanger in place, read zero. Load in five increments, then unload in reverse
order. Record the raw indicator reading at every step, including the return to zero. Do not
tare or average while collecting. Use the same load set for every cycle.

| Cycle | Direction | Step | Applied load (N) | Raw indicator (mm) | Time | Notes |
|---:|---|---:|---:|---:|---|---|
| 1 | zero | 0 | 0 | | | baseline |
| 1 | load | 1 | | | | |
| 1 | load | 2 | | | | |
| 1 | load | 3 | | | | |
| 1 | load | 4 | | | | |
| 1 | load | 5 | | | | |
| 1 | unload | 5 | | | | |
| 1 | unload | 4 | | | | |
| 1 | unload | 3 | | | | |
| 1 | unload | 2 | | | | |
| 1 | unload | 1 | | | | |
| 1 | zero | 0 | | | after unload |
| 2 | zero | 0 | 0 | | | baseline |
| 2 | load | 1–5 | | | | repeat all five |
| 2 | unload | 5–1 | | | | repeat all five |
| 2 | zero | 0 | | | after unload |
| 3 | zero | 0 | 0 | | | baseline |
| 3 | load | 1–5 | | | | repeat all five |
| 3 | unload | 5–1 | | | | repeat all five |
| 3 | zero | 0 | | | after unload |

## 3. Analysis to report

Per cycle, tared by that cycle's own zero:

1. **Zero drift:** return-to-zero minus baseline, for each cycle, plus the trend across cycles.
2. **Hysteresis:** unloading minus loading reading at each matching load, per cycle. A
   consistent offset points to slip or drift rather than stiffness.
3. **Cycle spread:** readings at each load across the three cycles, and the spread of the
   fitted slopes.
4. **Slip checks:** sudden jumps, a growing offset at the same load across cycles, or a
   non-return to zero. If any appears, re-clamp and repeat; do not average it away.
5. **Slope comparison:** fit loading and unloading separately through the tared origin.
   Report each cycle's slope against Metron's predicted slope, with residuals
   (measured minus predicted) and RMSE. Do not report only one averaged slope.

| Cycle | Loading slope (mm/N) | Unloading slope (mm/N) | Metron slope (mm/N) | Loading diff | Unloading diff | Zero drift (mm) |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |
| Spread (max-min) | | | | | | |

Once filled, save the raw table as `bench-readings.csv` in this directory and update
[`synthetic-comparison.md`](synthetic-comparison.md) with the in-house result.
[Issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5) tracks the repeat.

Reference procedure: [MIT OpenCourseWare cantilever lab](https://ocw.mit.edu/courses/16-001-unified-engineering-materials-and-structures-fall-2021/mit16_001s_f21_lab02.pdf#page=2).
