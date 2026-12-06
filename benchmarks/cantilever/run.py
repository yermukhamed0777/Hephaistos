"""Generate a FreeCAD solid and run a mesh study with CalculiX."""

import argparse
import csv
import json
import math
import os
from pathlib import Path
import re
import subprocess


REFERENCE_CASE = Path(__file__).resolve().parents[2] / "cases/support_arm_reference.json"
THICKNESS_MM = 4.0
POISSON_RATIO = 0.33
MESHES = ((20, 4, 2), (40, 8, 4), (80, 16, 8))


def save_cad(output, length, width):
    import FreeCAD
    import Part  # Registers the Part::Box document type.

    document = FreeCAD.newDocument("MetronCantilever")
    arm = document.addObject("Part::Box", "Arm")
    arm.Label = "Support arm (4 mm reference)"
    arm.Length = length
    arm.Width = width
    arm.Height = THICKNESS_MM
    document.recompute()
    expected_volume = length * width * THICKNESS_MM
    if not arm.Shape.isValid() or not math.isclose(arm.Shape.Volume, expected_volume):
        raise RuntimeError("FreeCAD did not produce the expected solid.")
    document.saveAs(str(output / "reference-arm.FCStd"))
    FreeCAD.closeDocument(document.Name)


def write_deck(path, mesh, length, width, force, modulus):
    nx, ny, nz = mesh

    def node(i, j, k):
        return 1 + i + (nx + 1) * (j + (ny + 1) * k)

    with path.open("w", encoding="ascii") as deck:
        print("*NODE", file=deck)
        for k in range(nz + 1):
            for j in range(ny + 1):
                for i in range(nx + 1):
                    print(f"{node(i, j, k)},{length * i / nx:.12g},{width * j / ny:.12g},"
                          f"{THICKNESS_MM * k / nz:.12g}", file=deck)

        print("*ELEMENT,TYPE=C3D8I,ELSET=ARM", file=deck)
        element = 0
        for k in range(nz):
            for j in range(ny):
                for i in range(nx):
                    element += 1
                    lower = (node(i, j, k), node(i + 1, j, k),
                             node(i + 1, j + 1, k), node(i, j + 1, k))
                    upper = tuple(n + (nx + 1) * (ny + 1) for n in lower)
                    print(",".join(map(str, (element, *lower, *upper))), file=deck)

        print("*NSET,NSET=FIXED", file=deck)
        for k in range(nz + 1):
            for j in range(ny + 1):
                print(node(0, j, k), file=deck)
        print("*NSET,NSET=TIP", node(nx, ny // 2, nz // 2), sep="\n", file=deck)
        print("*BOUNDARY\nFIXED,1,3\n*MATERIAL,NAME=TEACHING\n*ELASTIC", file=deck)
        print(f"{modulus},{POISSON_RATIO}", file=deck)
        print("*SOLID SECTION,ELSET=ARM,MATERIAL=TEACHING\n*STEP\n*STATIC\n*CLOAD", file=deck)

        # A uniform face traction gives each corner one quarter of its face's load.
        face_force = -force / (ny * nz)
        for k in range(nz + 1):
            for j in range(ny + 1):
                adjacent_faces = (1 if j in (0, ny) else 2) * (1 if k in (0, nz) else 2)
                print(f"{node(nx, j, k)},3,{face_force * adjacent_faces / 4:.14g}", file=deck)

        print("*NODE PRINT,NSET=TIP\nU\n*NODE PRINT,NSET=FIXED,TOTALS=ONLY\nRF"
              "\n*NODE FILE\nU\n*EL FILE\nS\n*END STEP", file=deck)


def solve(solver, directory, mesh, length, width, force, modulus):
    directory.mkdir()
    write_deck(directory / "arm.inp", mesh, length, width, force, modulus)
    with (directory / "solver.log").open("w", encoding="utf-8") as log:
        subprocess.run([str(solver), "-i", "arm"], cwd=directory, stdout=log,
                       stderr=subprocess.STDOUT, check=True, timeout=120,
                       env={**os.environ, "OMP_NUM_THREADS": "1"})
    if "Job finished" not in (directory / "solver.log").read_text(errors="replace"):
        raise RuntimeError(f"CalculiX did not finish. See {directory / 'solver.log'}")
    data = (directory / "arm.dat").read_text()
    displacement = re.search(r"displacements.*\n\s*\n\s*\d+\s+([^\n]+)", data)
    reaction = re.search(r"total force.*\n\s*\n\s*([^\n]+)", data)
    if displacement is None or reaction is None:
        raise RuntimeError(f"Expected displacement and reaction records in {directory / 'arm.dat'}")
    return float(displacement[1].split()[2]), float(reaction[1].split()[2])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ccx", type=Path, required=True, help="CalculiX executable")
    parser.add_argument("output", type=Path, help="New directory for model and solver results")
    args = parser.parse_args()
    output = args.output.resolve()
    solver = args.ccx.resolve(strict=True)
    case = json.loads(REFERENCE_CASE.read_text(encoding="utf-8"))
    length = case["beam"]["length_mm"]
    width = case["beam"]["width_mm"]
    force = case["beam"]["tip_force_n"]
    modulus = case["materials"][0]["elastic_modulus_gpa"] * 1_000
    beam_tip = 4 * force * length**3 / (modulus * width * THICKNESS_MM**3)

    output.mkdir(parents=True)
    save_cad(output, length, width)
    rows = []
    for mesh in MESHES:
        mesh_name = "x".join(map(str, mesh))
        tip_z, reaction_z = solve(solver, output / mesh_name, mesh, length, width, force, modulus)
        if tip_z >= 0 or not math.isclose(reaction_z, force, rel_tol=1e-6):
            raise RuntimeError(f"Unexpected tip direction or support reaction for {mesh_name}.")
        difference = 100 * (-tip_z / beam_tip - 1)
        rows.append((mesh_name, math.prod(mesh), -tip_z, reaction_z,
                     f"{beam_tip:.9f}", f"{difference:.6f}"))

    with (output / "mesh-study.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("mesh", "elements", "tip_deflection_mm", "support_reaction_z_n",
                         "beam_tip_deflection_mm", "difference_percent"))
        writer.writerows(rows)


if __name__ == "__main__":
    main()
