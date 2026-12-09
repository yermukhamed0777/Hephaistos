# Robocon pilot — blank intake form

Fill this in for **one real, non-safety-critical** support arm or mount you are already
considering. Leave unknown fields blank; a blank field plus a recorded blocker is a valid
pilot outcome. Do not invent values or use the bundled synthetic catalog for a real decision.

**Participant:** ____________________  **Date:** ____________  **Part / drawing ID:** ____________

## 1. Purpose and context

What does the part hold, and why does the thickness matter?

________________________________________________________________________________

________________________________________________________________________________

## 2. Sketch

Draw the part and mark the idealization you will use. If the real part is not a rectangular
prismatic arm, sketch the rectangular segment you will model and explain the simplification.

```
 SIDE VIEW - load and bending thickness are in this plane

 clamp face                                                  free end
    ||=========================================================||
    ||                                                         ||
    ||   <------ L = unsupported span: clamp face to tip ---->  ||
    ||                                                         ||
    ||                                                         ||
    ||                                                         ||
    ||                                                         ||
    ||                                                         ||
                                                               |  t = stock thickness (mm),
                                                               |  vertical bending direction
                                                               v  F = tip force (N),
                                                                  applied DOWNWARD
                                                                  AT THE FREE END

 CROSS-SECTION - looking along the span

    <------------ b = width (mm), perpendicular to load ------------>
    ---------------------------------------------------------------
    |                                                             |  ^
    |                                                             |  | t = thickness (mm),
    |                                                             |  | parallel to the load
    ---------------------------------------------------------------  v
```

`L` is measured from the **clamp face** to the **free end where `F` acts**. The load arrow is at
that end. If your real load acts away from the free end, do not move it to the tip: record it
as a model-fit issue in section 5 and describe it in section 6.

## 3. Geometry and loading

| Field | Value | Notes |
|---|---|---|
| Unsupported span `L` (mm) | | Clamp face to the free end where `F` acts |
| Width `b` (mm) | | Perpendicular to load; thickness `t` is the bending direction |
| Available stock thicknesses (mm) | | List every option you want compared |
| Load magnitude `F` (N) | | Static, downward at the free end |
| Load location | | Tip / other — if other, describe: ____________________ (model-fit issue) |
| Max tip deflection (mm) | | Your stated limit |
| Required yield safety factor | | Your stated minimum |

## 4. Material and evidence

| Field | Value |
|---|---|
| Material grade / product form | |
| Elastic modulus (GPa) | |
| Density (kg/m³) | |
| Yield strength (MPa) | |
| Temperature / condition | |
| Property source — document identity | |
| Property source — URL | |
| Page / table / row or locator | |
| Does the yield source apply to this product form and thickness? | Yes / No / Unknown |

If you used a catalog record instead of inline properties, record its ID and the catalog
file path here: ____________________________________________________

## 5. Model-fit check

Tick each statement. Any unticked item is a finding to record in section 6.

- [ ] Rectangular, prismatic, solid cross-section
- [ ] Single static transverse point load at the free end
- [ ] Clamp can be approximated as ideal (rigid, no slip)
- [ ] Deflection is small relative to the span
- [ ] Material is homogeneous, isotropic and linear-elastic at the load level
- [ ] Self-weight, stress concentrations, buckling and fatigue are not governing
- [ ] Part is non-safety-critical

For an off-tip or distributed load, leave the tip-load item unticked. Record
where and how the force is applied in section 6.

## 6. Blockers, gaps and simplifications

Anything missing, uncertain, or deliberately idealized. Include property or yield-evidence
gaps, and any model-fit item you could not tick:

________________________________________________________________________________

________________________________________________________________________________

________________________________________________________________________________
