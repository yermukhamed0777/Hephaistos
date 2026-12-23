# Metron report: support-arm-synthetic-extrusion

**Synthetic teaching case: extrusion-like stock selection**

The 100 mm x 20 mm arm carries a 10 N tip load with a 0.50 mm deflection limit and a minimum yield safety factor of 2.0. The synthetic catalog record supplies a minimum yield of 220 MPa for an invented extrusion-like stock in (0, 6.30] mm. Not a real alloy, product or manufacturer.

| Field | Value |
|---|---|
| Status | `feasible` |
| Tool | metron 0.4.0 |
| Result schema | 1.0 |
| Case | `support-arm-synthetic-extrusion` |

## Inputs and units

| Input | Value |
|---|---|
| Beam length L | 100 mm |
| Beam width b | 20 mm |
| Tip force F | 10 N |
| Stock thicknesses | 3 mm, 4 mm, 5 mm |

### Design limits

| Limit | Value |
|---|---|
| Maximum tip deflection | 0.5 mm |
| Minimum yield safety factor | 2 |

### Case-file units

`length_mm`: millimetre · `width_mm`: millimetre · `tip_force_n`: newton · `max_tip_deflection_mm`: millimetre · `min_yield_safety_factor`: dimensionless · `stock_thicknesses_mm`: millimetre · `elastic_modulus_gpa`: gigapascal · `density_kg_m3`: kilogram per cubic metre · `yield_strength_mpa`: megapascal

Lengths are shown in mm and stresses in MPa for presentation, matching the envelope's `*_display` convention. The raw JSON keeps SI values; `*_display` strings are never used for a decision.

## Assumptions

- **model**: Euler-Bernoulli beam theory: a straight, slender, homogeneous, isotropic, linearly elastic beam with an ideal clamp, loaded by a single static transverse point load at its free end. Small deflections; no shear deformation, self-weight, stress concentration, buckling, fatigue or plastic redistribution.
- **bending_orientation**: The beam axis is x, from the clamp at x=0 to the free end at x=L. Thickness t is the cross-section dimension parallel to the applied load (the bending direction). Width b is perpendicular to the load.
- **load_convention**: A positive tip_force_n acts downward at the free end and is transverse to the beam axis. Tip deflection is the downward magnitude. Maximum nominal bending stress is reported at the fixed end, at the outer fibres y = +/- t/2.
- **constraint_rule**: A candidate is feasible only when tip deflection <= the maximum deflection limit AND yield safety factor >= the minimum safety factor. Equality at either boundary passes.
- **mass_definition**: Mass is the prismatic structural beam only: m = density * b * t * L. Clamp hardware, fasteners, finish and non-structural material are excluded.
- **selection_rule**: Lowest mass_kg. Exact ties are resolved by material_id in ascending Unicode code-point order, then thickness_m in ascending order.
- **numerical_precision**: All checks and the selection use unrounded IEEE-754 binary64 values. Fields ending in _display are six-significant-digit strings for human display only and are never used for a decision.
- **diagnostics**: Each candidate carries a diagnostics block that describes where the closed-form model is still defensible: slenderness_ratio L/t (Euler-Bernoulli guidance at L/t >= 10), deflection_to_length_ratio delta/L (small-deflection guidance at delta/L <= 0.05), and the self-weight cross-check. Diagnostic values never take part in a pass/fail decision or in the selection.
- **self_weight**: Self-weight is reported, not applied: self_weight_n = m g with g = 9.80665 m/s^2, and a uniform self-weight load deflects the tip by W L^3 / (8 E I), which equals the tip load 3 W / 8. The load limits in the envelope therefore exclude self-weight, matching the point-load model.

## Materials

| ID | Name | Product form | E | Density | Yield input |
|---|---|---|---|---|---|
| `SYN-AL-B` | Synthetic material B (teaching, extrusion-like form) | extrusion | 70 GPa | 2700 kg/m³ | 220 MPa |

Provenance:

- `SYN-AL-B`: Synthetic teaching fixture invented for Hephaistos. Not a real alloy, product or manufacturer. The catalog interval and yield are invented.

## Candidates

| # | Material | t | Mass | Deflection | Yield SF | Governing constraint | Yield evidence | Decision |
|---|---|---|---|---|---|---|---|---|
| 1 | `SYN-AL-B` | 3 mm | 16.2 g | 1.0582 mm | 6.6 | `tip_deflection` | 220 MPa minimum (catalog) | rejected |
| 2 | `SYN-AL-B` | 4 mm | 21.6 g | 0.446429 mm | 11.7333 | `tip_deflection` | 220 MPa minimum (catalog) | selected |
| 3 | `SYN-AL-B` | 5 mm | 27 g | 0.228571 mm | 18.3333 | `tip_deflection` | 220 MPa minimum (catalog) | feasible, not lightest |

### Candidate 1: `SYN-AL-B` at 3 mm

| Field | Value |
|---|---|
| Mass | 16.2 g |
| Max bending stress | 33.3333 MPa |
| Tip deflection | 1.0582 mm |
| Deflection check | limit 0.5 mm: **fail** |
| Yield safety factor | 6.6 |
| Yield check | minimum 2: pass |

**Governing constraint (numerical):** tip deflection (`tip_deflection`)

Utilization under the values used: tip deflection 2.1164 of its limit, yield safety 0.30303 of its minimum. The larger fraction governs.

**Yield-evidence eligibility:** eligible

**Model-validity diagnostics**

| Field | Value |
|---|---|
| Slenderness L/t | 33.3333 (Euler-Bernoulli guidance: L/t >= 10) |
| Slender-beam model applies | yes |
| Tip deflection delta/L | 0.010582 (small-deflection guidance: delta/L <= 0.05) |
| Yield limit within small deflection | yes |
| Tip load at yield | 33 N |
| Self-weight | 0.158868 N (reported, not applied) |
| Self-weight tip deflection | 0.00630428 mm |

Diagnostics are reported only: they never change a pass/fail decision, the governing constraint or the selection. Self-weight is reported, not applied, so the checks above exclude it.

**Yield evidence**

| Field | Value |
|---|---|
| Value used | 220 MPa |
| Basis | minimum |
| From catalog | yes |
| Evidence applies | yes |
| Catalog record | `SYN-AL-B` |
| Source | Hephaistos synthetic teaching fixture set |
| Source location | Synthetic record; no datasheet |
| Applicable note | Synthetic minimum yield for an invented extrusion-like stock, scoped to (0, 6.30] mm. Not a real alloy, product or manufacturer value. |
| Product form | extrusion |
| Thickness interval | (0, 6.30] mm |

**Rejection reasons**

- `tip_deflection_exceeds_limit`: Tip deflection 1.0582 mm exceeds the limit 0.5 mm.

**Decision:** rejected

### Candidate 2: `SYN-AL-B` at 4 mm

| Field | Value |
|---|---|
| Mass | 21.6 g |
| Max bending stress | 18.75 MPa |
| Tip deflection | 0.446429 mm |
| Deflection check | limit 0.5 mm: pass |
| Yield safety factor | 11.7333 |
| Yield check | minimum 2: pass |

**Governing constraint (numerical):** tip deflection (`tip_deflection`)

Utilization under the values used: tip deflection 0.892857 of its limit, yield safety 0.170455 of its minimum. The larger fraction governs.

**Yield-evidence eligibility:** eligible

**Model-validity diagnostics**

| Field | Value |
|---|---|
| Slenderness L/t | 25 (Euler-Bernoulli guidance: L/t >= 10) |
| Slender-beam model applies | yes |
| Tip deflection delta/L | 0.00446429 (small-deflection guidance: delta/L <= 0.05) |
| Yield limit within small deflection | yes |
| Tip load at yield | 58.6667 N |
| Self-weight | 0.211824 N (reported, not applied) |
| Self-weight tip deflection | 0.00354615 mm |

Diagnostics are reported only: they never change a pass/fail decision, the governing constraint or the selection. Self-weight is reported, not applied, so the checks above exclude it.

**Yield evidence**

| Field | Value |
|---|---|
| Value used | 220 MPa |
| Basis | minimum |
| From catalog | yes |
| Evidence applies | yes |
| Catalog record | `SYN-AL-B` |
| Source | Hephaistos synthetic teaching fixture set |
| Source location | Synthetic record; no datasheet |
| Applicable note | Synthetic minimum yield for an invented extrusion-like stock, scoped to (0, 6.30] mm. Not a real alloy, product or manufacturer value. |
| Product form | extrusion |
| Thickness interval | (0, 6.30] mm |

**Decision:** selected

### Candidate 3: `SYN-AL-B` at 5 mm

| Field | Value |
|---|---|
| Mass | 27 g |
| Max bending stress | 12 MPa |
| Tip deflection | 0.228571 mm |
| Deflection check | limit 0.5 mm: pass |
| Yield safety factor | 18.3333 |
| Yield check | minimum 2: pass |

**Governing constraint (numerical):** tip deflection (`tip_deflection`)

Utilization under the values used: tip deflection 0.457143 of its limit, yield safety 0.109091 of its minimum. The larger fraction governs.

**Yield-evidence eligibility:** eligible

**Model-validity diagnostics**

| Field | Value |
|---|---|
| Slenderness L/t | 20 (Euler-Bernoulli guidance: L/t >= 10) |
| Slender-beam model applies | yes |
| Tip deflection delta/L | 0.00228571 (small-deflection guidance: delta/L <= 0.05) |
| Yield limit within small deflection | yes |
| Tip load at yield | 91.6667 N |
| Self-weight | 0.26478 N (reported, not applied) |
| Self-weight tip deflection | 0.00226954 mm |

Diagnostics are reported only: they never change a pass/fail decision, the governing constraint or the selection. Self-weight is reported, not applied, so the checks above exclude it.

**Yield evidence**

| Field | Value |
|---|---|
| Value used | 220 MPa |
| Basis | minimum |
| From catalog | yes |
| Evidence applies | yes |
| Catalog record | `SYN-AL-B` |
| Source | Hephaistos synthetic teaching fixture set |
| Source location | Synthetic record; no datasheet |
| Applicable note | Synthetic minimum yield for an invented extrusion-like stock, scoped to (0, 6.30] mm. Not a real alloy, product or manufacturer value. |
| Product form | extrusion |
| Thickness interval | (0, 6.30] mm |

**Decision:** feasible, not lightest

## Selection

| Field | Value |
|---|---|
| Selected material | `SYN-AL-B` |
| Name | Synthetic material B (teaching, extrusion-like form) |
| Thickness | 4 mm |
| Mass | 21.6 g |

| Selection field | Value |
|---|---|
| Rule | Lowest mass_kg. Exact ties are resolved by material_id in ascending Unicode code-point order, then thickness_m in ascending order. |
| Evaluated | 3 |
| Feasible | 2 |
| Tip deflection failures | 1 |
| Yield safety failures | 0 |
| Either constraint | 1 |

Generated by `metron-report` from a saved Metron result envelope.
