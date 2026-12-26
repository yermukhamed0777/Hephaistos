# Selection charts: 6061-T6, 5052-H32 and mild steel

These charts screen the teaching cantilever against three named materials. They
are **not** a Metron catalog selection, **not** mill-certificate data, and
**not** design allowables. The bundled catalogs remain synthetic. Physical
validation of the cantilever is still pending under
[issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5).

Reproduce the figures from the repository root:

```sh
python docs/portfolio/selection_charts.py
```

The script uses the teaching geometry in
[`cases/support_arm_reference.json`](../../cases/support_arm_reference.json):
`L = 100 mm`, `b = 20 mm`, `F = 10 N`, tip-deflection limit `0.50 mm`, minimum
yield safety factor `2.0`. Stock 3, 4 and 5 mm is marked because that is the
teaching set; the curves themselves are continuous in thickness.

## Cited screening properties

No 6061-T6, 5052-H32 or mild-steel record is present in the current repository
catalog. The charts therefore use cited public screening values. "Mild steel"
is not a unique grade, so the charts use **ASTM A36** as a named low-carbon
structural steel and say so on the figures.

| Material | E | Density | Yield used | Basis | Source |
| --- | ---: | ---: | ---: | --- | --- |
| 6061-T6 | 68.9 GPa | 2700 kg/m³ | 276 MPa | Aluminum Association typical; marked not for design | [Anchor Harvey reproduction of the AA/ASM 6061-T6 table](https://www.anchorharvey.com/wp-content/uploads/2026/04/anchorharvey-aluminum6061-datasheet.pdf), density / modulus / yield rows; same AA typicals on [Glemco](https://www.glemco.com/capabilities/material-expertise/aluminum-6061-t6/) |
| 5052-H32 | 70.3 GPa | 2680 kg/m³ | 193 MPa | published typical | [Gabrian, *5052 Aluminum Alloy: Properties*](https://www.gabrian.com/wp-content/uploads/2018/10/5052-Aluminum-Alloy-Properties.pdf), 5052-H32 density, yield and modulus |
| Mild steel (ASTM A36) | 200 GPa | 7850 kg/m³ | 250 MPa | listed A36 modulus and yield; steel density | [Engineering ToolBox, ASTM-A36 row](https://www.engineeringtoolbox.com/young-modulus-d_417.html); density from [Engineering ToolBox steel row](https://www.engineeringtoolbox.com/metal-alloys-densities-d_50.html) and [SSAB](https://www.ssab.com/en/support/product-material-data/steel/20-questions) |

The 6061-T6 and 5052-H32 yield values are typicals. The A36 yield is the value
listed for that specification on the cited page. None of these numbers is a
purchase-lot measurement.

## Chart 1: mass versus thickness

![Mass versus thickness for 6061-T6, 5052-H32 and mild steel](mass-vs-thickness.svg)

Mass is `m = ρ b t L`. Because density is constant for each material, mass
rises linearly with thickness. The two aluminium alloys nearly overlap. A36 is
about three times denser, so the same thickness is much heavier.

At 10 N the stiffness limit sets the continuous minimum thickness:

```text
t_delta = (4 F L^3 / (E b delta_max))^(1/3)
t_yield = sqrt(6 F L SF_min / (b S_y))
t_min   = max(t_delta, t_yield)
```

| Material | t_delta (mm) | t_yield (mm) | Continuous t_min (mm) | Mass at t_min (g) | Lightest 3/4/5 mm stock |
| --- | ---: | ---: | ---: | ---: | --- |
| 6061-T6 | 3.872 | 1.474 | 3.872 | 20.909 | 4 mm, 21.600 g |
| 5052-H32 | 3.846 | 1.763 | 3.846 | 20.616 | 4 mm, 21.440 g |
| Mild steel (ASTM A36) | 2.714 | 1.549 | 2.714 | 42.616 | 3 mm, 47.100 g |

On the teaching stock set:

| Material | 3 mm | 4 mm | 5 mm |
| --- | --- | --- | --- |
| 6061-T6 | 16.200 g, δ = 1.075 mm, rejected | **21.600 g, selected** | 27.000 g, feasible |
| 5052-H32 | 16.080 g, δ = 1.054 mm, rejected | **21.440 g, selected** | 26.800 g, feasible |
| Mild steel (ASTM A36) | **47.100 g, selected** | 62.800 g, feasible | 78.500 g, feasible |

5052-H32 is slightly lighter than 6061-T6 at the same teaching thickness
because the cited density is lower. A36 can use thinner stock and still meet
stiffness, but the density penalty dominates the mass.

Independent check for 6061-T6 at 4 mm, using the cited 68.9 GPa and 276 MPa:

```text
I  = 0.020 * 0.004^3 / 12                 = 1.0666667e-10 m^4
δ  = 10 * 0.100^3 / (3 * 68.9e9 * I)      = 4.5356e-4 m = 0.4536 mm
σ  = 6 * 10 * 0.100 / (0.020 * 0.004^2)   = 18.75 MPa
SF = 276 / 18.75                          = 14.72
m  = 2700 * 0.020 * 0.004 * 0.100         = 0.0216 kg = 21.6 g
```

These are Euler–Bernoulli model results. They do not show that a physical arm
made from those alloys behaves this way.

## Chart 2: deflection-governed and yield-governed regions

![Deflection-governed and yield-governed regions](governing-regions.svg)

Each panel plots the two model load limits against thickness:

```text
F_delta(t) = delta_max * E * b * t^3 / (4 L^3)
F_yield(t) = S_y * b * t^2 / (6 L SF_min)
```

A candidate is feasible only below **both** curves. The lower curve is the
governing constraint. Deflection capacity grows as `t^3`; yield capacity grows
as `t^2`. The curves cross at

```text
t_cross = 2 S_y L^2 / (3 SF_min delta_max E)
```

| Material | Crossover thickness (mm) | Region at the 10 N teaching load |
| --- | ---: | --- |
| 6061-T6 | 26.7 | deflection-governed |
| 5052-H32 | 18.3 | deflection-governed |
| Mild steel (ASTM A36) | 8.3 | deflection-governed |

The blue band is the feasible, deflection-governed region. The tan band is the
feasible, yield-governed region. Teaching stock 3–5 mm lies on the 10 N line
inside the blue band for all three materials. Yield becomes the tighter model
limit only after the crossover, at loads far above the teaching case. For the
two aluminium alloys that intersection sits above the 400 N plot ceiling; the
dashed vertical line still marks the crossover thickness. Limit curves are
clipped at 400 N so the teaching-load band remains readable. 5052-H32 is drawn
dashed on the mass chart because its density is close to 6061-T6.

## What these charts do not do

- They do not restore the catalog records or case files removed on 2026-12-09.
- They do not add real-alloy rows to `metron/data/materials_catalog.json`.
- They do not treat typical or listed handbook values as specified minima for a
  purchased lot.
- They do not check shear, clamp stress, mill tolerance, or a design code.
