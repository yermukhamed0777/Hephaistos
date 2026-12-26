# Development and verification guide

This guide covers a reproducible developer setup for Hephaistos/Metron,
including a disposable-environment workflow, installed-wheel checks, optional
CAD tests, and CI troubleshooting. For contribution expectations and reporting
guidance, see [CONTRIBUTING.md](https://github.com/yermukhamed0777/Hephaistos/blob/main/CONTRIBUTING.md) (repository-only; not in the sdist). For module boundaries and
the calculation trace, see [architecture.md](architecture.md).

The Windows walkthrough was verified in a disposable environment, including
the editable install, reference calculation, Markdown report, API, tests and
a fresh wheel installed outside the checkout. A separate run with FreeCAD
1.1 on Windows passed all ten CAD tests and exported the reference case to
FCStd and STEP. The Linux/macOS shell walkthrough was not run end to end
during this review. The
repository CI configuration defines jobs that run related source, packaging
and portability checks on Ubuntu, Windows and macOS. On macOS, use Terminal
(`zsh`) with the same `.venv/bin/python` commands shown for Linux. Use the
interpreter from your virtual environment, not a globally installed one.

The v0.4.0 candidate suite on Windows has
**261 tests run, 254 passed, 7 skipped** (5 optional FreeCAD tests plus 2
installed-wheel portability tests). Counts may change if tests are added; report
the actual counts with your contribution.

## 1. Prerequisites

- Python **3.10 or newer**. `pyproject.toml` declares `requires-python >= 3.10`;
  CI exercises Python 3.10 and 3.13.
- Git.
- A virtual-environment module (`venv`). On Debian/Ubuntu you may need the
  distribution's `python3-venv` package.
- Network access for the first clone, editable install/build isolation
  (`setuptools>=77`), optional `build` installation, and PyPI-based standalone
  example verification. The runtime solver itself has **no external
  dependencies** and runs offline after installation.
- Optional: FreeCAD's bundled Python only if you want to run the CAD/STEP
  geometry tests or export. FreeCAD is not a pip dependency.

Check your tools:

```text
git --version
python --version
```

On Linux/macOS, use `python3 --version` if `python` is not Python 3.10+.

## 2. Clone the repository

Clone upstream, or fork on GitHub first and clone your fork:

```text
git clone https://github.com/yermukhamed0777/Hephaistos.git
```

Windows PowerShell:

```powershell
Set-Location Hephaistos
```

Linux/macOS:

```sh
cd Hephaistos
```

For a focused change, create a branch before editing:

```sh
git switch -c docs/my-change
```

## 3. Create and activate a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```

Linux/macOS:

```sh
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
```

The commands in the rest of this guide call the virtual-environment Python
directly, so activating the environment is optional. If you prefer activation:

```powershell
.\.venv\Scripts\Activate.ps1
```

```sh
. ./.venv/bin/activate
```

## 4. Install the development checkout

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
```

Linux/macOS:

```sh
./.venv/bin/python -m pip install -e .
```

This installs the distribution `hephaistos-metron` in editable mode with no
runtime dependencies. Editable installation points Python at the checkout, so
edits take effect immediately. For packaging verification, also install the
development-only build tool when needed:

```powershell
.\.venv\Scripts\python.exe -m pip install build
```

```sh
./.venv/bin/python -m pip install build
```

Confirm the installation metadata:

```powershell
.\.venv\Scripts\python.exe -m pip show hephaistos-metron
.\.venv\Scripts\python.exe -m metron --version
```

```sh
./.venv/bin/python -m pip show hephaistos-metron
./.venv/bin/python -m metron --version
```

The `feat/envelope-diagnostics-v040` checkout reports `metron 0.4.0`.
The `4129546` base and the published PyPI release report `metron 0.3.0`.
See [release-availability.md](release-availability.md).

## 5. Run the reference case

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m metron .\cases\support_arm_reference.json
```

Linux/macOS:

```sh
./.venv/bin/python -m metron cases/support_arm_reference.json
```

Expected: exit code `0`, `status = "feasible"`, and 4 mm stock selected at
`21.6 g`. The 4 mm candidate has `tip_deflection_mm_display = "0.446429"` and
`governing_constraint = "tip_deflection"`.

Save the result to a file when you want a report. On Windows PowerShell, use
`Out-File -Encoding utf8` rather than plain `>` on Windows PowerShell 5.1,
because `>` can write UTF-16 LE; Metron's JSON reader accepts UTF-8 with or
without BOM but not UTF-16.

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m metron .\cases\support_arm_reference.json | Out-File -Encoding utf8 .\result.json
```

Linux/macOS:

```sh
./.venv/bin/python -m metron cases/support_arm_reference.json > result.json
```

Catalog-backed examples need an explicit catalog:

```powershell
.\.venv\Scripts\python.exe -m metron .\cases\support_arm_synthetic_extrusion.json --catalog .\metron\data\materials_catalog.json
```

```sh
./.venv/bin/python -m metron cases/support_arm_synthetic_extrusion.json --catalog metron/data/materials_catalog.json
```

That synthetic extrusion case selects 4 mm at 21.6 g. The withheld 10 mm case
exits `1` with `lacks_applicable_evidence` when the catalog is supplied, and
exits `2` with `catalog_required` if `--catalog` is omitted.

## 6. Generate a Markdown report

The report renderer reads a saved result envelope only; it does not rerun the
solver.

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m metron.report_markdown .\result.json -o .\report.md
```

Linux/macOS:

```sh
./.venv/bin/python -m metron.report_markdown result.json -o report.md
```

Open `report.md`. It includes the identity/version, inputs, assumptions,
materials, candidates, separate numerical-governing and yield-evidence
eligibility sections, and the selection. The committed worked report is
[docs/examples/support_arm_synthetic_extrusion.report.md](examples/support_arm_synthetic_extrusion.report.md).
After an editable or regular install, the console script `metron-report` is
equivalent to `python -m metron.report_markdown`; `python -m` is the preferred
portable form on locked-down Windows systems where executable launchers may be
blocked.

## 7. Run the Python API

Save this snippet as a script or run it in the virtual environment's Python
from the repository root:

```python
from hephaistos import Metron

result = Metron.from_file("cases/support_arm_reference.json").report()
print(result["status"])                                         # feasible
print(result["selection"]["selected"]["thickness_mm_display"])  # 4
print(result["selection"]["selected"]["mass_g_display"])        # 21.6
```

For a one-line PowerShell check:

```powershell
.\.venv\Scripts\python.exe -c "from hephaistos import Metron; r = Metron.from_file('cases/support_arm_reference.json').report(); print(r['status'], r['selection']['selected']['thickness_mm_display'], r['selection']['selected']['mass_g_display'])"
```

Linux/macOS:

```sh
./.venv/bin/python -c "from hephaistos import Metron; r = Metron.from_file('cases/support_arm_reference.json').report(); print(r['status'], r['selection']['selected']['thickness_mm_display'], r['selection']['selected']['mass_g_display'])"
```

Catalog-backed API use:

```python
from hephaistos import Metron

result = Metron.from_file(
    "cases/support_arm_synthetic_extrusion.json",
    catalog="metron/data/materials_catalog.json",
).report()
print(result["selection"]["selected"]["mass_g_display"])  # 21.6
```

From an installed package outside the checkout, locate the packaged catalog
with `importlib.resources` rather than a repository-relative path; see
[python-api.md](python-api.md#installed-use-outside-the-checkout).

## 8. Run a focused regression test

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_beam -v
.\.venv\Scripts\python.exe -m unittest tests.test_solver.ReferenceSelectionTests -v
```

Linux/macOS:

```sh
./.venv/bin/python -m unittest tests.test_beam -v
./.venv/bin/python -m unittest tests.test_solver.ReferenceSelectionTests -v
```

On the v0.4.0 branch, `tests.test_beam` runs 25 tests and the reference-selection
class runs 5 tests; both pass without FreeCAD. Other focused files include
`tests.test_catalog_resolution`, `tests.test_case`, `tests.test_report`,
`tests.test_report_markdown`, `tests.test_uq`, and `tests.test_envelope`.

## 9. Run the full test suite

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
```

Linux/macOS:

```sh
./.venv/bin/python -m unittest discover -s tests -t . -v
```

CI runs this command with `-v` for source tests and without it for the extracted sdist. Expect `OK
(skipped=7)` at the baseline on an ordinary interpreter without FreeCAD and
without an installed-wheel context: five CAD geometry tests skip and two
portability tests skip in a source checkout. If `FreeCAD` and `Part` are
importable in the interpreter, the CAD geometry tests are enabled; this guide's
verification environment did not have FreeCAD, so they skipped. If you build a
feature-branch wheel and test it outside the checkout, use the
installed-wheel workflow below rather than treating those source-checkout
skips as portability verification.

## 10. Build the wheel and source distribution

Install `build` if you have not already, then build from the repository root:

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install build
.\.venv\Scripts\python.exe -m build
Get-ChildItem .\dist
```

Linux/macOS:

```sh
./.venv/bin/python -m pip install build
./.venv/bin/python -m build
ls -l dist
```

The unreleased v0.4.0 branch produces
`hephaistos_metron-0.4.0-py3-none-any.whl` and
`hephaistos_metron-0.4.0.tar.gz`. Build isolation installs `setuptools>=77`
from the package index; if you are offline, prepare that build environment
separately rather than assuming `--no-isolation` works. Do not commit `dist/`,
`build/`, or `*.egg-info/`; they are ignored by `.gitignore`.

The wheel contains the import packages and bundled synthetic catalog JSON. The
sdist also ships `docs/`, `cases/`, `benchmarks/`, and the test suite as
configured by `MANIFEST.in`. Neither distribution includes the repository
`scripts/` helpers or the standalone example directory unless packaging
configuration is intentionally changed. Rebuilt artifacts from a main-only checkout
still identify as version `0.3.0` even though they include changes beyond the
published commit; do not confuse them with the published PyPI 0.3.0 wheel,
and verify a digest against the release evidence (see
[release-availability.md](release-availability.md)).

## 11. Test an installed wheel outside the checkout

The repository helper builds a fresh development wheel, installs it into a
clean temporary venv, and verifies imports, the API/catalog/Markdown smoke
checks, `--envelope` JSON, CSV, and installed-wheel portability tests from a
working directory outside the checkout:

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe scripts\verify_portable_wheel.py
```

Linux/macOS:

```sh
./.venv/bin/python scripts/verify_portable_wheel.py
```

It requires `build` in the interpreter running the helper, creates only a
staging directory under `dist/` (preserving existing files), and removes the
staging directory after the run. It tests a wheel built from the current
checkout, not the published PyPI package.

For a manual check, run the following from the repository root after
installing `build` in the development environment. Build into a new temporary
directory so older files in `dist/` cannot affect the result. Stop if a command
fails. Both examples leave the temporary directory available for inspection.

Windows PowerShell:

```powershell
$repo = (Get-Location).Path
$check = Join-Path $env:TEMP ("metron-wheel-check-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $check -ErrorAction Stop | Out-Null
.\.venv\Scripts\python.exe -m build --wheel --outdir "$check\dist"
$wheel = @(Get-ChildItem "$check\dist\hephaistos_metron-*.whl" -File)
if ($wheel.Count -ne 1) { throw "Expected exactly one new wheel" }
.\.venv\Scripts\python.exe -m venv "$check\.venv"
& "$check\.venv\Scripts\python.exe" -m pip install --no-index $wheel[0].FullName
Push-Location -LiteralPath $check -ErrorAction Stop
try {
    & ".\.venv\Scripts\python.exe" -I -c "import sys, hephaistos, metron; print(sys.prefix); print(hephaistos.__file__); print(metron.__file__)"
    & ".\.venv\Scripts\python.exe" -I "$repo\scripts\smoke_installed.py" "$repo\cases\support_arm_synthetic_extrusion.json"
} finally {
    Pop-Location
}
```

Linux/macOS:

```sh
(
  set -e
  repo="$PWD"
  check="$(mktemp -d)"
  ./.venv/bin/python -m build --wheel --outdir "$check/dist"
  set -- "$check"/dist/hephaistos_metron-*.whl
  [ "$#" -eq 1 ] && [ -f "$1" ] || { echo "Expected exactly one new wheel" >&2; exit 1; }
  ./.venv/bin/python -m venv "$check/.venv"
  "$check/.venv/bin/python" -m pip install --no-index "$1"
  cd "$check"
  ./.venv/bin/python -I -c "import sys, hephaistos, metron; print(sys.prefix); print(hephaistos.__file__); print(metron.__file__)"
  ./.venv/bin/python -I "$repo/scripts/smoke_installed.py" "$repo/cases/support_arm_synthetic_extrusion.json"
)
```

The `-I` flag runs Python in isolated mode so the current directory is not
accidentally placed ahead of site-packages. Confirm printed module paths are
under the clean virtual environment's `site-packages` (for example
`...\metron-wheel-check-<id>\.venv\Lib\site-packages\...` on Windows or
`.../.venv/lib/python3.X/site-packages/...` on Linux/macOS), and `sys.prefix`
is the clean venv. The smoke script is intended for a development wheel built from this tree;
it imports `metron.envelope`, which the published 0.3.0 wheel includes and
the published 0.2.0 wheel omits.
For the published release, install the pinned PyPI 0.3.0 wheel and use only
the published commands. `smoke_installed.py` also verifies `metron.envelope` is
packaged in the development wheel and writes smoke artifacts in the current
`$check` directory.

### Why a checkout import can shadow an installed package

Running Python from inside the repository puts the current directory (or
script directory) on `sys.path`, ahead of site-packages. A command such as:

```text
python -c "import hephaistos, metron; print(hephaistos.__file__); print(metron.__file__)"
```

executed from the repository root therefore normally prints paths under
`...\Hephaistos\hephaistos\__init__.py` and `...\Hephaistos\metron\__init__.py`,
even if another `hephaistos-metron` was installed in that environment. An
editable install (`pip install -e .`) intentionally imports from the checkout
too, so it cannot prove wheel contents are complete. To check an installed
wheel, use a clean environment, change to a directory outside the checkout,
and use `-I` (or at least verify `__file__` and `sys.prefix` explicitly). This
is the same provenance check used by `scripts/smoke_installed.py` and the
portability tests.

## 12. Run optional CAD tests

FreeCAD is optional. Without `FreeCAD`/`Part` importable, five geometry tests
skip; the five selection-only CAD checks still run, and the other Metron
features work normally. With
FreeCAD's bundled Python, run the CAD test file from the repository root:

Windows PowerShell (replace the example FreeCAD path with your installation):

```powershell
$freecadBin = 'C:\Program Files\FreeCAD 1.1\bin'
& "$freecadBin\python.exe" -B -m unittest tests.test_cad_export -v
```

Linux/macOS (replace with your FreeCAD Python path):

```sh
/path/to/FreeCAD/bin/python -B -m unittest tests.test_cad_export -v
```

To export a case with FreeCAD's Python:

```powershell
& "$freecadBin\python.exe" -B -m hephaistos.cad .\cases\support_arm_reference.json --output .\cad-output
```

```sh
/path/to/FreeCAD/bin/python -B -m hephaistos.cad cases/support_arm_reference.json --output cad-output
```

The export writes `<case_id>.FCStd` and `<case_id>.step` and refuses to
overwrite existing targets. It exits `1` for no qualifying candidate and `2`
for invalid input, unavailable FreeCAD, or existing targets. See
[cad-export.md](cad-export.md).

## 13. Understanding CI failures and skips

[`.github/workflows/ci.yml`](https://github.com/yermukhamed0777/Hephaistos/blob/main/.github/workflows/ci.yml) runs on pushes and
pull requests:

| Job | Runner / Python | What it checks |
| --- | --- | --- |
| `test` | Ubuntu, Python 3.10 and 3.13 | `python -m unittest discover -s tests -t . -v` and `python -m metron cases/support_arm_reference.json` smoke |
| `package` | Ubuntu, Python 3.13 | `python -m build`; tests in extracted sdist; builds a wheel from the sdist; installs it in a clean venv; runs `scripts/smoke_installed.py` with `--release-cases` from outside the checkout |
| `portability` | Windows and macOS, Python 3.13 | `python scripts/verify_portable_wheel.py --dist-dir dist --cases cases`; installed-wheel CLI, import paths, envelope CSV, Unicode/CRLF/path portability tests with zero allowed skips |
| `standalone-example` | Ubuntu, Python 3.13 | `python scripts/test_standalone_verifier.py -v`; `python scripts/verify_standalone_example.py` installing the pinned PyPI `hephaistos-metron==0.2.0` in an isolated environment and comparing generated outputs (the standalone study pins 0.2.0 deliberately; this is a reproducibility fixture, not the current release) |

GitHub Actions jobs are repository infrastructure, not installed package
functionality. The workflow file itself is repository-only and is not included
in the sdist. The standalone job requires network access to PyPI and tests
the published 0.2.0 package, so a PyPI/network outage is distinct from a local
code regression. The portability job deliberately fails if its installed tests
skip or run zero tests. In a local source run, 7 skips are expected at baseline
(5 optional FreeCAD + 2 source-checkout portability skips); do not count those
skips as evidence that an installed wheel works.

If a test fails, run the same focused module with `-v` in the same
environment, check the Python/FreeCAD version and working directory, and note
whether the failure occurs only from inside the checkout or also from a clean
wheel environment.

## 14. Troubleshooting common setup problems

**`ModuleNotFoundError: No module named 'metron'` or `'hephaistos'`.** Use the
virtual-environment interpreter (or activate it), install the checkout with
`pip install -e .`, and run commands from the repository root or use explicit
case paths. Prefer `python -m metron` over assuming a `metron` console script
is on `PATH`.

**`metron` or `metron-report` is not recognized.** Use `python -m metron` and
`python -m metron.report_markdown` (or invoke the virtual-environment
interpreter path). Console-script launchers can be blocked by Windows
Application Control policies even when the module entry point works.

**The report command rejects `result.json` after PowerShell redirection.** On
Windows PowerShell 5.1, `>` can produce UTF-16 LE. Use
`Out-File -Encoding utf8` (or write the JSON from Python with
`encoding="utf-8"`). Both case and result readers accept UTF-8 with or without
BOM. The v0.4.0 candidate emits UTF-8 with LF-only newlines for Markdown
(`-o` and stdout) and JSON stdout (`python -m metron`, `--envelope` and
`python -m metron.envelope --json`). PowerShell text pipelines can re-encode
those bytes. CSV retains its CRLF record terminators.

**Non-ASCII text or output looks wrong on Windows.** Set
`$env:PYTHONUTF8 = '1'` or pass `-X utf8` to Python for your session. The CLI
prints ASCII-safe JSON (`ensure_ascii=True`), while the report and envelope
writers explicitly configure UTF-8 output where supported. Keep input JSON
files UTF-8 encoded.

**Paths contain spaces.** Quote every path. In PowerShell use the call
operator `&` for a quoted executable path:

```powershell
& "C:\work\Hephaistos checkout\.venv\Scripts\python.exe" -m metron "C:\work\Hephaistos checkout\cases\support_arm_reference.json"
```

In Linux/macOS shell, quote both the interpreter and arguments, for example
`"/work/Hephaistos checkout/.venv/bin/python" -m metron
"/work/Hephaistos checkout/cases/support_arm_reference.json"`.

**`catalog_required` when running a catalog-backed case.** Pass
`--catalog path\to\catalog.json` on the CLI or `catalog=...` in the API. When
using an installed wheel outside the checkout, load the packaged catalog from
`importlib.resources.files("metron").joinpath("data/materials_catalog.json")`,
not from a repository-relative path. A missing or malformed catalog produces
`invalid_input` with code `invalid_catalog` and exit `2`.

**FreeCAD is not importable.** This is expected on a normal Python install.
Optional CAD geometry tests skip, and `python -m hephaistos.cad` exits `2` with
a FreeCAD-required message; the solver, CLI, API, report renderer, envelope
example, and UQ functions do not require FreeCAD. Run CAD commands with
FreeCAD's bundled Python.

**A built wheel appears to be missing new code.** The version may still read
an older release such as `0.2.0`, or a rebuilt `0.3.0` that is not the
published wheel, because the source or metadata has not been rebuilt for the
intended release. Check the source commit and capability behavior, not just
the version number. Confirm imports resolve under the venv's `site-packages`
using the isolated command from section 11, and see
[release-availability.md](release-availability.md) for the published v0.1.0 /
v0.2.0 / v0.3.0 boundaries.

**`python -m build` fails offline or cannot find `setuptools>=77`.** The
project uses the standard setuptools build backend with isolation enabled by
default. Install `build` and allow access to the package index for build
requirements, or prepare a local build environment with the required setuptools
version.

**The standalone example verifier fails without network access.** It installs
the pinned PyPI package into an isolated environment; it is intentionally a
network verification, not an offline unit test. `scripts/test_standalone_verifier.py`
runs offline negative controls, and `tests/test_uq.py` covers the UQ behavior
using the checkout.

**Tests pass from the checkout but packaging/import behavior fails.** Run
`scripts/verify_portable_wheel.py` (with `build` installed) or the manual
isolated-wheel steps. Editable installs and repository-root `sys.path` can hide
missing package data or missing modules; installed-wheel checks catch those.
