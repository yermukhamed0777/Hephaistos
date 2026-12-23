# v0.4.0 release checklist — draft candidate

**DRAFT — RELEASE CANDIDATE — PUBLICATION ON HOLD**

Candidate prepared: 2026-12-23
Base: `4129546` (branch point on `main`)
Branch: `feat/envelope-diagnostics-v040`
Candidate artifacts are pre-merge and are **not** final release hashes.

This checklist distinguishes candidate verification from final release verification. Final gates
remain unchecked and must not be marked complete by this draft. Nothing below authorizes a merge,
tag, GitHub Release or PyPI upload.

## A. Source and version integrity

- [x] Branch `feat/envelope-diagnostics-v040`; base commit `4129546` verified.
- [x] `pyproject.toml` and `metron/_version.py` both declare `0.4.0`.
- [x] `python -m metron --version` reports `metron 0.4.0` from the candidate source.
- [x] Result and case schema versions remain `1.0`; only the distribution version advances.
- [x] `git diff --check` clean at every candidate commit.
- [x] Working tree clean after the candidate commits; no generated artifacts or `.verify/`
      content entered the index.
- [x] Published-v0.3.0 records (`docs/release-notes/v0.3.0.md`, `docs/release-checklist-v0.3.0.md`,
      the `## v0.3.0 — published` changelog section) left factually intact.
- [ ] Full diff reviewed and approved by the engineering owner.
- [ ] Final release-commit hash recorded after approval.

## B. Engineering correctness

- [x] Reference acceptance case unchanged: 4 mm / 21.6 g, 0.4464285714 mm deflection,
      18.75 MPa stress, yield safety factor 8, governing tip deflection.
- [x] Envelope reference case: deflection limit 11.2 N, yield limit 40 N, reserve 1.12,
      governing `deflection` at 4 mm; 3 mm and 5 mm rows 4.725 N / 22.5 N and 21.875 N / 62.5 N.
- [x] Catalog-backed envelope resolves through the validated `--catalog` path.
- [x] Withheld 10 mm case with catalog: `null` yield and governing limits, `lacks_applicable_evidence`,
      `--envelope` exit 1, CSV exit 2, `--json` exit 0 with the withheld payload.
- [x] Model-validity diagnostics rendered in JSON and in the Markdown report for inline and
      catalog-backed cases; values do not alter pass/fail or the selection.
- [x] Yield-validity warning states the yield-load basis rather than the applied-load `delta/L`;
      a committed synthetic fixture triggers the warning through the real solver end to end.
- [x] Windows newline determinism: redirected stdout and `-o` both emit LF and identical bytes.
- [x] JSON stdout determinism: all three JSON routes emit LF-only bytes, and captured stdout equals
      redirected stdout for each route.
- [x] `--json` matches `envelope_dict(case, catalog)` for inline and catalog-backed withheld cases.
      A missing required catalog gives exit 2, a diagnostic on stderr and empty stdout.
- [x] Known limitations documented: synthetic fixtures, pre-1.0, educational linear-static model,
      envelope teaching-only, physical validation pending.

## C. Automated testing

- [x] Full source suite: `Ran 261 tests`, `OK (skipped=7)`, exit 0. The seven skips are the
      five optional FreeCAD tests and the two source-checkout portability skips.
- [x] Golden-report parity via `-o`: byte-identical to the committed report.
- [x] Golden-report parity via redirected stdout: byte-identical to the committed report.
- [x] Golden report size confirmed: 10,116 UTF-8 bytes = 10,107 characters.
- [x] Regression tests added for the CRLF defect (Windows-style stream and redirected-stdout
      versus `-o`) and for the `--json` envelope route.
- [ ] GitHub Actions matrix results recorded.
- [x] Extracted-sdist suite run for this candidate: `Ran 261 tests`, `OK (skipped=7)` from the
      extracted sdist outside the checkout; wheel rebuilt from the sdist, 27 entries, packaged
      `metron/_stdout.py` present, metadata `hephaistos-metron` 0.4.0.

## D. Documentation

- [x] Draft release notes created with the publication-on-hold banner.
- [x] Draft release checklist created and version-matched.
- [x] README points to the draft notes and still states published availability is 0.3.0.
- [x] `docs/json-contract.md` documents the `--json` envelope route and its exit codes.
- [x] `docs/markdown-report.md` states the LF-only guarantee for both routes.
- [x] Unreleased-v0.4.0 statements kept separate from published-v0.3.0 statements.
- [x] Synthetic-data and simulation-versus-measurement disclaimers preserved.
- [x] All 34 relative Markdown links resolved locally: `README.md` (27), `docs/roadmap.md` (7),
      `docs/release-notes/v0.4.0.md` (0) and `docs/release-checklist-v0.4.0.md` (0). Count each
      inline link occurrence outside code, including repeats and excluding external URLs.
      All local targets and heading fragments across the branch's changed Markdown also resolved.

## E. Packaging

- [x] Wheel built from candidate HEAD in a temporary output directory outside the repository:
      `hephaistos_metron-0.4.0-py3-none-any.whl`.
- [x] Clean virtual environment created; wheel installed from the built file; `pip check` clean.
- [x] Installed imports resolve under `site-packages`, not the checkout.
- [x] `scripts/smoke_installed.py --release-cases` passes from a working directory outside the
      checkout: CLI, API, Markdown report, `--envelope` JSON and UQ selection. The portable wheel
      helper separately checks CSV.
- [x] `scripts/verify_portable_wheel.py` → `Verdict: PASS (2 tests, 0 skips)` for
      `hephaistos_metron-0.4.0-py3-none-any.whl`.
- [x] `python -m twine check --strict` run for the candidate wheel and sdist: both `PASSED`
      (Python 3.14.9, build 1.6.1, twine 7.0.0, isolated venv).
- [x] sdist built, extracted and re-tested; wheel rebuilt from the extracted sdist.
- [x] Distribution metadata audited for the candidate build: wheel carries `LICENSE`,
      `THIRD_PARTY_NOTICES.md` and the packaged material catalogs; sdist carries the same license and
      notice files. Final release-build audit remains a separate gate.

## F. Final release gates (all pending)

- [ ] Final PR review by the engineering owner.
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

Physical validation under issue #5 remains pending and is separate from every software-release
check above.
