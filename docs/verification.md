# Verification record

**Release candidate:** synthetic-data candidate
**Recorded:** 2026-12-09 (Asia/Shanghai)
**Base:** `origin/main` at `4176b1d` (PR #10 merged), on a feature branch since merged and deleted
**Environment:** Windows, PowerShell, Python 3.14.6, FreeCAD 1.1.4 (Python 3.11.14), CalculiX 2.22

Earlier verification records (2026-11-27 to 2026-12-08) are preserved in Git history
through commit `4176b1d`. They describe milestones that used manufacturer datasheet
values and published measurements. Those records and readings were replaced on
2026-12-09; the history was not rewritten.

## Installed-wheel portability verification (PR #21)

**Scope:** the development-source wheel, not the published 0.2.0 wheel. The
published `hephaistos-metron` 0.2.0 wheel does not contain `metron.envelope`;
the merged development source does. This section records the PR's installed-wheel
coverage without changing that artifact boundary.

| Check | Result |
| --- | --- |
| Source unit suite | `Ran 160 tests`, `OK (skipped=7)`, exit 0; 7 skips = 5 optional FreeCAD skips plus 2 portability tests that skip when run from the source checkout without an installed wheel |
| Fresh wheel build | `hephaistos_metron-0.2.0-py3-none-any.whl` built from the development checkout |
| Clean virtual-environment install | wheel installed with `pip`; `python -m pip check` exit 0 |
| Installed-package smoke | ran the checkout’s `scripts/smoke_installed.py` from outside the checkout against the installed wheel; API, catalog, Markdown, selection, withheld and UQ checks pass |
| Import provenance | `hephaistos`, `metron` and `metron.envelope` resolve under the installed site-packages; the checkout is not imported |
| Load envelope CLI | `python -I -m metron.envelope cases/support_arm_reference.json` exit 0; CSV parses; 3 stock rows; 4 mm mass 21.6 g, deflection limit 11.2 N, yield limit 40 N, reserve 1.12, governing `deflection` |
| Withheld envelope case | exit 2, empty stdout, clear diagnostic, no partial CSV |
| Portable CLI regression | temporary `run ä space` directory, LF/CRLF JSON input files, Unicode material `SYN-ÅL-01`, Markdown report and installed imports; 2 tests pass in the installed-wheel helper with 0 skips |
| Windows/macOS installed-wheel CI | configured in `.github/workflows/ci.yml` (`portability` job, Python 3.13); the corrected re-run and counts are recorded in PR #21 |

The helper builds a fresh wheel in a temporary subdirectory, preserving existing
files in the output directory. It installs the wheel in a clean virtual environment
and runs the checks outside the checkout.
The portability suite runs through `run_portability_tests.py`, which uses structured
unittest results and fails on zero-test, skipped, failed or erroring runs. It does
not install the published PyPI 0.2.0 package. The existing Ubuntu test matrix and
package job are otherwise unchanged; the package job's installed smoke now also
imports `metron.envelope`, so a development wheel built from the sdist is checked
for that module too.

Ubuntu runs the source suite on Python 3.10 and 3.13. The Windows and macOS
jobs use Python 3.13. In [run 50010149712](https://github.com/yermukhamed0777/Hephaistos/actions/runs/50010149712)
each hosted platform ran both installed tests with zero skips, failures or errors.
The 132-test results below refer to the earlier synthetic-data release candidate.

## Deterministic catalog modulus and density resolution (PR #24)

**Scope:** the development source wheel built from this branch, not the published
0.2.0 wheel. Base: `origin/main` at
`58635dbeef13c68fce00c25e4436b8829e02819d` (PR #23 merged), on branch
`codex/deterministic-catalog-properties`. Environment: Windows, PowerShell,
Python 3.14.9. All synthetic fixtures below are invented teaching data, not
material data.

| Check | Result |
| --- | --- |
| Source unit suite | `Ran 194 tests`, `OK (skipped=7)`, exit 0; 7 skips = 5 optional FreeCAD skips plus 2 portability tests that skip when run from the source checkout without an installed wheel |
| Focused regression file | `python -m unittest tests.test_catalog_resolution` → `Ran 34 tests`, `OK`, exit 0 |
| Before-fix reproduction | Synthetic copies of `SYN-AL-B`: modulus `[35, 70]` GPa selected 5 mm / 27.0 g, `[70, 35]` selected 4 mm / 21.6 g; density `[2700, 3000]` kg/m³ gave 21.6 g, `[3000, 2700]` gave 24.0 g; absent modulus and density rows kept the inline 4 mm / 21.6 g |
| Review regressions | Multiple malformed rows give the same diagnostic across permutations. A modulus overflowing in Pa produces `invalid_catalog`. |
| After-fix reproduction | Both modulus permutations and both density permutations raise `CatalogResolutionError` at the first candidate; no selection is produced; the untouched catalog and the absent-row fallback are unchanged at 4 mm / 21.6 g |
| `git diff --check` | exit 0 |
| Wheel and sdist | `python -m build`: wheel and sdist, built in a temporary output directory |
| Fresh virtual-environment install | wheel installed with `pip` outside the checkout; `python -m pip check` exit 0; `hephaistos` and `metron` resolve under the virtual environment's `site-packages`, not the checkout |
| Installed-wheel API checks | Reference 4 mm / 21.6 g with deflection 0.446429 mm, stress 18.75 MPa, safety factor 8; extrusion case 4 mm / 21.6 g; unique 100 GPa modulus row 0.3125 mm deflection; unique 3000 kg/m³ density row 24 g; withheld 10 mm case still `lacks_applicable_evidence` |
| Installed-wheel ambiguity checks | Ambiguous modulus and ambiguous density both raise `CaseValidationError` with code `invalid_catalog` and path naming the material and property; both diagnostic texts are identical across row permutations; the installed CLI exits 2 with `invalid_input`, `invalid_catalog`, empty stderr and the same message as the API |
| Installed-wheel CLI parity | Reference and extrusion reports match the API byte-for-byte; missing catalog still exits 2 with `catalog_required`; withheld 10 mm still exits 1 |
| Installed-wheel Markdown report | `render_markdown` and `python -m metron.report_markdown` render the valid extrusion result |
| Sdist test suite | Extracted sdist: `Ran 194 tests`, `OK (skipped=7)` |
| Portable wheel helper | `python scripts/verify_portable_wheel.py` → installed import paths, smoke, envelope and 2 portable CLI tests pass with 0 skips |

The published PyPI 0.2.0 wheel does not contain this change; these checks refer
only to the wheel built from this branch.

## Synthetic data replacement

| Item | Before | Now |
| --- | --- | --- |
| `materials_catalog.json` | 5 records citing VTECH, Hydro, Hulamin | `SYN-AL-A` to `SYN-AL-E`, invented values, no URLs |
| `test_catalog.json` | Manufacturer-derived yield value in the former boundary-test fixture | `TEST-SYN-AL`, 180 MPa, synthetic note |
| Catalog-backed cases | Alloy-named case files backed by manufacturer records | `support_arm_synthetic_extrusion.json`, `support_arm_synthetic_sheet.json`, `support_arm_withheld_10mm.json` |
| Cantilever comparison | Published specimen properties and dial-indicator readings | Invented specimen (20 x 3 mm, 70 GPa, baseline 2.50 mm, readings 3.37-6.77 mm) |
| Comparison files | `published_comparison.py`, `measured-comparison.md`, `published-load-deflection.svg/.png` | `synthetic_comparison.py`, `synthetic-comparison.md`, `synthetic-load-deflection.svg/.png` |
| Worked selection doc | `6061-t6-extrusion-selection.md` | `synthetic-extrusion-selection.md` |
| Worked report example | `support_arm_6061_t6_extrusion.report.md` | `support_arm_synthetic_extrusion.report.md` |

`TEST-SYN-AL` keeps the exact `(0, 3]` interval, so 3 mm is accepted (inclusive bound) and
3.001 mm is rejected. `THIRD_PARTY_NOTICES.md` now records that no third-party material is
bundled.

## Historical local checks (2026-12-09)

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

## Historical artifacts (2026-12-09)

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

## Open items at the time of the 2026-12-09 checks

- The physical bench repeat (issue #5) is still awaiting equipment.
- The first public release is on hold until the maintainer lifts it; no tag or release was
  created.

## v0.3.0 preliminary verification — historical record

**Status:** preliminary candidate verification on `codex/next-maintenance-release`,
based on `main` at the PR #25 merge. The candidate branch declared version `0.3.0`;
the PR #25 baseline declared `0.2.0`. These results were preliminary and did not
constitute verification of a committed release artifact. v0.3.0 has since been
published at tag `v0.3.0` (`7c1c689`, 2026-12-21); this section is retained as a
historical record of the preliminary checks.

| Check | Preliminary result |
| --- | --- |
| Source suite | `Ran 194 tests`, `OK (skipped=7)`, exit 0; 187 passed, 7 skipped (5 optional FreeCAD, 2 source-checkout portability) |
| Focused catalog and envelope regression | 45 tests passed |
| Catalog compatibility scenarios | 21 scenarios passed |
| Independent engineering comparisons | 23 comparisons passed |
| Maximum recorded relative error | approximately `2.27e-16` |
| Installed-wheel verification | passed, including clean-environment installs and import paths |
| Preliminary Twine strict checks | passed for the wheel and sdist |
| FreeCAD verification | bundled FreeCAD interpreter: 10 CAD tests passed, 0 skipped; standard Python: 5 optional FreeCAD tests skipped |

Reference case: 4 mm stock, 21.6 g, 0.4464285714 mm tip deflection, 18.75 MPa
bending stress, yield safety factor 8, governed by tip deflection.

Load envelope: 11.2 N deflection limit, 40 N yield limit, 1.12 load reserve
ratio, governed by deflection.

At the time of these preliminary checks, final committed-artifact verification
was pending the candidate commit, rebuild, and review. No private
paths or preliminary artifact hashes are included in this record.

Physical validation remains pending under issue #5 and is separate from these
software checks.
