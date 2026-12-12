"""Run after installing this checkout: python docs/examples/uq_study.py"""
from pathlib import Path

from hephaistos import Metron
from hephaistos.uq import Variation, designs, select_stock, sobol, thickness_trials


def main():
    cases = Path(__file__).resolve().parents[2] / "cases"
    model = Metron.from_file(cases / "support_arm_material_choice.json")
    stock = {(d.material_id, d.thickness_mm): d for d in designs(model)}
    al = stock["SYN-AL-01", 4]
    ld = stock["SYN-LD-02", 5]

    print("UQ-1/2: thickness alone, failure before and selection after measurement")
    print("Band     AL fail   LD fail   LD chosen")
    for pct in range(1, 11):
        v = Variation(thickness=pct / 100)
        counts = thickness_trials(model, v.thickness, trials=100_000, seed=20261212)
        print(f"{pct:3d}%   {1-al.reliability(v):8.3%}  {1-ld.reliability(v):8.3%}"
              f"    {counts[ld]/100_000:8.3%}")

    print("UQ-3/4: probability of exceeding either limit")
    joint = Variation(thickness=.05, modulus=.05, load=.10)
    for label, v in [
        ("thickness", Variation(thickness=.05)),
        ("modulus", Variation(modulus=.05)),
        ("load", Variation(load=.10)),
        ("joint", joint),
    ]:
        for design in (al, ld):
            mc = design.simulate(v, trials=100_000, seed=4272026)
            print(f"{label:10} {design.material_id}  MC {mc.failure_probability:.3%}"
                  f"  integrated {1-design.reliability(v):.3%}  mean {mc.mean_mm:.5f} mm")

    print("UQ-5: first and total shares of deflection variance")
    for name, index in sobol(joint).items():
        print(f"{name:10} {index.first:.3%}  {index.total:.3%}")

    print("UQ-6: continuous sizing versus discrete stock")
    for target in (.90, .95, .99, .999, .9999):
        print(f"Target {target:.2%}")
        for design in (al, ld):
            optimum = design.minimum_size(joint, target)
            print(f"  {optimum.material_id}  {optimum.thickness_mm:.6f} mm"
                  f"  {optimum.mass_g:.3f} g")
        selected = select_stock(model, joint, target)
        if selected is None:
            print("  No stock meets the target")
        else:
            print(f"  Stock: {selected.material_id}  {selected.thickness_mm:g} mm"
                  f"  {selected.mass_g:g} g")


if __name__ == "__main__":
    main()
