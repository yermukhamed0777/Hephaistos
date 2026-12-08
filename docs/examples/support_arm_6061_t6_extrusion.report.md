# Metron report: support-arm-6061-t6-extrusion

**Robocon support arm: 6061-T6 extruded stock selection**

First traceable selection. The 100 mm x 20 mm arm carries a 10 N tip load. It evaluates 3, 4 and 5 mm 6061-T6 extruded stock against a 0.50 mm deflection limit and a minimum yield safety factor of 2.0. Modulus and density are typical VTECH screening values; yield is the 240 MPa Hydro minimum that applies only to T6/T6511 extrusions up to 6.30 mm wall thickness. Rolled plate and thicker stock are outside this record.

| Field | Value |
|---|---|
| Status | `feasible` |
| Tool | metron 0.1.0 |
| Result schema | 1.0 |
| Case | `support-arm-6061-t6-extrusion` |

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

## Materials

| ID | Name | Product form | E | Density | Yield input |
|---|---|---|---|---|---|
| `AL-6061-T6-EXTRUSION` | Aluminum 6061-T6 extruded stock | extrusion | 69 GPa | 2700 kg/m³ | 240 MPa |

Provenance:

- `AL-6061-T6-EXTRUSION`: Yield: Hydro Extrusion North America Alloy 6061 datasheet rev. 2019/01 (2/2019), page 2, T6/T6511 minimum 0.2% offset yield up to 6.30 mm, product form extrusion. Modulus and density: VTECH TDS-AL-6061-T6-B221 Rev A, page 2 (typical screening values). This is extruded stock only, not rolled plate. Verify the purchase specification or material certificate before design use.

## Candidates

| # | Material | t | Mass | Deflection | Yield SF | Governing constraint | Yield evidence | Decision |
|---|---|---|---|---|---|---|---|---|
| 1 | `AL-6061-T6-EXTRUSION` | 3 mm | 16.2 g | 1.07354 mm | 7.2 | `tip_deflection` | 240 MPa minimum (catalog) | rejected |
| 2 | `AL-6061-T6-EXTRUSION` | 4 mm | 21.6 g | 0.452899 mm | 12.8 | `tip_deflection` | 240 MPa minimum (catalog) | selected |
| 3 | `AL-6061-T6-EXTRUSION` | 5 mm | 27 g | 0.231884 mm | 20 | `tip_deflection` | 240 MPa minimum (catalog) | feasible, not lightest |

### Candidate 1: `AL-6061-T6-EXTRUSION` at 3 mm

| Field | Value |
|---|---|
| Mass | 16.2 g |
| Max bending stress | 33.3333 MPa |
| Tip deflection | 1.07354 mm |
| Deflection check | limit 0.5 mm: **fail** |
| Yield safety factor | 7.2 |
| Yield check | minimum 2: pass |

**Governing constraint (numerical):** tip deflection (`tip_deflection`)

Utilization under the values used: tip deflection 2.14707 of its limit, yield safety 0.277778 of its minimum. The larger fraction governs.

**Yield-evidence eligibility:** eligible

**Yield evidence**

| Field | Value |
|---|---|
| Value used | 240 MPa |
| Basis | minimum |
| From catalog | yes |
| Evidence applies | yes |
| Catalog record | `AL-6061-T6-EXTRUSION` |
| Source | Hydro Extrusion North America, Alloy 6061 datasheet, revision 2019/01 (2/2019) |
| Source URL | https://www.hydro.com/Document/Index?id=560718&name=Alloy+6061.pdf |
| Source location | Page 2, 6061 Extruded Mechanical and Physical Property Limits: T6/T6511 row, 'up thru 0.249 in / up thru 6.30 mm', Yield - 0.2% offset (min.) = 35.0 ksi (240 MPa) |
| Applicable note | Hydro's T6/T6511 row gives a 35.0 ksi (240 MPa) minimum 0.2% offset yield at Wall Thickness 'up thru 6.30 mm'. Hydro also lists 240 MPa for '>6.30 mm', but this record deliberately claims only the thin band. Rolled plate and thicker stock need separate applicable evidence. |
| Product form | extrusion |
| Thickness interval | (0, 6.30] mm |

**Rejection reasons**

- `tip_deflection_exceeds_limit`: Tip deflection 1.07354 mm exceeds the limit 0.5 mm.

**Decision:** rejected

### Candidate 2: `AL-6061-T6-EXTRUSION` at 4 mm

| Field | Value |
|---|---|
| Mass | 21.6 g |
| Max bending stress | 18.75 MPa |
| Tip deflection | 0.452899 mm |
| Deflection check | limit 0.5 mm: pass |
| Yield safety factor | 12.8 |
| Yield check | minimum 2: pass |

**Governing constraint (numerical):** tip deflection (`tip_deflection`)

Utilization under the values used: tip deflection 0.905797 of its limit, yield safety 0.15625 of its minimum. The larger fraction governs.

**Yield-evidence eligibility:** eligible

**Yield evidence**

| Field | Value |
|---|---|
| Value used | 240 MPa |
| Basis | minimum |
| From catalog | yes |
| Evidence applies | yes |
| Catalog record | `AL-6061-T6-EXTRUSION` |
| Source | Hydro Extrusion North America, Alloy 6061 datasheet, revision 2019/01 (2/2019) |
| Source URL | https://www.hydro.com/Document/Index?id=560718&name=Alloy+6061.pdf |
| Source location | Page 2, 6061 Extruded Mechanical and Physical Property Limits: T6/T6511 row, 'up thru 0.249 in / up thru 6.30 mm', Yield - 0.2% offset (min.) = 35.0 ksi (240 MPa) |
| Applicable note | Hydro's T6/T6511 row gives a 35.0 ksi (240 MPa) minimum 0.2% offset yield at Wall Thickness 'up thru 6.30 mm'. Hydro also lists 240 MPa for '>6.30 mm', but this record deliberately claims only the thin band. Rolled plate and thicker stock need separate applicable evidence. |
| Product form | extrusion |
| Thickness interval | (0, 6.30] mm |

**Decision:** selected

### Candidate 3: `AL-6061-T6-EXTRUSION` at 5 mm

| Field | Value |
|---|---|
| Mass | 27 g |
| Max bending stress | 12 MPa |
| Tip deflection | 0.231884 mm |
| Deflection check | limit 0.5 mm: pass |
| Yield safety factor | 20 |
| Yield check | minimum 2: pass |

**Governing constraint (numerical):** tip deflection (`tip_deflection`)

Utilization under the values used: tip deflection 0.463768 of its limit, yield safety 0.1 of its minimum. The larger fraction governs.

**Yield-evidence eligibility:** eligible

**Yield evidence**

| Field | Value |
|---|---|
| Value used | 240 MPa |
| Basis | minimum |
| From catalog | yes |
| Evidence applies | yes |
| Catalog record | `AL-6061-T6-EXTRUSION` |
| Source | Hydro Extrusion North America, Alloy 6061 datasheet, revision 2019/01 (2/2019) |
| Source URL | https://www.hydro.com/Document/Index?id=560718&name=Alloy+6061.pdf |
| Source location | Page 2, 6061 Extruded Mechanical and Physical Property Limits: T6/T6511 row, 'up thru 0.249 in / up thru 6.30 mm', Yield - 0.2% offset (min.) = 35.0 ksi (240 MPa) |
| Applicable note | Hydro's T6/T6511 row gives a 35.0 ksi (240 MPa) minimum 0.2% offset yield at Wall Thickness 'up thru 6.30 mm'. Hydro also lists 240 MPa for '>6.30 mm', but this record deliberately claims only the thin band. Rolled plate and thicker stock need separate applicable evidence. |
| Product form | extrusion |
| Thickness interval | (0, 6.30] mm |

**Decision:** feasible, not lightest

## Selection

| Field | Value |
|---|---|
| Selected material | `AL-6061-T6-EXTRUSION` |
| Name | Aluminum 6061-T6 extruded stock |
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
