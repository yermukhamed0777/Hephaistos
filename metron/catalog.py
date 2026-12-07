"""Load and validate material catalogs for the CLI and the public API."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def validate_catalog(document: object) -> dict[str, Any]:
    """Return the catalog mapping if its structure is usable.

    Only the shape the solver reads is checked here. Individual property
    records are screened during evaluation, so an unusable record cannot
    produce a supported selection.
    """
    if not isinstance(document, dict) or not isinstance(document.get("materials"), list):
        raise ValueError("Expected an object with a materials array.")
    for record in document["materials"]:
        if not isinstance(record, dict) or not isinstance(record.get("properties"), list):
            raise ValueError("Each material must have a properties array.")
        if any(not isinstance(prop, dict) for prop in record["properties"]):
            raise ValueError("Each property must be an object.")
    return document


def load_catalog_file(path: str | Path) -> dict[str, Any]:
    """Read a UTF-8/BOM catalog file. OSError and ValueError propagate."""
    return validate_catalog(json.loads(Path(path).read_text(encoding="utf-8-sig")))
