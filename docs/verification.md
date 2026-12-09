# Verification record

**Release candidate:** synthetic-data candidate
**Recorded:** 2026-12-09 (Asia/Shanghai)
**Base:** `origin/main` at `4176b1d` (PR #10 merged), branch `codex/synthetic-release-candidate`
**Environment:** Windows, PowerShell, Python 3.14.6, FreeCAD 1.1.4 (Python 3.11.14), CalculiX 2.22

Earlier verification records (2026-11-27 to 2026-12-08) are preserved in Git history
through commit `4176b1d`. They describe milestones that used manufacturer datasheet
values and published measurements. Those records and readings were replaced on
2026-12-09; the history was not rewritten.

## Synthetic data replacement

| Item | Before | Now |
| --- | --- | --- |
| `materials_catalog.json` | 5 records citing VTECH, Hydro, Hulamin | `SYN-AL-A` to `SYN-AL-E`, invented values, no URLs |
| `test_catalog.json` | `TEST-5052-H32`, 193 MPa, VTECH note | `TEST-SYN-AL`, 180 MPa, synthetic note |
| Catalog-backed cases | `support_arm_6061_t6_extrusion.json`, `support_arm_5052_h32_sheet.json`, `support_arm_6061_t6_10mm.json` | `support_arm_synthetic_extrusion.json`, `support_arm_synthetic_sheet.json`, `support_arm_withheld_10mm.json` |
| Cantilever comparison | published specimen (18.99 x 3.08 mm, 69 GPa, readings 4.34-7.69 mm) | invented specimen (20 x 3 mm, 70 GPa, baseline 2.50 mm, readings 3.37-6.77 mm) |
| Comparison files | `published_comparison.py`, `measured-comparison.md`, `published-load-deflection.svg/.png` | `synthetic_comparison.py`, `synthetic-comparison.md`, `synthetic-load-deflection.svg/.png` |
| Worked selection doc | `6061-t6-extrusion-selection.md` | `synthetic-extrusion-selection.md` |
| Worked report example | `support_arm_6061_t6_extrusion.report.md` | `support_arm_synthetic_extrusion.report.md` |

`TEST-SYN-AL` keeps the exact `(0, 3]` interval, so 3 mm is accepted (inclusive bound) and
3.001 mm is rejected. `THIRD_PARTY_NOTICES.md` now records that no third-party material is
bundled.

## Local checks

| Check | Result |
| --- | --- |
| Catalog boundary tests (`CatalogApplicabilityTests`) | 6 tests, `OK`, exit 0 |
| Full suite, checkout | `Ran 132 tests`, `OK (skipped=5)`, exit 0 |
| CAD export tests under FreeCAD 1.1.4's Python | 10 tests, `OK` |
| `git diff --check` | exit 0 |

The 5 skips are the FreeCAD-dependent geometry tests under the system interpreter.

CLI smoke checks:

| Case | Exit | Result |
| --- | ---: | --- |
| `support_arm_reference.json` | 0 | feasible, 4 mm, 21.6 g |
| `support_arm_material_choice.json` | 0 | feasible, 5 mm, 18 g |
| `support_arm_synthetic_extrusion.json` | 0 | feasible, 4 mm, 21.6 g |
| `support_arm_synthetic_sheet.json` | 0 | feasible, 4.7625 mm, 25.527 g |
| `support_arm_withheld_10mm.json` | 1 | no feasible candidate, `lacks_applicable_evidence` |

## Artifacts

Built with `python -m build`: wheel 40,900 B, sdist 163,955 B.

| Check | Result |
| --- | --- |
| Wheel contents | code, both synthetic catalogs, `dist-info/licenses/LICENSE` and `THIRD_PARTY_NOTICES.md`; no docs or benchmarks |
| Sdist contents | adds `cases/`, `docs/`, `benchmarks/`, tests and notices; no stale `6061`, `5052`, `published` or `measured-comparison` file names |
| Sdist test suite | `Ran 132 tests`, `OK (skipped=5)` |
| Wheel built from the extracted sdist | built successfully |
| Installed API, catalog and report smoke | `SYN-AL-B` at 4 mm |
| Installed CLI | feasible 4 mm, 21.6 g |
| Installed `metron-report` command | exit 0 |

The generated `metron.exe` launcher is blocked by this machine's Application Control
policy; `python -m metron` is the verified CLI entry point.

## What remains open

- The physical bench repeat (issue #5) is still awaiting equipment.
- The first public release is on hold until the maintainer lifts it; no tag or release was
  created.
