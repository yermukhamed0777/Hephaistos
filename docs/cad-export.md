# CAD and STEP export

`hephaistos.cad` selects the lightest qualifying Metron candidate and exports it as an
editable parametric FreeCAD document (`.FCStd`) and a STEP file (`.step`).

## Command

Run from the repository root with FreeCAD's bundled Python:

```powershell
$freecadBin = 'C:\Program Files\FreeCAD 1.1\bin'
& "$freecadBin\python.exe" -B -m hephaistos.cad `
  .\cases\support_arm_reference.json `
  --output .\cad-output
```

With a catalog-backed case, pass the catalog explicitly:

```powershell
& "$freecadBin\python.exe" -B -m hephaistos.cad `
  .\cases\support_arm_6061_t6_extrusion.json `
  --catalog .\metron\data\materials_catalog.json `
  --output .\cad-output
```

Expected output:

```text
Wrote ...\cad-output\support-arm-reference.FCStd
Wrote ...\cad-output\support-arm-reference.step
```

FreeCAD is a desktop application with its own Python; it is not a pip dependency of
Hephaistos. The Metron CLI and the `hephaistos.Metron` API work without it. After
`pip install .` the `metron-export` console script exists, but it only works in an
interpreter where FreeCAD can be imported.

## Options and exit codes

| Option | Meaning |
|---|---|
| `CASE_FILE` | A validated Metron JSON case. |
| `--catalog PATH` | Material catalog; required when a material sets `catalog_id`. |
| `-o`, `--output DIR` | Output directory (default `cad-output`). |

| Exit | Meaning |
|---:|---|
| `0` | Both files written. |
| `1` | No candidate qualified. A clear error is printed and neither file is created. |
| `2` | Invalid case or catalog, or FreeCAD is not available in this interpreter. |

## Geometry

The selected candidate becomes one `Part::Box` named `Arm` in a parametric document:

- `Length` = case span (x, mm),
- `Width` = case width (y, mm),
- `Height` = selected stock thickness (z, mm), the bending direction under Metron's
  downward tip-load convention.

Edit any of these in FreeCAD and recompute; the solid follows. File names use the case ID
with unsafe characters replaced.

## Verified results

FreeCAD 1.1.4, CalculiX 2.22, 2026-12-08:

| Check | Result |
|---|---|
| Reference case `.FCStd` | 1 valid solid, bounding box 100 × 20 × 4 mm, volume 8000 mm³ |
| Edit thickness to 5 mm and recompute | Volume 10000 mm³, z extent 5 mm |
| STEP reimport | 1 valid solid, bounding box 100 × 20 × 4 mm, volume 8000 mm³ |
| Withheld 10 mm 6061-T6 case | Exit `1`, `lacks_applicable_evidence`, output directory not created |
| Catalog-backed case without `--catalog` | Exit `2`, `catalog_required` |

`tests/test_cad_export.py` automates these checks. The FreeCAD geometry tests skip when
the interpreter cannot import FreeCAD; run the file with FreeCAD's Python to execute them.
The `benchmarks/cantilever` mesh study uses the same `build_arm_document` helper and still
reproduces its recorded results.
