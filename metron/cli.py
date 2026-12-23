"""Command-line entry point: evaluate one JSON case file and print JSON."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from ._stdout import write_stdout
from ._version import __version__
from .case import CaseValidationError, ValidationIssue, load_case_file
from .catalog import CatalogResolutionError, load_catalog_file
from .envelope import EnvelopeError, envelope_dict
from .report import RESULT_SCHEMA_VERSION, report_dict
from .solver import STATUS_FEASIBLE, NumericalRangeError, evaluate_case

EXIT_FEASIBLE = 0
EXIT_NO_FEASIBLE = 1
EXIT_INVALID_INPUT = 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="metron",
        description=(
            "Select the lightest supplied material and stock thickness for a "
            "rectangular cantilever under a static tip load."
        ),
    )
    parser.add_argument("case_file", help="path to a Metron JSON case file")
    parser.add_argument(
        "--compact",
        action="store_true",
        help="emit compact JSON instead of two-space-indented JSON",
    )
    parser.add_argument(
        "--catalog",
        help="path to a materials catalog JSON file (required for cases with catalog IDs)",
    )
    parser.add_argument(
        "--envelope",
        action="store_true",
        help=(
            "emit the teaching load envelope (per stock thickness: deflection "
            "limit, yield limit, governing constraint, load reserve) instead of "
            "a single selection; inline and catalog-backed materials are both "
            "supported"
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _emit(payload: dict[str, object], compact: bool) -> None:
    indent = None if compact else 2
    text = json.dumps(payload, indent=indent, ensure_ascii=True, allow_nan=False)
    write_stdout(text + "\n")


def _invalid_payload(
    case_file: str,
    issues: Sequence[ValidationIssue],
) -> dict[str, object]:
    return {
        "schema_version": RESULT_SCHEMA_VERSION,
        "tool": "metron",
        "tool_version": __version__,
        "status": "invalid_input",
        "case_file": case_file,
        "errors": [issue.as_dict() for issue in issues],
    }


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    catalog_path: str | None = args.catalog

    try:
        case = load_case_file(args.case_file)
    except CaseValidationError as exc:
        _emit(_invalid_payload(args.case_file, exc.issues), args.compact)
        return EXIT_INVALID_INPUT
    except FileNotFoundError:
        _emit(
            _invalid_payload(
                args.case_file,
                [
                    ValidationIssue(
                        path="$",
                        code="file_not_found",
                        message=f"Case file not found: {args.case_file}",
                    )
                ],
            ),
            args.compact,
        )
        return EXIT_INVALID_INPUT
    except (OSError, UnicodeError) as exc:
        _emit(
            _invalid_payload(
                args.case_file,
                [
                    ValidationIssue(
                        path="$",
                        code="file_unreadable",
                        message=f"Could not read the case file: {exc}",
                    )
                ],
            ),
            args.compact,
        )
        return EXIT_INVALID_INPUT

    if catalog_path is None and any(material.catalog_id for material in case.materials):
        _emit(
            _invalid_payload(args.case_file, [ValidationIssue(
                path="$.catalog", code="catalog_required",
                message="A material references a catalog ID. Supply its catalog with --catalog.",
            )]),
            args.compact,
        )
        return EXIT_INVALID_INPUT

    catalog = None
    if catalog_path is not None:
        try:
            catalog = load_catalog_file(catalog_path)
        except (OSError, ValueError) as exc:
            _emit(
                _invalid_payload(args.case_file, [ValidationIssue(
                    path="$.catalog", code="invalid_catalog", message=str(exc),
                )]),
                args.compact,
            )
            return EXIT_INVALID_INPUT

    if args.envelope:
        try:
            envelope = envelope_dict(case, catalog)
        except EnvelopeError as exc:
            _emit(
                _invalid_payload(
                    args.case_file,
                    [ValidationIssue(path=exc.path, code=exc.code, message=str(exc))],
                ),
                args.compact,
            )
            return EXIT_INVALID_INPUT
        except CatalogResolutionError as exc:
            _emit(
                _invalid_payload(
                    args.case_file,
                    [
                        ValidationIssue(
                            path=exc.path, code="invalid_catalog", message=str(exc)
                        )
                    ],
                ),
                args.compact,
            )
            return EXIT_INVALID_INPUT
        except NumericalRangeError as exc:
            _emit(
                _invalid_payload(
                    args.case_file,
                    [
                        ValidationIssue(
                            path="$", code="numerical_range", message=str(exc)
                        )
                    ],
                ),
                args.compact,
            )
            return EXIT_INVALID_INPUT
        except ValueError as exc:
            message = str(exc)
            code = "numerical_range" if "numerical range" in message else "invalid_case"
            _emit(
                _invalid_payload(
                    args.case_file,
                    [ValidationIssue(path="$.materials", code=code, message=message)],
                ),
                args.compact,
            )
            return EXIT_INVALID_INPUT
        _emit(envelope, args.compact)
        summary = envelope["summary"]
        return (
            EXIT_FEASIBLE
            if summary["passing_pair_count"] > 0  # type: ignore[index]
            else EXIT_NO_FEASIBLE
        )

    try:
        result = report_dict(evaluate_case(case, catalog=catalog))
    except CatalogResolutionError as exc:
        # An ambiguous or unusable catalog record is bad input, not a numeric
        # overflow, so it keeps the invalid_catalog code and exit code 2.
        _emit(
            _invalid_payload(
                args.case_file,
                [
                    ValidationIssue(
                        path=exc.path,
                        code="invalid_catalog",
                        message=str(exc),
                    )
                ],
            ),
            args.compact,
        )
        return EXIT_INVALID_INPUT
    except NumericalRangeError as exc:
        _emit(
            _invalid_payload(
                args.case_file,
                [
                    ValidationIssue(
                        path="$",
                        code="numerical_range",
                        message=str(exc),
                    )
                ],
            ),
            args.compact,
        )
        return EXIT_INVALID_INPUT

    _emit(result, args.compact)
    return EXIT_FEASIBLE if result["status"] == STATUS_FEASIBLE else EXIT_NO_FEASIBLE


if __name__ == "__main__":
    sys.exit(main())
