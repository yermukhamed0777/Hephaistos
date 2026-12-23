# Release availability and source boundaries

**Snapshot date:** 2026-12-18 (original); status updated 2026-12-21; v0.4.0 candidate noted 2026-12-23

**PR #25 `main` baseline:** `2d601492a2d3cf8c7400d68c67a47c7cd2b63dae`
(PR #25 merged)

**Releases compared:** `v0.1.0`, `v0.2.0`, and `v0.3.0`

This page separates what users can get from a published release, what a source
checkout or locally built distribution contains, and what exists only in the
v0.4.0 development branch. It was checked against the GitHub tags and release metadata,
the release notes, and the file contents of the published wheels and source
distributions. It does not forecast future releases.

> **Current status — 2026-12-21.** v0.3.0 is published on GitHub and PyPI, and
> the installed 0.3.0 package includes `metron.envelope`. The v0.3.0-era rows
> below record the 2026-12-18 pre-release snapshot; the v0.4.0 candidate row
> records the current unreleased branch. For current availability, see
> [README.md](../README.md) and the
> [v0.3.0 release](https://github.com/yermukhamed0777/Hephaistos/releases/tag/v0.3.0).

> **Unreleased v0.4.0 candidate.** The `feat/envelope-diagnostics-v040` branch
> declares version `0.4.0` and adds model-validity diagnostics plus
> catalog-backed envelope evaluation. It is **not published** and is not part
> of the v0.3.0 statements on this page. Physical validation remains pending
> under issue #5.

The version number alone is not a reliable boundary: the unreleased v0.4.0
branch declares version `0.4.0`, the published v0.3.0 release declares `0.3.0`,
and published `v0.2.0` remains `0.2.0`. Wheels and sdists built from the
development branch contain post-v0.3.0 changes and are **not** published
artifacts. See [How to determine what you have](#how-to-determine-what-you-have).

## Published releases and source snapshots

| Line | Git reference | Commit | Published | Summary |
| --- | --- | --- | --- | --- |
| v0.1.0 | tag `v0.1.0` | `abeb8e15d4e6dcea6fcf456481be6dae54f26bb6` | 2026-12-09 | First Metron release: solver, CLI, Python API, Markdown report, optional CAD export, synthetic catalogs and examples. |
| v0.2.0 | tag `v0.2.0` | `0cde899eb25285eb0d86547722696e4bf4fc69eb` | 2026-12-13 | Adds optional `hephaistos.uq` uncertainty analysis, docs/examples and expanded tests. |
| v0.3.0 | tag `v0.3.0` | `7c1c689` | 2026-12-21 | Published maintenance line: load envelope, installed-wheel portability, standalone robotics example, deterministic catalog modulus/density resolution, onboarding and maintenance documentation after v0.2.0. |
| v0.4.0 candidate | branch `feat/envelope-diagnostics-v040` | based on `4129546` | Not published | Adds model-validity diagnostics and catalog-backed, fail-closed load-envelope evaluation after v0.3.0. |
| Reviewed baseline (PR #24) | `main` at PR #24 | `b4585df1b61fda857fb530c075149c1f4d66c264` | Unreleased | Includes PR #19–#24 after v0.2.0: onboarding/pilot docs, load envelope, portability checks, standalone robotics example and deterministic catalog modulus/density resolution. |

Release pages: [v0.1.0 GitHub release](https://github.com/yermukhamed0777/Hephaistos/releases/tag/v0.1.0),
[v0.2.0 GitHub release](https://github.com/yermukhamed0777/Hephaistos/releases/tag/v0.2.0),
[PyPI 0.1.0](https://pypi.org/project/hephaistos-metron/0.1.0/) and
[PyPI 0.2.0](https://pypi.org/project/hephaistos-metron/0.2.0/). Release details
are in [v0.1.0 release notes](release-notes/v0.1.0.md) and
[v0.2.0 release notes](release-notes/v0.2.0.md).

## Availability categories

- **Included in wheel:** present in the published wheel after `pip install`.
  A wheel normally contains the import packages, packaged JSON catalogs, entry
  points, metadata and license files; it does not contain repository docs,
  cases, benchmarks, tests, scripts or top-level examples.
- **Included in sdist:** present in the published source distribution (`.tar.gz`).
  Both published sdists additionally contain `docs/`, `cases/`, `benchmarks/`
  and `tests/`, including the files inside `docs/examples/`.
- **Repository example:** exists in the source repository or a sdist, not in a
  wheel. The standalone sensor-mount example exists in `main` and the `v0.3.0`
  and v0.4.0 source lines, but is not in either published sdist.
- **Repository infrastructure:** CI workflows, verification helpers and
  repository-only scripts. These are not installed by the wheel and are not a
  substitute for testing the installed package.
- **Main only:** present in the PR #25 baseline source tree (and in artifacts
  built from it) but absent from both published releases. No new release has
  been published for these changes.
- **Optional external dependency:** code can be installed from the wheel, but
  the feature also requires a separately installed external program. FreeCAD
  is not a pip dependency.
- **Unavailable:** not present in that release or line. For example, a feature
  introduced on `main` is unavailable in both published releases.
- **Not verified:** not independently exercised in this documentation
  snapshot. See [Verification limits](#verification-limits).

## Capability availability

| Capability | v0.1.0 (published) | v0.2.0 (published) | v0.3.0 (published 2026-12-21) |
| --- | --- | --- | --- |
| Deterministic Euler–Bernoulli solver, strict case validation, one-time SI conversion | Included in wheel and sdist | Included in wheel and sdist | Included; includes the PR #24 catalog resolution |
| CLI entry points `metron` and `metron-report`, plus `python -m metron` and `python -m metron.report_markdown` | Included in wheel; source in sdist | Included in wheel; source in sdist | Included in wheel and sdist |
| Python facade `from hephaistos import Metron` | Included in wheel and sdist | Included in wheel and sdist | Included in wheel and sdist |
| Packaged synthetic catalogs and teaching cases | Catalogs in wheel; catalogs and `cases/` in sdist | Catalogs in wheel; catalogs and `cases/` in sdist | Catalogs in wheel; catalogs and `cases/` in sdist |
| Markdown report rendering from a saved result envelope | Included in wheel and sdist | Included in wheel and sdist | Included; the v0.4.0 branch adds a model-validity diagnostics block |
| Optional FreeCAD/STEP export (`hephaistos.cad`, `metron-export`) | Included in wheel; optional external FreeCAD dependency | Included in wheel; optional external FreeCAD dependency | Included in wheel; FreeCAD remains an external optional dependency |
| Optional uncertainty analysis (`hephaistos.uq`, `Variation`, `Design`, `designs`, `select_stock`, `sobol`, trials) | Unavailable | Included in wheel and sdist | Included in wheel and sdist |
| UQ teaching study `docs/examples/uq_study.py` and UQ tests | Unavailable | Included in sdist; not in wheel | Included in sdist; not in wheel |
| Load-envelope example `metron.envelope` / `python -m metron.envelope` | Unavailable | Unavailable | Included for validated inline cases; the v0.4.0 branch adds catalog-backed evaluation |
| Deterministic catalog modulus and density resolution (PR #24) | Unavailable | Unavailable (v0.2.0 predates PR #24) | Included |
| Standalone robotics sensor-mount example (`examples/robocon_sensor_mount/`) | Unavailable | Unavailable | Included in the repository; not packaged; pins published `hephaistos-metron==0.2.0` |
| Portability and standalone verification helpers (`scripts/verify_portable_wheel.py`, `run_portability_tests.py`, `verify_standalone_example.py`, `smoke_installed.py`) | Only the older smoke helper existed in the repository; none are in the wheel or sdist | Not in the wheel or sdist | Repository tools; none are packaged |
| CI workflows (`.github/workflows/ci.yml`) | Repository infrastructure at the tag; not in wheel or sdist | Repository infrastructure at the tag; not in wheel or sdist | Repository infrastructure; runs source tests, packaging, Windows/macOS portability and standalone-example jobs |
| Physical three-cycle bench validation | Unavailable; pending equipment | Unavailable; pending equipment | Unavailable; pending equipment under [issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5) |

### What changed after v0.2.0 on main

Compared with the `v0.2.0` tag, the PR #25 baseline includes:

- PR #19 onboarding and pilot documentation updates; it does not change the
  published v0.2.0 artifact boundary.
- PR #20 inline-only load-envelope example, `metron.envelope`.
- PR #21 installed-wheel portability checks and CI portability jobs.
- PR #22–#23 standalone `examples/robocon_sensor_mount/` study and its
  reproducibility verifier/CI job.
- PR #24 deterministic resolution of catalog modulus and density rows,
  including rejection of ambiguous or unusable applicable records.
- PR #25 contributor onboarding and engineering maintenance documentation.

These additions shipped in published v0.3.0. The current unreleased
`feat/envelope-diagnostics-v040` branch builds as `0.4.0` and adds
model-validity diagnostics plus catalog-backed, fail-closed load-envelope
evaluation. Inspect import paths and feature behavior as well as the version
string. The published v0.2.0 wheel does not contain `metron.envelope` and
predates the PR #24 resolution rules; the published v0.3.0 wheel contains the
inline-case envelope but not the v0.4.0 diagnostics or catalog-backed
envelope. Do not present a local development build as a published release.

## How to determine what you have

Use the environment where the package is installed. `python -m metron
--version` prints the package version. A published 0.2.0 install reports
`0.2.0`, the published 0.3.0 release reports `0.3.0`, and the v0.4.0
development branch reports `0.4.0`. Use `importlib.metadata` and file paths
to confirm provenance.

```text
python -m pip show hephaistos-metron
python -m metron --version
python -c "from importlib import metadata; import hephaistos, metron; print(metadata.version('hephaistos-metron')); print(hephaistos.__file__); print(metron.__file__)"
```

- **Published release:** install from PyPI with an explicit pin such as
  `hephaistos-metron==0.3.0`, and check `importlib.metadata.version`. The
  published v0.3.0 wheel includes `metron.envelope` for validated inline cases.
  The older v0.2.0 wheel has `hephaistos.uq` but no `metron.envelope`.
- **PR #25 baseline (source or locally built wheel):** reports `0.2.0`, even
  though the tree includes PR #19–#25. A wheel built from that commit also
  reports `0.2.0`; it can contain unreleased features but is not the published
  0.2.0. Record the source commit when reporting a problem.
- **Published v0.3.0 (tag `v0.3.0`, commit `7c1c689`):** reports `0.3.0` and
  includes the inline-case `metron.envelope`; `hephaistos.cad`, `metron` and
  `hephaistos` resolve under the target environment's `site-packages` when
  run outside the checkout.
- **v0.4.0 candidate (`feat/envelope-diagnostics-v040` source or locally built
  wheel):** reports `0.4.0` and adds model-validity diagnostics plus
  catalog-backed, fail-closed envelope evaluation. It is not published. Record
  the source commit when reporting a problem.
- **Source checkout:** use `git rev-parse HEAD`, `git describe --tags --always`
  and `git status` to identify the commit and whether local edits exist. An
  editable install imports from the checkout even if another version is
  installed in the same environment.
- **Do not rely on the wheel filename alone.** Download only from the release
  or PyPI page you intend to use; locally built artifacts in `dist/` are not
  published releases.

## Verification limits

- The availability statements above come from inspecting tag/release metadata,
  release notes and the file contents of the published wheels and sdists. The
  old v0.1.0 and v0.2.0 wheels were not re-installed and re-run end to end for
  this documentation snapshot.
- Preliminary v0.3.0 candidate checks are recorded in
  [`docs/verification.md`](verification.md). They were preliminary and did not
  verify the published artifact; the published v0.3.0 boundary is recorded in
  the version history above.
- Baseline tests, packaging builds and installed-wheel checks for the current
  onboarding change are recorded in the contributing pull request and
  [`docs/development.md`](development.md). They describe the source tree, not a
  new published release.
- The bundled FreeCAD interpreter passed 10 CAD tests with zero skips; the
  standard Python interpreter skips five optional FreeCAD tests. The
  standalone-example verifier is a separate installed-package/network CI
  check. See the test suite's skip reporting rather than treating those checks
  as passed.
- Physical validation remains pending. Synthetic catalog records, teaching
  cases, benchmark readings and calculated probabilities are not real material
  data or physical measurements. See [roadmap.md](roadmap.md) for proposed
  milestones; they are not implemented features.
