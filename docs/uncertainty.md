# Cantilever uncertainty and reliability

The optional `hephaistos.uq` module ships in
[Metron 0.2.0](https://pypi.org/project/hephaistos-metron/0.2.0/)
and uses only the Python standard library. The CLI, case schema, deterministic
solver and report format remain unchanged.

For the example and tests, use the root of the
[v0.2.0 source tree](https://github.com/yermukhamed0777/Hephaistos/tree/v0.2.0)
in a fresh Python 3.10+ virtual environment.

```sh
python -m pip install hephaistos-metron==0.2.0
python docs/examples/uq_study.py
python -m unittest tests.test_uq
```

The [worked study](examples/uq_study.py) uses synthetic teaching inputs. Physical
validation is pending equipment under [issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5).
These probabilities describe an assumed model. They do not establish material allowables,
manufacturing quality or the reliability of a physical arm.

## Start with an existing case

```python
from hephaistos import Metron
from hephaistos.uq import Variation, designs, select_stock, sobol, thickness_trials

model = Metron.from_file("cases/support_arm_material_choice.json")
stock = {(d.material_id, d.thickness_mm): d for d in designs(model)}
al = stock["SYN-AL-01", 4]
ld = stock["SYN-LD-02", 5]
joint = Variation(thickness=0.05, modulus=0.05, load=0.10)
```

Each variation is a **relative half-width**, so 0.05 means ±5%. Each independent
multiplier is uniform on [1 − u, 1 + u]. Zero fixes the input. Use finite fractions
below 1. Nonzero widths smaller than 1e−8 are rejected to avoid loss of precision.
The span, width, yield strength and density stay fixed.

The module accepts inline materials only. A case declaring any catalog ID is rejected
even if an applicable nominal record exists. A thickness distribution can cross a
property interval. We have not implemented band-by-band evidence resolution.
Metron still enforces its normal catalog rules when constructing a case.

## UQ-1 and UQ-2 • Selecting after measurement

```python
for u in (0.02, 0.05, 0.10):
    counts = thickness_trials(model, u, trials=100_000, seed=20261212)
    print(u, counts[ld], counts[None])
```

Each trial samples a separate thickness per material and stock option. The lightest
passing actual specimen wins. The keys are nominal Design objects, with None for no
feasible specimen. The tie order is mass, material ID, then actual thickness. At ±2%
LD wins every trial. At ±10% it wins 85,832 of 100,000. The full example reuses the
random ranks at each band to make paired comparisons. These counts answer a different
question from ordering one size before thickness is known.

## UQ-3 and UQ-4 • Fixed designs

```python
print(al.reliability(Variation(thickness=.05)))  # about 0.870716
for design in (al, ld):
    sample = design.simulate(joint, trials=1_000_000, seed=4272026)
    print(sample.failures, sample.failure_probability, sample.wilson95)
    print(sample.mean_mm, sample.sd_mm, sample.p025_mm, sample.p975_mm)
    print(design.reliability(joint))
```

For thickness H, modulus E and load F **multipliers**, tip displacement scales by
F/(E H³), yield safety factor by H²/F and mass by H. Designs use Metron’s unrounded
nominal values. The two margins are allowable-to-applied load ratios for stiffness and
yield. If a and b are those margins, a draw passes exactly when
F ≤ min(a E H³, b H²). An equality passes. A joint failure is counted once even
if both failure counters increment.

Simulation requires at least two trials and an integer seed. It uses a private
random.Random instance and draws H, E, F in order, including fixed inputs. The same
seed pairs designs on the same relative conditions. Deflection quantiles use nearest
ranks. The sample standard deviation uses n − 1. The 95% Wilson interval covers
sampling uncertainty of the failure fraction only. Sorting samples takes O(n log n)
time and O(n) memory. Use reliability() for integrated estimates, especially in the tails.

| Design | Failures in 1,000,000 | Integrated pass probability |
|---|---:|---:|
| 4 mm AL | 163,584 | 83.63239% |
| 5 mm LD | 12,926 | 98.71566% |

The example uses 100,000 trials per row for speed. Its single-input seeds and sampling
order differ from the original separate experiments. Compare probabilities, not exact
single-input counts. The million-trial snippet reproduces the UQ-4 counts.

For each thickness, integration averages the capped load CDF over modulus. It then
uses eight-point Gauss–Legendre quadrature between changes of active constraint.
Fixed inputs have separate limiting cases. This handles shared-load dependence of the
two checks. Multiplying their individual pass probabilities would generally be wrong.

## UQ-5 • Deflection variance

```python
for parameter, index in sobol(joint).items():
    print(parameter, index.first, index.total)
```

The response is a constant times three independent factors H⁻³, E⁻¹ and F. Let vᵢ
be each factor’s squared coefficient of variation. The normalized variance is
D = ∏(1 + vᵢ) − 1. The first-order share is vᵢ/D and the total share multiplies
that by ∏(1 + vⱼ) over the other factors. These shares match across both materials
because they have the same relative input distributions.

| Factor | First | Total |
|---|---:|---:|
| Thickness | 64.150% | 64.418% |
| Modulus | 7.123% | 7.201% |
| Load | 28.435% | 28.673% |

Interactions account for 0.291% of variance. Total effects overlap. These are
deflection indices, not failure probabilities. Zero variance has no defined indices.

## UQ-6 • Sizing before measurement

```python
for target in (.90, .95, .99, .999, .9999):
    custom = ld.minimum_size(joint, target)
    available = select_stock(model, joint, target)
    print(target, custom.thickness_mm, custom.mass_g, available)
```

Continuous sizing keeps the selected material and geometry apart from thickness. It
bisects a monotone probability constraint, with a worst-case feasible upper bound.
The return value is a new Design. Starting from any stock of the same material gives
the same continuous optimum up to rounding. Discrete selection instead minimizes
nominal mass among supplied options meeting the target, returning None if none pass.
Targets are probabilities in (0, 1]. A target of 1 requires a passing worst-case corner.

| Target | AL minimum mm | LD minimum mm | Lightest available |
|---|---:|---:|---|
| 90% | 4.042399 | 4.871379 | LD 5 mm, 18 g |
| 95% | 4.088167 | 4.926532 | LD 5 mm, 18 g |
| 99% | 4.157684 | 5.010304 | AL 5 mm, 27 g |
| 99.9% | 4.210816 | 5.074333 | AL 5 mm, 27 g |
| 99.99% | 4.235750 | 5.104380 | AL 5 mm, 27 g |

Values above are rounded for display. Round upward and recheck any imposed stock grid.
The 99% switch occurs because the LD optimum exceeds 5 mm. Continuous LD remains
lighter at all five targets. The model assumes a rigid clamp and linear elastic bending.
It omits fatigue, impacts, joint compliance, correlations and uncertainty outside the
bounded distributions. A future three-cycle bench test can examine stiffness and
repeatability. It cannot establish rare failure rates.
