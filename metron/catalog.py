"""Load and validate material catalogs for the CLI and the public API."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Stable diagnostic codes for catalog records that cannot be resolved to one
# value. They reach users through the CLI's ``invalid_catalog`` error code and
# the API's matching ``CaseValidationError``; the code names the precise cause.
CODE_AMBIGUOUS_RECORD = "ambiguous_property_record"
CODE_INVALID_RECORD = "invalid_property_record"
CODE_DUPLICATE_MATERIAL = "duplicate_material_id"


class CatalogResolutionError(ValueError):
    """A catalog property cannot be resolved to exactly one deterministic value.

    Raised during evaluation because applicability depends on the candidate
    thickness. It is deliberately not a :class:`metron.solver.NumericalRangeError`:
    an ambiguous or unusable catalog record is bad input, not a numeric-range
    failure. The message is built from sorted details so it does not depend on
    the order of the records in the catalog.
    """

    def __init__(
        self,
        *,
        code: str,
        catalog_id: str,
        property_name: str | None,
        thickness_m: float | None,
        message: str,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.catalog_id = catalog_id
        self.property_name = property_name
        self.thickness_m = thickness_m

    @property
    def path(self) -> str:
        """JSON path of the offending catalog record for the error envelope."""
        base = f"$.catalog.materials[{self.catalog_id}]"
        if self.property_name is None:
            return base
        return f"{base}.properties[{self.property_name}]"


def validate_catalog(document: object) -> dict[str, Any]:
    """Return the catalog mapping if its structure is usable.

    Only the shape the solver reads is checked here. Individual property
    records are screened during evaluation, so an unusable record cannot
    produce a supported selection.

    Material ids must be unique: the solver looks a record up by id, so a
    duplicate id would make the resolved properties depend on record order.
    """
    if not isinstance(document, dict) or not isinstance(document.get("materials"), list):
        raise ValueError("Expected an object with a materials array.")
    seen_ids: set[str] = set()
    for record in document["materials"]:
        if not isinstance(record, dict) or not isinstance(record.get("properties"), list):
            raise ValueError("Each material must have a properties array.")
        if any(not isinstance(prop, dict) for prop in record["properties"]):
            raise ValueError("Each property must be an object.")
        material_id = record.get("id")
        if isinstance(material_id, str) and material_id.strip():
            key = material_id.strip()
            if key in seen_ids:
                raise ValueError(
                    f"Duplicate catalog material id {key!r}. Catalog ids must be "
                    "unique so that a property lookup cannot depend on record order."
                )
            seen_ids.add(key)
    return document


def load_catalog_file(path: str | Path) -> dict[str, Any]:
    """Read a UTF-8/BOM catalog file. OSError and ValueError propagate."""
    return validate_catalog(json.loads(Path(path).read_text(encoding="utf-8-sig")))
