# v0.3.0 release checklist — draft candidate

**DRAFT — RELEASE CANDIDATE — PUBLICATION ON HOLD**

Candidate prepared: 2026-12-18
Base: `2d601492a2d3cf8c7400d68c67a47c7cd2b63dae` (PR #25 merged)
Branch: `codex/next-maintenance-release`
Candidate artifacts are pre-merge and are **not** final release hashes.

This checklist distinguishes candidate verification from final release
verification. Final gates remain unchecked and must not be marked complete by
this draft.

## A. Source and version integrity

- [x] Isolated worktree inspected; historical primary checkout untouched.
- [x] Candidate branch `codex/next-maintenance-release`; release edits isolated in this worktree.
- [x] Verified base commit `2d601492a2d3cf8c7400d68c67a47c7cd2b63dae`.
- [x] `pyproject.toml` and `metron/_version.py` both declare `0.3.0`.
- [x] `metron --version` reports `0.3.0` from the candidate source.
- [x] No unrelated source or fixture changes identified; release-only edits isolated for review.
- [x] Result/case schema versions remain `1.0` unless a schema change is documented.
- [ ] Full diff reviewed and `git diff --check` clean.
- [ ] Final release-commit hash recorded after all edits.

## B. Engineering correctness

- [x] Reference acceptance case: 4 mm / 21.6 g, 0.4464285714 mm deflection,
      18.75 MPa stress, yield safety factor 8, governing tip deflection.
- [x] Catalog ambiguity regression: modulus `[35,70]` and `[70,35]` both
      `invalid_catalog`; density `[2700,3000]` and `[3000,2700]` both
      `invalid_catalog`; equal duplicate modulus `[70,70]` rejected.
- [x] Overlapping thickness intervals rejected with `invalid_catalog`.
- [x] Inclusive/exclusive boundary: unique `[0,6.3)` / `[6.3,10)` plus yield
      `(0,6.3]` selects 6.3 mm / 34.02 g; overlapping boundary rejects.
- [x] Missing optional-property fallback preserved: missing density selects
      4 mm / 21.6 g using the documented inline path.
- [x] Missing applicable yield evidence remains `no_feasible_candidate` with
      `lacks_applicable_evidence`, CLI exit 1.
- [x] Missing catalog path and malformed catalog JSON remain `invalid_input` /
      `invalid_catalog`, CLI exit 2.
- [x] Null, non-finite and modulus-overflow records rejected deterministically.
- [x] UQ regression tests pass; published 0.2.0 UQ behavior remains available.
- [x] Load-envelope CLI/CSV behavior checked: reference envelope, reserve 1.12,
      governing `deflection`; withheld case exits 2 with no partial CSV.
- [x] Known limitations documented: synthetic fixtures, pre-1.0, optional
      FreeCAD/CalculiX external, envelope teaching-only, physical validation pending.

## C. Automated testing

- [x] Focused catalog-resolution regression suite passes.
- [x] Full source suite: `Ran 194 tests`, `OK (skipped=7)`, exit 0; 187 passed,
      7 skipped (5 optional FreeCAD + 2 source-checkout portability skips).
- [x] Extracted-sdist full suite: `Ran 194 tests`, `OK (skipped=7)`, exit 0.
- [x] Clean-wheel installed smoke and portability checks pass; installed
      `metron.envelope` resolves under site-packages; `pip check` clean.
- [x] Portable wheel helper: 2/2 installed portability tests, 0 skips; envelope
      3 stock rows, 4 mm / 21.6 g, limits 11.2 N / 40 N, reserve 1.12,
      governing `deflection`; withheld case exit 2 with empty stdout.
- [x] Standalone robotics example remains pinned to published `0.2.0` and its
      reproducibility job is unchanged.
- [x] FreeCAD verification: bundled interpreter ran 10 CAD tests, zero skipped; standard Python skips five optional FreeCAD tests.
- [ ] GitHub Actions matrix and standalone-example job results recorded.

## D. Documentation

- [x] Release notes created with draft/publication-on-hold marking.
- [x] Release checklist created and version-matched.
- [x] README still documents the working published `0.2.0` install path.
- [x] Candidate 0.3.0 is labeled unreleased; no PyPI command presented as available.
- [x] Release-availability matrix updated with candidate and PR #25 baseline.
- [x] JSON contract examples use `tool_version` `0.3.0`; schema remains `1.0`.
- [x] Relative links, anchors and version-specific references reviewed.
- [x] Synthetic-data and simulation-vs-measurement disclaimers preserved.
- [x] Security reporting guidance preserved.

## E. Packaging

- [x] Wheel and sdist built in a new temporary output directory.
- [x] Distribution name and candidate version inspected (`hephaistos-metron 0.3.0`).
- [x] `Requires-Python` (`>=3.10`) and MIT license metadata inspected.
- [x] `LICENSE` and `THIRD_PARTY_NOTICES.md` included.
- [x] Expected package modules and both synthetic catalogs included, including
      `metron/envelope.py`.
- [x] Expected documentation in sdist; no private verification dirs, pilot
      participant records, credentials, unrelated build products or source PDFs.
- [x] Extracted sdist tested (`194` run, `OK (skipped=7)`); wheel rebuilt from
      the extracted sdist; per-file contents identical to the directly built wheel.
- [x] Clean virtual-environment install and `python -m pip check` pass.
- [x] Installed API/CLI/report/envelope smoke checks pass; installed paths are
      under site-packages, not the checkout.
- [x] `python -m twine check --strict <wheel> <sdist>` passes for both.

## F. Final release gates (all pending)

- [ ] Final PR review by Codex/engineering owner.
- [ ] Merge into `main` (not performed by this draft).
- [ ] Final post-merge CI.
- [ ] Final release-commit verification.
- [ ] Rebuild from the approved final release commit.
- [ ] Final artifact hashes and provenance.
- [ ] Explicit maintainer publication approval.
- [ ] Git tag (not created).
- [ ] GitHub Release (not created; a draft Release is also unauthorized).
- [ ] PyPI upload (not performed; no credentials requested).
- [ ] Post-publication installation and hash verification.

Physical validation under issue #5 remains pending and is separate from every
software-release check above.