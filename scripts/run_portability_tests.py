"""Run the installed-wheel portability suite with structured results.

Usage:
    python scripts/run_portability_tests.py \
        --test-file tests/test_portability.py \
        --checkout . \
        --prefix .venv \
        --min-tests 2

The runner must be started by the installed virtual-environment interpreter.
It loads the portability test module, executes it with unittest, and fails
unless at least ``--min-tests`` tests ran with no skips, failures or errors.
"""

from __future__ import annotations

import argparse
import importlib.util
import platform
import sys
import unittest
from importlib import metadata
from pathlib import Path


def check_installed(prefix: Path, checkout: Path) -> tuple[str, str, str]:
    """Verify that metron imports from the target environment, not the checkout."""
    try:
        import metron
    except ImportError as error:
        raise AssertionError(f"metron is not importable: {error}") from error
    try:
        import metron.envelope
    except ImportError as error:
        raise AssertionError(
            f"metron.envelope is not importable: {error}"
        ) from error

    site = Path(
        str(metadata.distribution("hephaistos-metron").locate_file(""))
    ).resolve()
    for module in (metron, metron.envelope):
        module_path = Path(module.__file__).resolve()
        if not module_path.is_relative_to(site):
            raise AssertionError(
                f"{module.__name__} resolved to {module_path}, outside installed "
                f"site-packages {site}"
            )
        if module_path.is_relative_to(checkout.resolve()):
            raise AssertionError(
                f"{module.__name__} resolved from the checkout: {module_path}"
            )

    if Path(sys.prefix).resolve() != prefix.resolve():
        raise AssertionError(
            f"interpreter prefix {sys.prefix!r} does not match expected venv {prefix}"
        )
    return (
        platform.system(),
        platform.python_version(),
        metadata.version("hephaistos-metron"),
    )


def load_suite(test_file: Path):
    spec = importlib.util.spec_from_file_location(
        "portability_tests_under_test", test_file
    )
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load portability test file: {test_file}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return unittest.defaultTestLoader.loadTestsFromModule(module)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--test-file", type=Path, required=True)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--prefix", type=Path, required=True)
    parser.add_argument("--min-tests", type=int, default=2)
    arguments = parser.parse_args(argv)

    checkout = arguments.checkout.resolve()
    test_file = arguments.test_file.resolve()
    prefix = arguments.prefix.resolve()
    if not test_file.is_file():
        print(f"FAIL: test file not found: {test_file}", file=sys.stderr)
        return 2

    try:
        operating_system, python_version, distribution_version = check_installed(
            prefix, checkout
        )
    except Exception as error:
        print(f"FAIL: installed-wheel provenance check: {error}", file=sys.stderr)
        return 2

    print(f"OS: {operating_system}")
    print(f"Python: {python_version} ({sys.executable})")
    print(f"Installed distribution: hephaistos-metron {distribution_version}")
    print(f"Venv prefix: {prefix}")
    print(f"Checkout: {checkout}")
    print(f"Test file: {test_file}")

    suite = load_suite(test_file)
    result = unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(suite)

    tests_run = result.testsRun
    skipped = len(result.skipped)
    failures = len(result.failures)
    errors = len(result.errors)
    passed = (
        tests_run >= arguments.min_tests
        and skipped == 0
        and failures == 0
        and errors == 0
    )

    print()
    print("Portable CLI tests:")
    print(f"  Tests executed: {tests_run}")
    print(f"  Skipped: {skipped}")
    print(f"  Failures: {failures}")
    print(f"  Errors: {errors}")
    print(f"  Verdict: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
