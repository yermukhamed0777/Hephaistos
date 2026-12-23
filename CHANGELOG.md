# Changelog

## Unreleased — v0.3.0 maintenance candidate

Not published. Draft release candidate only; publication is on hold.

- Adds the `metron.envelope` teaching module and `python -m metron.envelope`
  CSV interface (PR #20).
- Adds the teaching load envelope on the main entry point: `--envelope` plus
  `Metron.envelope()` report the deflection limit, yield limit, governing
  constraint and load reserve for every material and stock thickness. The
  envelope is inline-only and diagnostic values never change a pass/fail
  decision or the selection.
- Adds model-validity diagnostics to every candidate: slenderness, deflection
  ratio, the small-deflection validity of the yield limit, and a reported-only
  self-weight cross-check.
- Renders those diagnostics in the Markdown report as a per-candidate table
  with a warning callout when a model-validity assumption fails, and extends
  the installed-wheel smoke test to `--envelope` and `Metron.envelope()`.
- Rejects ambiguous, null, malformed, overlapping and non-finite applicable
  catalog modulus/density records with deterministic `invalid_catalog`
  diagnostics (PR #24 and follow-up commits).
- Adds installed-wheel portability checks and CI coverage for Windows/macOS
  (PR #21).
- Adds the standalone robotics sensor-mount study and its PyPI reproducibility
  job (PRs #22–#23); the example pins published `hephaistos-metron==0.2.0`.
- Updates contributor onboarding and maintenance documentation (PR #25).
- Prepares release notes and checklist for v0.3.0. See
  [docs/release-notes/v0.3.0.md](docs/release-notes/v0.3.0.md) and
  [docs/release-checklist-v0.3.0.md](docs/release-checklist-v0.3.0.md).

## v0.2.0 — published 2026-12-13

Adds optional `hephaistos.uq` uncertainty analysis, docs/examples and expanded
tests. See [docs/release-notes/v0.2.0.md](docs/release-notes/v0.2.0.md).

## v0.1.0 — published 2026-12-09

First Metron release: deterministic solver, CLI, Python API, Markdown report,
optional CAD export, synthetic catalogs and examples. See
[docs/release-notes/v0.1.0.md](docs/release-notes/v0.1.0.md).