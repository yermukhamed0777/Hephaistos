# Contributing to Hephaistos

Hephaistos is an open-source computational engineering toolkit maintained by
its contributors. Today its main component is **Metron**, a small offline
tool that selects the lightest rectangular cantilever material and stock
thickness that meets a tip-deflection limit and a yield safety factor. The
project also ships an optional uncertainty analysis module, an optional
FreeCAD/STEP exporter, a load-envelope example, and a standalone robotics
design study.

Contributions are welcome from engineering students, robotics team members,
mechanical and materials engineers, Python developers, and first-time
open-source contributors. You do not need to be a beam-theory expert or an
experienced Git user to help. Useful contributions include correcting a
confusing explanation, adding a reproducible regression test, checking the
installation steps on your operating system, and reporting a numerical
discrepancy with a small reproducible case.

All bundled material records, catalogs, comparison readings, and worked
examples are **synthetic teaching data**. They are not real alloy data or
design allowables. Physical validation of the cantilever stiffness model is
still pending equipment under
[issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5). Please keep
that limitation visible when you add examples or documentation.

## What kinds of contributions are welcome

- Documentation corrections, clearer worked examples, and repaired links or
  instructions.
- Reproducible bug reports with the version, environment, exact command, and
  smallest shareable case that shows the problem.
- Regression tests for existing behavior and edge cases.
- Engineering examples that use clearly labeled synthetic data and state their
  assumptions and limits.
- Numerical verification: hand calculations, independent checks of equations
  or unit conversions, and comparisons that demonstrate a claimed result.
- Material evidence improvements: clearer instructions for recording source
  identity, locators, applicability limits, and units in a catalog.
- Portability improvements, including checks of installed wheels, command-line
  behavior, paths with spaces, and non-ASCII input or output.

Small focused changes are easier to review and preserve than large unrelated
rewrites. If you are unsure whether an idea fits the project, open an issue
with the engineering problem or the documentation concern first.

## How to report a problem

Use the repository's
[issue tracker](https://github.com/yermukhamed0777/Hephaistos/issues) and choose
the issue form that fits the problem:

- Bug report: a reproducible numerical, CLI, API, packaging, or runtime defect.
- Engineering request: a question or proposed change to the mechanics,
  material evidence, units, or uncertainty model.
- Documentation: an incorrect, confusing, or incomplete instruction or link.

Please include as much of the following as applies. Partial reports are still
welcome when some details are unavailable.

- Hephaistos/Metron version (for example, the output of
  `python -m metron --version` and/or
  `python -c "from importlib.metadata import version; print(version('hephaistos-metron'))"`).
- Operating system and version.
- Python version.
- Installation method (PyPI release, editable checkout, wheel built from
  source, extracted source distribution, or another method).
- Exact command or Python snippet that reproduces the problem.
- The smallest shareable case JSON that shows it. Remove unrelated materials,
  thicknesses, and description text first.
- The catalog file if the case uses `catalog_id` and you can share it. If you
  cannot share the catalog, say so and describe the relevant record shape with
  invented values.
- What you expected to happen, including any relevant hand calculation or
  reference equation.
- What actually happened, including the exit code, result status, or output.
- Relevant engineering calculation, units, and assumptions when the issue
  concerns a number or an engineering decision.
- Complete error output or traceback when available.

**Remove confidential or personal material before posting.** Do not upload team
or supplier documents, private URLs, API keys, passwords, tokens, personal
data, or other information you do not have permission to share. Replace
sensitive values with synthetic ones that still reproduce the issue. If a
problem cannot be reduced without confidential data, describe the structure
and the smallest synthetic case that you can share. Never post credentials in
an issue or pull request.

Security vulnerabilities use a different path; see
[SECURITY.md](SECURITY.md).

## Development setup

The full setup, platform commands, packaging checks, and troubleshooting guide
is in [docs/development.md](docs/development.md). A concise path from a fresh
clone is:

1. Fork the repository on GitHub if you do not have write access, then clone
   your fork (or the upstream repository if you are a maintainer):

   ```sh
   git clone https://github.com/<your-account>/Hephaistos.git
   cd Hephaistos
   ```

2. Create a virtual environment and install the checkout in editable mode.
   On Windows PowerShell:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -e .
   ```

   On Linux or macOS:

   ```sh
   python3 -m venv .venv
   ./.venv/bin/python -m pip install -e .
   ```

3. Create a focused branch:

   ```sh
   git switch -c docs/my-change
   ```

4. Run the tests from the repository root. On Windows PowerShell:

   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests -t .
   ```

   On Linux or macOS:

   ```sh
   ./.venv/bin/python -m unittest discover -s tests -t .
   ```

   A focused example is `./.venv/bin/python -m unittest tests.test_beam -v`
   (use `.\.venv\Scripts\python.exe` on Windows PowerShell).

5. Review your diff before opening a pull request:

   ```sh
   git status
   git diff --check
   git diff
   ```

6. Commit the focused change, push the branch to your fork, and open a pull
   request against `main`. The pull request template lists the information
   reviewers find useful. Draft pull requests are welcome while you are still
   verifying a change.

No runtime dependency beyond the Python standard library is required for the
solver. Build tools such as `build` are development-only tools; installing
them is described in the development guide.

## Engineering contribution requirements

Changes to mechanics, material evidence, or uncertainty calculations should
include independent verification appropriate to the change. Explain the
assumptions, units, and applicability limits, and leave a reproducible record
that another engineer can check.

In practice that means:

- **State units explicitly.** Case files use unit-suffixed field names and are
  converted to SI once at the input boundary. Solver calculations use SI.
- **State the assumptions and limits.** For example, the beam model is
  linear-elastic Euler-Bernoulli bending with an ideal clamp and a static tip
  load; it excludes shear deformation, self-weight, stress concentrations,
  fatigue, and plastic redistribution.
- **Show the independent check.** Include a hand calculation, a reference
  equation, or a test whose expected values are computed independently rather
  than copied from the solver output. For catalog behavior, include the source
  identity, locator, applicability interval, product form, and stated basis
  where applicable.
- **Label synthetic fixtures.** Invented materials and readings must say they
  are synthetic and must not imply real alloy or manufacturer data.
- **Add regression tests.** Put tests in the appropriate `tests/test_*.py`
  file (or the standalone example's test file) and cover both the expected
  result and the relevant rejection or boundary behavior.
- **Respect the versioned contracts.** The case and result schema is currently
  `"1.0"`. Additive fields are preferred; a breaking change needs a schema
  version change, updated tests, and a migration note.

Do not present a numerical check as physical validation. The bench repeat and
real material evidence remain separate, pending work.

## Testing expectations

Tests use Python's standard-library `unittest` framework and live in `tests/`.
The standalone robotics study keeps its own tests in
`examples/robocon_sensor_mount/test_study.py`. See
[docs/architecture.md](docs/architecture.md) for a module-to-test map.

- Run a focused test file or class, for example:

  ```sh
  ./.venv/bin/python -m unittest tests.test_beam -v
  ./.venv/bin/python -m unittest tests.test_solver.ReferenceSelectionTests -v
  ```

  (Use `.\.venv\Scripts\python.exe` instead of `./.venv/bin/python` on Windows
  PowerShell.)

- Run the complete source suite from the repository root:

  ```sh
  ./.venv/bin/python -m unittest discover -s tests -t .
  ```

  On the current baseline without FreeCAD in the interpreter and without an
  installed wheel, this runs 194 tests: 187 pass and 7 skip (5 optional
  FreeCAD geometry tests and 2 installed-wheel portability tests). If your
  change alters the test count, report the actual counts in your pull request.

- Environment-dependent skips are expected. The FreeCAD geometry tests skip
  when FreeCAD is not importable. The portability tests skip in a plain source
  checkout and run against an installed wheel outside the checkout. To run the
  CAD tests, use FreeCAD's bundled Python as described in
  [docs/development.md](docs/development.md).

- Installed-wheel verification is needed for changes to packaging
  (`pyproject.toml`, `MANIFEST.in`), console entry points, package data, CLI
  behavior, import paths, UTF-8 or path handling, or release documentation.
  Build a wheel and test it in a clean environment outside the checkout; see
  [docs/development.md](docs/development.md) and the CI checks in
  [`.github/workflows/ci.yml`](.github/workflows/ci.yml). The main-branch
  helper `python scripts/verify_portable_wheel.py` builds a development wheel
  and runs the installed checks from a clean virtual environment.

- Preserve existing behavior unless the change is intentionally a bug fix or a
  documented contract change. Add tests for existing edge cases, keep the
  reference calculation working, and do not silently change rounding,
  tie-breaking, catalog applicability, or exit codes.

## Pull request expectations

Keep each pull request focused on one problem or closely related set of
changes. In the pull request description, explain:

- the problem or motivation;
- what changed and what is deliberately out of scope;
- the exact verification commands you ran and their results;
- for engineering changes, the independent calculation or source evidence and
  any compatibility or schema implications;
- documentation updates and any remaining limitations.

For documentation-only or template-only changes, engineering-impact and
regression-test sections can simply say "not applicable". Avoid mixing
unrelated refactors into a focused pull request. If your change affects the
published package behavior, note the compatibility impact for users of the
current `"1.0"` contract. Draft pull requests are fine while checks are still
running.

## Good first contributions

There is no assigned list of beginner tasks here, and opening an issue first is
always welcome. Realistic starting points include:

- Reporting an instruction that failed on your operating system, with the
  exact command and error.
- Fixing a typo, broken relative link, or unclear explanation in a guide.
- Adding a small regression test for an already documented boundary case.
- Adding a clearly labeled synthetic example for a cantilever configuration
  the existing cases do not show.
- Recording a hand calculation that cross-checks an existing worked example.
- Checking an installed wheel on a platform you use and reporting the result.
- Improving wording around units, assumptions, applicability limits, or
  synthetic-data labels.

If a change needs solver or catalog behavior changes, open an issue or draft
pull request first so the scope and verification approach can be discussed.
