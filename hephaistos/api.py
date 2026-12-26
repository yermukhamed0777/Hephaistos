"""Small public facade over the validated Metron case and solver pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from metron.case import (
    SCHEMA_VERSION,
    Case,
    CaseValidationError,
    ValidationIssue,
    load_case_file,
    parse_case_document,
)
from metron.catalog import CatalogResolutionError, load_catalog_file, validate_catalog
from metron.envelope import EnvelopeError, envelope_dict
from metron.report import report_dict
from metron.solver import CandidateResult, Evaluation, NumericalRangeError, evaluate_case


def _catalog_issue(code: str, message: str) -> CaseValidationError:
    return CaseValidationError([ValidationIssue(path="$.catalog", code=code, message=message)])


def _resolve_catalog(
    catalog: str | Path | Mapping[str, Any] | None,
    case: Case,
) -> dict[str, Any] | None:
    """Normalize an explicit catalog input and enforce the evidence contract."""
    if catalog is None:
        if any(material.catalog_id for material in case.materials):
            raise _catalog_issue(
                "catalog_required",
                "A material references a catalog ID. Supply its catalog explicitly.",
            )
        return None
    if isinstance(catalog, (str, Path)):
        try:
            return load_catalog_file(catalog)
        except (OSError, ValueError) as exc:
            raise _catalog_issue("invalid_catalog", str(exc)) from exc
    if isinstance(catalog, Mapping):
        try:
            return validate_catalog(dict(catalog))
        except ValueError as exc:
            raise _catalog_issue("invalid_catalog", str(exc)) from exc
    raise TypeError("catalog must be a path, a mapping, or None")


class Metron:
    """One validated cantilever case, optionally with its material catalog.

    The case document is the versioned Metron JSON exchange format
    (``schema_version`` ``"1.0"``). Construction goes through the same
    validation used by ``python -m metron``, and :meth:`report` returns the
    same result envelope the CLI prints.

    Example
    -------
    >>> from hephaistos import Metron
    >>> result = Metron.from_file(
    ...     "cases/support_arm_reference.json",
    ... ).report()
    >>> result["selection"]["selected"]["thickness_mm_display"]
    '4'
    """

    CASE_SCHEMA_VERSION = SCHEMA_VERSION

    def __init__(
        self,
        case: Case,
        catalog: str | Path | Mapping[str, Any] | None = None,
    ) -> None:
        if not isinstance(case, Case):
            raise TypeError("case must be a validated metron.case.Case")
        self._case = case
        self._catalog = _resolve_catalog(catalog, case)

    @classmethod
    def from_file(
        cls,
        path: str | Path,
        *,
        catalog: str | Path | Mapping[str, Any] | None = None,
    ) -> "Metron":
        """Load a case file through the CLI's validation path."""
        try:
            case = load_case_file(path)
        except FileNotFoundError as exc:
            raise CaseValidationError([ValidationIssue(
                path="$", code="file_not_found", message=f"Case file not found: {path}",
            )]) from exc
        except (OSError, UnicodeError) as exc:
            raise CaseValidationError([ValidationIssue(
                path="$", code="file_unreadable", message=f"Could not read the case file: {exc}",
            )]) from exc
        return cls(case, catalog)

    @classmethod
    def from_dict(
        cls,
        document: Any,
        *,
        catalog: str | Path | Mapping[str, Any] | None = None,
    ) -> "Metron":
        """Validate an already-parsed case document.

        A top-level mapping is normalized to a dict. Any other value is passed
        through unchanged so the case parser reports its structured
        ``wrong_type`` error, and the strict schema and field validation always
        applies.
        """
        if isinstance(document, Mapping):
            document = dict(document)
        return cls(parse_case_document(document), catalog)

    @property
    def case(self) -> Case:
        return self._case

    @property
    def catalog(self) -> dict[str, Any] | None:
        return self._catalog

    def evaluate(self) -> Evaluation:
        """Run the existing solver over every material/thickness pair.

        Raises
        ------
        CaseValidationError
            With code ``invalid_catalog`` when a catalog record for modulus or
            density cannot be resolved to exactly one value at a candidate
            thickness. This is reported like any other catalog input problem,
            not as a numeric-range failure.
        """
        try:
            return evaluate_case(self._case, catalog=self._catalog)
        except CatalogResolutionError as exc:
            raise CaseValidationError(
                [ValidationIssue(path=exc.path, code="invalid_catalog", message=str(exc))]
            ) from exc

    def report(self) -> dict[str, object]:
        """Return the stable JSON-ready result envelope."""
        return report_dict(self.evaluate())

    def envelope(self) -> dict[str, object]:
        """Return the teaching load envelope as a JSON-ready payload.

        The envelope reports the applied tip load at which the deflection
        limit and the yield limit are each reached for every supplied material
        and stock thickness, plus the model-validity diagnostics. It uses the
        same catalog provenance as :meth:`report`: catalog-backed materials
        resolve through ``self.catalog`` and a pair whose yield evidence does
        not apply is withheld (null yield limit, non-passing) rather than
        estimated. It never replaces the solver result.

        Raises
        ------
        CaseValidationError
            With code ``catalog_required`` when a material carries a catalog
            ID and no catalog was supplied, ``invalid_catalog`` when a catalog
            record cannot be resolved, and ``numerical_range`` when a computed
            limit is not representable as a finite float.
        """
        try:
            return envelope_dict(self._case, catalog=self._catalog)
        except CatalogResolutionError as exc:
            raise CaseValidationError(
                [ValidationIssue(path=exc.path, code="invalid_catalog", message=str(exc))]
            ) from exc
        except EnvelopeError as exc:
            raise CaseValidationError(
                [ValidationIssue(path=exc.path, code=exc.code, message=str(exc))]
            ) from exc
        except NumericalRangeError as exc:
            raise CaseValidationError(
                [ValidationIssue(path="$", code="numerical_range", message=str(exc))]
            ) from exc
        except ValueError as exc:
            message = str(exc)
            code = "numerical_range" if "numerical range" in message else "invalid_case"
            raise CaseValidationError(
                [ValidationIssue(path="$.materials", code=code, message=message)]
            ) from exc

    def select(self) -> CandidateResult | None:
        """Return the selected candidate, or None when nothing is feasible."""
        return self.evaluate().selected
