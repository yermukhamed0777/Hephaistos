# Changelog

## Unreleased — v0.4.0 candidate

- Adds portfolio selection charts for cited 6061-T6, 5052-H32 and ASTM A36
  screening values, plus a real-versus-synthetic report that records the
  missing issue #5 bench curve.

Not published. Draft v0.4.0 candidate only; publication is on hold. Physical
validation remains pending under issue #5.

- Adds model-validity diagnostics to every candidate: slenderness,
  applied-load deflection ratio, yield-limit small-deflection validity judged
  at the yield load, tip load at yield, and a reported-only self-weight
  cross-check.
- Preserves the separate numerical and yield-evidence checks in the JSON
  result and the Markdown report.
- Renders the diagnostics in the Markdown report as a fourth per-candidate
  block with a warning callout when a model-validity assumption fails, for both
  inline and catalog-backed cases.
- Adds the teaching load envelope on the main entry point: `--envelope` plus
  `Metron.envelope()` report the deflection limit, yield limit, governing
  constraint and load reserve for every material and stock thickness.
- Extends the envelope to catalog-backed cases, resolved through a validated
  `--catalog`; withheld yield evidence fails closed and is never estimated.
- Adds structured `--json` envelope output alongside the stable CSV columns;
  JSON reports `null` yield limits and `lacks_applicable_evidence` for withheld
  pairs.
- Writes LF-only newlines on all JSON stdout routes (`python -m metron`,
  `--envelope`, and `python -m metron.envelope --json`), so captured and
  redirected output is byte-identical for each route on Windows and POSIX.
- Fixes the yield-validity Markdown warning to state the yield-load basis
  instead of quoting the applied-load `delta/L` as the reason.
- Adds shared closed-form Euler-Bernoulli helpers in `metron.beam`; the solver
  uses them and the envelope surfaces their results through per-pair
  diagnostics.
- Extends installed-wheel smoke coverage to both inline and catalog-backed
  envelope modes, retaining the Windows/macOS portability checks.
- Compares cantilever deflection with published third-party readings. The
  separate synthetic comparison uses invented readings; the bench test is pending.

## v0.3.0 — published

Published as `hephaistos-metron==0.3.0` at commit `7c1c689`. These bullets
describe that published line; the v0.4.0 candidate above is unreleased.

- Adds the `metron.envelope` teaching module and `python -m metron.envelope`
  CSV interface (PR #20).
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