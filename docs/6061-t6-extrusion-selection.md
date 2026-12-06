# First traceable selection: 6061-T6 extruded stock

This milestone adds one real, product-form-specific stock record and uses it to make a
selection that can be traced to a datasheet. The calculation contract is unchanged: the
candidate must still pass deflection, pass yield safety and have applicable yield evidence.

## Source table

| Property | Value | Basis | Source |
|---|---:|---|---|
| Elastic modulus | 69 GPa | typical, screening | [VTECH TDS-AL-6061-T6-B221, Rev A (2026-04-07), page 2, section 4](https://vtechadvanced.com/wp-content/uploads/datasheets/TDS-AL-6061-T6-B221_RevA.pdf#page=2) |
| Density | 2700 kg/m³ | typical, screening | [VTECH TDS-AL-6061-T6-B221, Rev A (2026-04-07), page 2, section 4](https://vtechadvanced.com/wp-content/uploads/datasheets/TDS-AL-6061-T6-B221_RevA.pdf#page=2) |
| 0.2% offset yield | **240 MPa minimum** | minimum | [Hydro, *Alloy 6061*, rev. 2019/01 (2/2019), page 2](https://www.hydro.com/Document/Index?id=560718&name=Alloy+6061.pdf#page=2) |

The Hydro table is titled *6061 Extruded Mechanical and Physical Property Limits*. Its
T6/T6511 row for "up thru 0.249 in / up thru 6.30 mm" gives a minimum yield of
35.0 ksi (240 MPa). Footnote 2 states that the wall thickness of the section holding the
tension specimen determines the applicable properties.

The catalog record `AL-6061-T6-EXTRUSION` is deliberately scoped:

- `product_form = "extrusion"` — shapes, rod and bar from Hydro's extrusion datasheet.
  **Rolled plate is not covered.**
- `thickness_interval_mm = "(0, 6.30]"` — thin stock only. Hydro also lists thicker
  extrusions, but this record does not claim them; a thicker stock needs its own evidence.
- `typical_or_minimum = "minimum"` — a guaranteed lower bound, not a typical value.

The PDF inspected on 2026-12-06 had SHA-256
`cc3cc79ef34d7ccd2a69fe5216f726be23d23d0b07e12c2ea1091adbba7fd009`.

## Worked case

Bundled case: [`cases/support_arm_6061_t6_extrusion.json`](../cases/support_arm_6061_t6_extrusion.json).

Geometry and limits are the same as the teaching arm: `L = 100 mm`, `b = 20 mm`,
`F = 10 N`, maximum tip deflection `0.50 mm`, minimum yield safety factor `2.0`.
The case declares `product_form = "extrusion"` and `catalog_id = "AL-6061-T6-EXTRUSION"`.

With `I = b t³ / 12`, `σ = 6 F L / (b t²)`, `δ = 4 F L³ / (E b t³)`,
`m = ρ b t L` and `SF = 240 MPa / σ`:

| t (mm) | I (m⁴) | σ (MPa) | δ (mm) | m (g) | SF | Decision |
|---:|---:|---:|---:|---:|---:|---|
| 3 | 4.500e-11 | 33.3333 | 1.07354 | 16.2 | 7.2 | rejected — too flexible |
| **4** | **1.0666667e-10** | **18.75** | **0.452899** | **21.6** | **12.8** | **selected** |
| 5 | 2.0833333e-10 | 12 | 0.231884 | 27.0 | 20 | feasible, 5.4 g heavier |

At 4 mm the deflection utilisation is `0.452899 / 0.50 = 90.6%`, while the yield
utilisation is `2.0 / 12.8 = 15.6%`. Stiffness governs, but the sourced minimum yield is
still a required gate: without an applicable yield record the candidate is ineligible
even when both nominal checks pass.

```powershell
python -m metron .\cases\support_arm_6061_t6_extrusion.json --catalog .\metron\data\materials_catalog.json
```

Exit code `0`; selected `AL-6061-T6-EXTRUSION` at 4 mm, `mass_kg = 0.0216`.

## Evidence gate checks

| Variation | Result |
|---|---|
| Bundled 10 mm case, generic `AL-6061-T6` record | rejected — its typical yield row has no thickness interval |
| Worked case, `product_form = "plate"` | rejected — catalog yield evidence requires extrusion |
| Worked case, no `product_form` | rejected — form cannot be shown to match |
| Worked case at 10 mm on the extrusion record | rejected — outside `(0, 6.30]` |
| Worked case at 6.30 mm | accepted — interval upper bound is inclusive |

All of these keep `status = "no_feasible_candidate"` (or `feasible` for the bound case) with
the stable `lacks_applicable_evidence` rejection code where evidence is missing. The
machine-readable `governing_source` explains whether the gap is product form or thickness.

## Stiffness evidence: published readings and numerical model, no in-house test

See [`benchmarks/cantilever/measured-comparison.md`](../benchmarks/cantilever/measured-comparison.md)
for five indicator readings **recorded by the authors of a published 2013 lab report** on a
rectangular aluminum cantilever. Metron's predictions are within 0.164 mm of all five; the
measured slope is 3.46% higher than the predicted slope. These are not measurements of the
Hephaistos arm; an in-house bench repeat is still pending. See
[`benchmarks/cantilever/README.md`](../benchmarks/cantilever/README.md) for a FreeCAD/CalculiX
solid-model mesh study of the 4 mm teaching arm, which converges to within about 2% of
Metron's 0.446429 mm. That study is numerical, not physical. None of these checks tests
yield strength.

Before using this record for a real part, confirm the temper, product form, wall thickness
and governing specification against the purchase order or material certificate. The
screening modulus and density are typical values and are not mill-certified minima.
