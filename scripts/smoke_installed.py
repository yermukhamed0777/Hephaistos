"""Smoke-test an installed Hephaistos wheel from outside the checkout.

Usage: python scripts/smoke_installed.py CASE.json

Checks the public API, the packaged material catalog and the Markdown report
renderer. Writes result.json and report.md into the current directory.
"""

from __future__ import annotations

import json
import sys
from importlib import resources
from pathlib import Path

from hephaistos import Metron, __version__
from metron.report_markdown import render_markdown


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    case = Path(arguments[0])

    catalog_resource = resources.files("metron").joinpath("data/materials_catalog.json")
    catalog = json.loads(catalog_resource.read_text(encoding="utf-8"))
    assert catalog["materials"], "packaged catalog is empty"

    result = Metron.from_file(case, catalog=catalog).report()
    assert result["status"] == "feasible", result["status"]
    assert result["selection"]["selected"] is not None

    markdown = render_markdown(result)
    assert "Governing constraint (numerical)" in markdown

    Path("result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    Path("report.md").write_text(markdown, encoding="utf-8", newline="\n")
    print(
        f"hephaistos {__version__}: API, packaged catalog and Markdown report OK "
        f"({result['selection']['selected']['material_id']} at "
        f"{result['selection']['selected']['thickness_mm_display']} mm)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
