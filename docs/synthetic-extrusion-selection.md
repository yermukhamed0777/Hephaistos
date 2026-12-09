# Worked selection: synthetic extrusion-like stock

**Every material value here is invented.** No record describes a real alloy, product or
manufacturer. The example shows the workflow: a catalog-backed candidate is selected only
when one yield record applies to its product form and thickness, and is withheld otherwise.

## Catalog record

`SYN-AL-B` in [`metron/data/materials_catalog.json`](../metron/data/materials_catalog.json):

| Property | Value | Basis | Source |
|---|---:|---|---|
| Elastic modulus | 70 GPa | typical | Hephaistos synthetic teaching fixture set |
| Density | 2700 kg/m³ | typical | same |
| 0.2% offset yield | **220 MPa minimum** | minimum, `(0, 6.30]` mm, product form `extrusion` | same |

The record is deliberately scoped:

- `product_form = "extrusion"`: a case must declare the same form, otherwise the candidate
  is ineligible.
- `thickness_interval_mm = "(0, 6.30]"`: thicker stock needs its own evidence.
- `typical_or_minimum = "minimum"`: a lower bound, not a typical value.

## Worked case

Bundled case:
[`cases/support_arm_synthetic_extrusion.json`](../cases/support_arm_synthetic_extrusion.json).
`L = 100 mm`, `b = 20 mm`, `F = 10 N`, maximum tip deflection `0.50 mm`, minimum yield
safety factor `2.0`, stock 3, 4 and 5 mm, `E = 70 GPa`, `rho = 2700 kg/m³`.

With `I = b t^3 / 12`, `sigma = 6 F L / (b t^2)`, `delta = 4 F L^3 / (E b t^3)`,
`m = rho b t L` and `SF = 220 MPa / sigma`:

| t (mm) | I (m⁴) | σ (MPa) | δ (mm) | m (g) | SF | Decision |
|---:|---:|---:|---:|---:|---:|---|
| 3 | 4.500e-11 | 33.3333 | 1.07354 | 16.2 | 6.6 | rejected, too flexible |
| **4** | **1.0666667e-10** | **18.75** | **0.446429** | **21.6** | **11.7333** | **selected** |
| 5 | 2.0833333e-10 | 12 | 0.231884 | 27.0 | 18.3333 | feasible, 5.4 g heavier |

At 4 mm, deflection uses `0.446429 / 0.50 = 89.3%` of its limit while yield uses
`2.0 / 11.7333 = 17.0%` of its minimum, so stiffness governs. The yield evidence still
gates eligibility: without an applicable record the candidate would be rejected even
though both nominal checks pass.

## Evidence gate

The withheld case
[`support_arm_withheld_10mm.json`](../cases/support_arm_withheld_10mm.json) uses `SYN-AL-A`,
whose yield record has no documented thickness interval. At 10 mm the nominal
calculation passes (deflection 0.0289855 mm, safety factor 100) but the candidate is
rejected with `lacks_applicable_evidence` and nothing is selected. Declaring a different
`product_form` than the record's also rejects the candidate.

## Reproduce

```powershell
python -m metron .\cases\support_arm_synthetic_extrusion.json --catalog .\metron\data\materials_catalog.json
python -m metron .\cases\support_arm_withheld_10mm.json --catalog .\metron\data\materials_catalog.json
```

The first exits 0 with the 4 mm selection; the second exits 1 with no selection.
