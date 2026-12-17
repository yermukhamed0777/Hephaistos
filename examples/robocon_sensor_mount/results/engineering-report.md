# Robocon Sensor Mount — Material Selection Under Uncertainty

**Study type:** synthetic educational downstream example for `hephaistos-metron` 0.2.0.
**Status:** analytical/numerical study only; physical validation remains pending.
**Inputs:** the supplied case file; no repository source checkout is required.

This is a simplified rectangular cantilever supporting a hypothetical robotics sensor mount. The loads are hypothetical teaching values, not measurements on an actual Robocon robot. The mount and assembly were not physically tested or calibrated.

## 1. Engineering question

Which material and available stock thickness provide the lowest nominal mass for each loading scenario? Which numerical constraint governs the candidate? How does increasing the applied load change material and thickness selection? How do manufacturing and loading uncertainties affect the reliability of the deterministic selection? How much mass is required to meet increasingly strict reliability targets? When should the application report that no available stock option qualifies?

The study is a downstream integration example, not a field trial, a certification or a claim about a real robot.

## 2. Geometry and input requirements

| Item | Value |
| --- | ---: |
| Cantilever length | 100 mm |
| Cantilever width | 20 mm |
| Stock thicknesses | 3 mm, 4 mm, 5 mm |
| Maximum tip deflection | 0.5 mm |
| Minimum yield safety factor | 2 |
| Base record tip load | 10 N |
| Evaluated scenarios | 6 N, 10 N, 14 N, 22 N |
| Materials | 2 |

The supplied case uses the published 0.2.0 JSON field names. The base record is copied for each scenario and only `beam.tip_force_n` is replaced. The example does not read the upstream repository's `cases/` directory.

## 3. Synthetic material properties

These records are synthetic teaching fixtures unless the supplied case states otherwise. They are not real alloy grades, manufacturer data or design recommendations.

| Identifier | Name | Young's modulus | Density | Yield strength | Provenance |
| --- | --- | ---: | ---: | ---: | --- |
| SYN-AL-01 | Synthetic aluminium-like teaching material 01 | 70 GPa | 2700 kg/m³ | 150 MPa | Synthetic teaching fixture invented for this example. Not a real alloy grade, not manufacturer data, and not for design use. |
| SYN-LD-02 | Synthetic low-density teaching material 02 | 40 GPa | 1800 kg/m³ | 120 MPa | Synthetic teaching fixture invented for this example. Not a real material, not manufacturer data, and not for design use. |

## 4. Governing equations

For a rectangular constant-section cantilever with an ideal clamp and a static transverse point load at the free end:

$$I = \frac{b t^3}{12}$$

$$\delta = \frac{F L^3}{3 E I}$$

$$\sigma = \frac{6 F L}{b t^2}$$

$$SF = \frac{\sigma_y}{\sigma}$$

$$m_g = \rho L b t \times 10^{-6}$$

where dimensions are in millimetres and density is in kg/m³ for the mass formula. A candidate is feasible when deflection is at most 0.5 mm and the yield safety factor is at least 2; equality passes. The deterministic objective is minimum nominal mass among feasible candidates. The reliability objective is minimum nominal mass among designs whose integrated reliability meets the requested target.

The application consumes the public Metron API; it does not duplicate the solver as its calculation engine. The independent test suite re-derives the same equations from the geometry and candidate values.

## 5. Uncertainty assumptions

Independent uniform relative uncertainty is assumed for thickness (±5%), Young's modulus (±5%) and applied load (±10%). Beam length, beam width, density and yield strength are fixed. The variation model is `Variation(thickness=0.05, modulus=0.05, load=0.10)`.

Reliability values come from the published integrated uncertainty calculation in Metron 0.2.0, not from a finite Monte Carlo sample. No finite-sample tail claim is made. Evaluated targets are 0.9, 0.95, 0.99, 0.999. `select_stock` chooses the lowest nominal mass among designs whose integrated reliability meets the target; it does not simply choose the highest-reliability stock. A reliability probability is not a substitute for the deterministic constraints: a design can have nonzero reliability while already failing the nominal limits.

## 6. Deterministic selection table

Deterministic results are analytical beam calculations from the installed Metron 0.2.0 solver. Masses are nominal prismatic beam masses.

| Load (N) | Status | Material | Thickness (mm) | Mass (g) | Deflection (mm) | Stress (MPa) | Yield SF | Governing constraint | Deflection utilization | Yield utilization | Reliability of nominal design | Failure probability |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| 6 | feasible | SYN-LD-02 (Synthetic low-density teaching material 02) | 4 | 14.4 | 0.46875 | 11.25 | 10.66666667 | tip_deflection | 0.9375 | 0.1875 | 0.7078970507 | 0.2921029493 |
| 10 | feasible | SYN-LD-02 (Synthetic low-density teaching material 02) | 5 | 18 | 0.4 | 12 | 10 | tip_deflection | 0.8 | 0.2 | 0.9871565803 | 0.01284341975 |
| 14 | feasible | SYN-AL-01 (Synthetic aluminium-like teaching material 01) | 5 | 27 | 0.32 | 16.8 | 8.928571429 | tip_deflection | 0.64 | 0.224 | 1 | 0 |
| 22 | no feasible candidate | — | — | — | — | — | — | — | — | — | — | — |

The 6 N deterministic winner is SYN-LD-02 (Synthetic low-density teaching material 02) at 4 mm (14.4 g), with nominal reliability 0.7078970507.
The 10 N deterministic winner is SYN-LD-02 (Synthetic low-density teaching material 02) at 5 mm (18 g), with nominal reliability 0.9871565803.
The 14 N deterministic winner is SYN-AL-01 (Synthetic aluminium-like teaching material 01) at 5 mm (27 g), with nominal reliability 1.
At 22 N there is no deterministic candidate.

### 22 N candidate screen

No candidate passes both constraints. The screen shows why the lightest and thickest options fail; this is an analytical beam calculation from the installed solver.

| Material | Thickness (mm) | Mass (g) | Deflection (mm) | Stress (MPa) | Yield SF | Deflection passes | Yield passes | Governing constraint | Rejection codes |
| --- | ---: | ---: | ---: | ---: | ---: | :---: | :---: | --- | --- |
| SYN-AL-01 | 3 | 16.2 | 2.32804 | 73.3333 | 2.04545 | no | yes | tip_deflection | tip_deflection_exceeds_limit |
| SYN-AL-01 | 4 | 21.6 | 0.982143 | 41.25 | 3.63636 | no | yes | tip_deflection | tip_deflection_exceeds_limit |
| SYN-AL-01 | 5 | 27 | 0.502857 | 26.4 | 5.68182 | no | yes | tip_deflection | tip_deflection_exceeds_limit |
| SYN-LD-02 | 3 | 10.8 | 4.07407 | 73.3333 | 1.63636 | no | no | tip_deflection | tip_deflection_exceeds_limit; yield_safety_below_minimum |
| SYN-LD-02 | 4 | 14.4 | 1.71875 | 41.25 | 2.90909 | no | yes | tip_deflection | tip_deflection_exceeds_limit |
| SYN-LD-02 | 5 | 18 | 0.88 | 26.4 | 4.54545 | no | yes | tip_deflection | tip_deflection_exceeds_limit |

The table is diagnostic only: a reliability probability greater than zero does not cure a deterministic constraint failure.

## 7. Reliability-based selection table

Reliability results are integrated numerical calculations from Metron 0.2.0. Absolute and percentage mass increases use the deterministic winner for the same load. If no deterministic candidate exists, comparisons are marked not applicable.

| Load (N) | Target | Status | Material | Thickness (mm) | Nominal mass (g) | Calculated reliability | Deterministic mass (g) | Absolute increase (g) | Mass increase | Note |
| ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 6 | 0.9 | selected | SYN-LD-02 | 5 | 18 | 1 | 14.4 | 3.6 | 25% | — |
| 6 | 0.95 | selected | SYN-LD-02 | 5 | 18 | 1 | 14.4 | 3.6 | 25% | — |
| 6 | 0.99 | selected | SYN-LD-02 | 5 | 18 | 1 | 14.4 | 3.6 | 25% | — |
| 6 | 0.999 | selected | SYN-LD-02 | 5 | 18 | 1 | 14.4 | 3.6 | 25% | — |
| 10 | 0.9 | selected | SYN-LD-02 | 5 | 18 | 0.9871565803 | 18 | 0 | 0% | — |
| 10 | 0.95 | selected | SYN-LD-02 | 5 | 18 | 0.9871565803 | 18 | 0 | 0% | — |
| 10 | 0.99 | selected | SYN-AL-01 | 5 | 27 | 1 | 18 | 9 | 50% | — |
| 10 | 0.999 | selected | SYN-AL-01 | 5 | 27 | 1 | 18 | 9 | 50% | — |
| 14 | 0.9 | selected | SYN-AL-01 | 5 | 27 | 1 | 27 | 0 | 0% | — |
| 14 | 0.95 | selected | SYN-AL-01 | 5 | 27 | 1 | 27 | 0 | 0% | — |
| 14 | 0.99 | selected | SYN-AL-01 | 5 | 27 | 1 | 27 | 0 | 0% | — |
| 14 | 0.999 | selected | SYN-AL-01 | 5 | 27 | 1 | 27 | 0 | 0% | — |
| 22 | 0.9 | no qualifying stock | — | — | — | — | — | — | — | No deterministic candidate and no supplied stock meets the requested reliability target. Mass comparisons are not applicable. |
| 22 | 0.95 | no qualifying stock | — | — | — | — | — | — | — | No deterministic candidate and no supplied stock meets the requested reliability target. Mass comparisons are not applicable. |
| 22 | 0.99 | no qualifying stock | — | — | — | — | — | — | — | No deterministic candidate and no supplied stock meets the requested reliability target. Mass comparisons are not applicable. |
| 22 | 0.999 | no qualifying stock | — | — | — | — | — | — | — | No deterministic candidate and no supplied stock meets the requested reliability target. Mass comparisons are not applicable. |

Mass-penalty summary (percent increase over the deterministic winner for the same load):

| Load (N) | 0.9 | 0.95 | 0.99 | 0.999 |
| ---: | ---: | ---: | ---: | ---: |
| 6 | 25% | 25% | 25% | 25% |
| 10 | 0% | 0% | 50% | 50% |
| 14 | 0% | 0% | 0% | 0% |
| 22 | — | — | — | — |

At 6 N the deterministic winner is SYN-LD-02 (Synthetic low-density teaching material 02) at 4 mm (14.4 g), with nominal reliability 0.7078970507. Reliability selections: 0.9 → SYN-LD-02 5 mm (18 g, 25% vs deterministic); 0.95 → SYN-LD-02 5 mm (18 g, 25% vs deterministic); 0.99 → SYN-LD-02 5 mm (18 g, 25% vs deterministic); 0.999 → SYN-LD-02 5 mm (18 g, 25% vs deterministic).
At 10 N the deterministic winner is SYN-LD-02 (Synthetic low-density teaching material 02) at 5 mm (18 g), with nominal reliability 0.9871565803. Reliability selections: 0.9 → SYN-LD-02 5 mm (18 g, 0% vs deterministic); 0.95 → SYN-LD-02 5 mm (18 g, 0% vs deterministic); 0.99 → SYN-AL-01 5 mm (27 g, 50% vs deterministic); 0.999 → SYN-AL-01 5 mm (27 g, 50% vs deterministic).
At 14 N the deterministic winner is SYN-AL-01 (Synthetic aluminium-like teaching material 01) at 5 mm (27 g), with nominal reliability 1. Reliability selections: 0.9 → SYN-AL-01 5 mm (27 g, 0% vs deterministic); 0.95 → SYN-AL-01 5 mm (27 g, 0% vs deterministic); 0.99 → SYN-AL-01 5 mm (27 g, 0% vs deterministic); 0.999 → SYN-AL-01 5 mm (27 g, 0% vs deterministic).
At 22 N no deterministic candidate satisfies both constraints. No requested target has a qualifying stock.

The largest modeled mass increase is 50% at 10 N for targets 0.99, 0.999; its mass penalty is relative to that load's deterministic winner.

## 8. Figures

![Nominal mass versus tip load](mass-vs-load.svg)

**Figure 1 — Nominal mass versus tip load.** Grouped discrete bars compare the deterministic minimum-mass selection with each requested target (0.9, 0.95, 0.99, 0.999). Missing choices are labelled No stock.

![Reliability versus tip load](reliability-vs-load.svg)

**Figure 2 — Reliability versus tip load.** Each group shows the probability of meeting both constraints for each fixed material and thickness.

## 9. Engineering interpretation

Of 4 evaluated loading scenario(s), 3 have a deterministic candidate and 1 has no feasible stock.

Uncertainty can alter material selection even when the deterministic design requirements are satisfied because reliability integrates over thickness, modulus and load. A lighter stock can pass the nominal checks but sit below a target reliability once unfavorable thickness/modulus/load draws are included.

At 6 N the deterministic winner is SYN-LD-02 (Synthetic low-density teaching material 02) at 4 mm (14.4 g); its nominal reliability 0.7078970507 is below every requested target, so the reliability selection can differ from the deterministic winner.
At 10 N the deterministic winner is SYN-LD-02 (Synthetic low-density teaching material 02) at 5 mm (18 g); its nominal reliability 0.9871565803 is below the highest requested target, so the reliability selection can differ from the deterministic winner.
At 14 N the deterministic winner is SYN-AL-01 (Synthetic aluminium-like teaching material 01) at 5 mm (27 g); its nominal reliability 1 meets every requested target, so every requested target selects the same deterministic winner.

At 22 N no supplied stock option qualifies under the deterministic constraints. The lightest screen option, SYN-LD-02 3 mm at 10.8 g, has a tip deflection of about 4.07407 mm and a yield safety factor of about 1.63636.
Possible further directions include reducing the load, increasing the cross-section or available stock set, or changing the joint/load-path design. Those alternatives are suggestions only and have not been verified here.

Both selections minimize nominal mass. The deterministic screen checks the two limits at nominal inputs. The reliability screen checks their joint pass probability against the target, even when the nominal design fails.

## 10. Limitations

The model uses linear elastic Euler–Bernoulli beam theory, an ideal fixed support, a static point load, small deflections, a constant rectangular cross-section and independent uniform uncertainty. It excludes dynamic impacts, fatigue, joint compliance, fastener holes, stress concentrations, manufacturing defects, real material certification and physical calibration. The materials are synthetic teaching fixtures. No physical validation, test or calibration has been performed. No Monte Carlo simulation is used; all reliability values are integrated numerical calculations, so no finite-sample extreme-tail claim is made.
No nominal stock qualifies at 22 N. The alternative directions listed above are unverified suggestions.

This is an educational study, not a design certification.

## 11. Reproduction instructions

Run from the directory containing `study.py` and `case.json`:

```bash
python -I study.py --case case.json --output results --loads 6 10 14 22 --targets 0.9 0.95 0.99 0.999
```

The study evaluates loads and reliability targets in ascending numerical order and reports every scenario in that canonical order. Duplicate numerical values (including 6 and 6.0) are rejected with exit status 2 before any output is written.

The command writes `selection-summary.csv`, `reliability-summary.csv`, `engineering-report.md`, `mass-vs-load.svg` and `reliability-vs-load.svg`. Outputs are overwritten, but unrelated files in the output directory are preserved.

Use the standalone test suite from the same directory:

```bash
python -m unittest test_study.py -v
```

Custom cases follow the same flags: pass an explicit `--case` path and an explicit `--output` directory. The study does not require a repository checkout.
