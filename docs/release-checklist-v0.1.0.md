# Hephaistos v0.1.0 release checklist

Historical pre-release review. v0.1.0 subsequently shipped on December 9, 2026. See the [release notes](release-notes/v0.1.0.md).

**Reviewed commit:** `2b5087f5574c0e545cc95ca4959e6de134771730` (the PR #11
merge; the tree is identical to the reviewed PR head `4234127`).

Evidence labels:

- **Reran** - executed during this review on 2026-12-09.
- **Prior** - recorded earlier on the same tree, not repeated.
- **Pending** - not done; required before the related claim, not for this scoped release.
- **Not done** - required before publication.
- **Unchecked** - needs a maintainer decision.

| # | Item | Status | Evidence |
| ---: | --- | --- | --- |
| 1 | Version metadata is `0.1.0` | Reran | `pyproject.toml` `version = "0.1.0"`; `metron/_version.py` `__version__ = "0.1.0"` |
| 2 | License metadata is MIT and consistent | Reran | `pyproject.toml` `license = "MIT"` with `license-files`; `LICENSE` (1,080 B); the wheel declares `License-Expression: MIT` (Prior) |
| 3 | Wheel contents | Reran | Re-inspected the archive built from the identical tree: 40,900 B, 23 files; code, both synthetic catalogs, `dist-info/licenses/LICENSE` and `THIRD_PARTY_NOTICES.md`; no docs or benchmarks |
| 4 | Sdist contents | Reran | Re-inspected: 156,077 B, 61 files; includes `docs/`, `cases/`, `benchmarks/`, tests, notices; no PDFs, no stale `6061`/`5052`/`published` file names |
| 5 | Tests from the extracted sdist | Reran | `python -m unittest discover -s tests -t .` in the extracted sdist: `Ran 132 tests`, `OK (skipped=5)` |
| 6 | Tests from the checkout | Reran | Same command at `2b5087f`: `Ran 132 tests`, `OK (skipped=5)`, exit 0 |
| 7 | Installed API and packaged catalog | Reran | Fresh venv with the wheel built from the sdist: `scripts/smoke_installed.py` -> `SYN-AL-B at 4 mm`, exit 0 |
| 8 | Installed CLI | Reran | `python -m metron case.json --catalog <packaged> --compact` -> `feasible 4 21.6` |
| 9 | Installed Markdown report | Reran | `python -m metron.report_markdown result.json -o report.md` -> exit 0 |
| 10 | CI on the reviewed commit | Reran | `gh run list --branch main`: `tests` workflow run at `2b5087f` is **success**; PR #11 head checks passed Package, Python 3.10 and Python 3.13 |
| 11 | Documented FreeCAD checks | Reran | FreeCAD 1.1.4 Python: `python -m unittest tests.test_cad_export` -> 10 tests, `OK` |
| 12 | `git diff --check` | Reran | Exit 0; the branch diff contains only the two release draft documents |
| 13 | Three-cycle physical bench test | Pending | [Issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5); procedure in `benchmarks/cantilever/bench-procedure.md`; no in-house measurement exists. Required before claiming physical validation of the Hephaistos arm; not a gate for v0.1.0 as scoped |
| 14 | Maintainer approval to publish | Unchecked | - |
| 15 | Artifacts rebuilt from the final release commit | Not done | Required only if these drafts are merged before publication, because the sdist includes `docs/`. The checks above cover the previously reviewed tree, not a final release commit |
| 16 | Documented quick start reproduces | Reran | `python -m metron .\cases\support_arm_reference.json` -> exit 0, `feasible`, 4 mm, 21.6 g (inline material, no catalog) |
| 17 | Withheld evidence behavior | Reran | With catalog: exit 1, no selection, `lacks_applicable_evidence`. Without catalog: exit 2, `catalog_required` |

## Notes and open issues

- The 5 skipped tests are the FreeCAD-dependent geometry tests under the system
  interpreter. They pass under FreeCAD's Python (item 11).
- The `metron.exe` launcher is blocked by this machine's Application Control policy;
  `python -m metron` is the verified entry point, which the release notes state.
- The bench test (item 13) is pending. It is required before claiming physical validation
  of the Hephaistos arm, but it does not gate v0.1.0 as scoped: the release describes the
  cantilever comparison as a synthetic workflow demonstration, the CalculiX results as
  simulation, and the physical test as pending.
- If these drafts are merged before publication, rebuild and inspect the wheel and sdist
  from the final release commit (item 15) before publishing, because the sdist includes
  `docs/`.
- Before publication: maintainer approval (item 14) remains the publication gate.
- At the time of this review, the tag, GitHub Release and PyPI upload were still pending.
