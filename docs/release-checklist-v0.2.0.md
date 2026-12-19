# Hephaistos v0.2.0 final release checklist

**Draft — publication on hold.** Maintainer approval remains unchecked.
This checklist tracks preparation for the [UQ release](release-notes/v0.2.0.md).
The release commit and distributable artifacts have yet to be selected.

## Evidence from merged main

Reviewed on 2026-12-12 at [3ee679d32ee0265ae1b8a428a7c86d1f6025b7a3](https://github.com/yermukhamed0777/Hephaistos/commit/3ee679d32ee0265ae1b8a428a7c86d1f6025b7a3),
the merge of [PR #17](https://github.com/yermukhamed0777/Hephaistos/pull/17).
The checked items below apply only to this baseline. It still identifies itself
as **0.1.0**. Its local test builds contain newer code than the published 0.1.0
artifacts and must never be distributed under that version.

- [x] Confirmed the [main CI run](https://github.com/yermukhamed0777/Hephaistos/actions/runs/48937802510)
  passed Python 3.10, Python 3.13 and Package. Gitar had no completed verdict
  on the final PR head and was optional. No Gitar approval is claimed.
- [x] Reran the checkout and extracted source distribution suites. Each ran
  147 tests with five optional FreeCAD skips and no failures. FreeCAD’s
  interpreter separately passed all 10 CAD tests.
- [x] Built a local wheel and source distribution. The wheel declares MIT and
  Python ≥3.10, has no runtime dependency entries, and contains both UQ modules,
  both catalogs and both license files. Cases, documentation, benchmarks and
  tests stay outside the wheel. The source distribution includes the UQ guide,
  example, regression tests and material-choice case, with no compiled bytecode.
- [x] Installed the baseline wheel into a fresh environment and ran the installed
  smoke checks outside the checkout. API, packaged catalog, CLI and Markdown
  report passed for the covered cases, including exit codes 0, 1 and 2.
- [x] Ran the installed UQ study from the extracted source. The stock choice
  was 5 mm LD at 18 g for 90% and 95%, then 5 mm AL at 27 g for 99%, 99.9%
  and 99.99%. Continuous LD thickness at 99% was 5.010304 mm.

## Candidate preparation

These items cover the v0.2.0 candidate branch. Final artifact verification
below must be repeated at the eventual release commit.

- [x] Reviewed the [release notes](release-notes/v0.2.0.md), UQ scope and
  [worked example](examples/uq_study.py). They distinguish synthetic inputs,
  independent uniform variation, inline-only UQ and the pending physical test.
  The case and result schemas remain at 1.0.
- [x] Set `pyproject.toml` and `metron/_version.py` to `0.2.0`. Regenerated
  the [worked Markdown report](examples/support_arm_synthetic_extrusion.report.md)
  and passed the renderer drift test. Only the tool version changed in the report.
- [x] Updated the candidate setup, notebook, JSON examples, Python API guide
  and roadmap. The separate README PyPI quickstart and pilot instructions
  intentionally target published v0.1.0 until a new release is available.
- [x] Extended the Package job’s installed-wheel smoke script to compare
  distribution, API, JSON and Markdown versions and check UQ selection at
  95% and 99%. The standard import must leave UQ unloaded.
- [ ] Merge reviewed release-preparation changes. Record the full final commit
  SHA and its successful CI run. Confirm Python 3.10, Python 3.13, Package and
  any newly required checks. Resolve outstanding review findings.

## Verify the final artifacts from that exact commit

- [ ] Use a clean checkout and empty output directory. Run
  `python -m unittest discover -s tests -t .`, the FreeCAD tests separately and
  `python -m build`. Repeat after any source change, including edits to
  documentation shipped in the source distribution.
- [ ] Inspect both archives for version 0.2.0, MIT license, notices, UQ code and
  catalogs. Check the source archive also includes both release documents, tests,
  cases and worked examples. Exclude caches, local verification files and PDFs.
- [ ] Extract the source archive, rerun the suite there and build a wheel from
  it. Install the exact candidate wheel into a new environment. From outside the
  checkout, verify distribution, Python and report versions agree. Confirm that
  importing Metron alone does not load UQ or require scientific packages.
- [ ] Follow the [Package job](https://github.com/yermukhamed0777/Hephaistos/blob/main/.github/workflows/ci.yml) (repository-only; not in the sdist) to run
  `scripts/smoke_installed.py` from the checkout against the extracted cases.
  Verify the reference 4 mm / 21.6 g result, withheld evidence and invalid input.
  Run the worked UQ study with the installed interpreter and compare with the
  baseline decisions above. Verify catalog-backed UQ requests are rejected.
- [ ] Run `python -m twine check --strict` on both named candidate files. Record
  the final commit, CI link, byte sizes and SHA-256 hashes in a separate local
  handoff so this tracked checklist does not change the verified source archive.

| Expected artifact | Size | SHA-256 |
| --- | --- | --- |
| `hephaistos_metron-0.2.0-py3-none-any.whl` | Pending | Pending |
| `hephaistos_metron-0.2.0.tar.gz` | Pending | Pending |

## Publication gate

- [ ] Recheck the intended commit, both hashes, GitHub tag and release state,
  PyPI project access and version availability using read-only queries. Review
  the public release body with commit-pinned links.
- [ ] **Explicit maintainer approval to publish v0.2.0.** Until approved, stop
  before creating or pushing a tag, creating a GitHub Release or draft, or
  uploading files to PyPI, TestPyPI or another public destination.

## Separate physical evidence track

- [ ] **Pending equipment.** Leave [issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5)
  open. Follow the [bench procedure](../benchmarks/cantilever/bench-procedure.md)
  when equipment is available. Record specimen provenance, actual dimensions,
  raw three-cycle load and unload readings, drift, hysteresis and slope comparisons.
  This is required before claiming physical stiffness validation. It is outside
  the computational release gate and cannot establish tail reliability.
