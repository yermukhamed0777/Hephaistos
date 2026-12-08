# Third-party notices

The MIT license in [LICENSE](LICENSE) covers Hephaistos's original source code,
documentation and generated outputs. The material below comes from other
parties. It is listed with its source and the basis on which it is included.
Hephaistos does not relicense it.

No third-party source document is bundled in the repository, wheel or sdist.
The PDFs are referenced by URL only.

## Material property data

Files: `metron/data/materials_catalog.json`, `metron/data/test_catalog.json`
(also in the wheel and sdist), and the tables in `docs/`.

Sources:

- VTECH Materials Library: `TDS-AL-6061-T6-B221` Rev A, `TDS-AL-5052-H32-B209`
  Rev A, `TDS-AL-7075-T6-QQA250` Rev A (2026-04-07),
  https://vtechadvanced.com/wp-content/uploads/datasheets/
- Hydro Extrusion North America, *Alloy 6061*, revision 2019/01 (2/2019),
  https://www.hydro.com/Document/Index?id=560718&name=Alloy+6061.pdf
- Hulamin, *5052 Data Sheet* (rolled products),
  https://www.hulamin.com/sites/default/files/downloads/5052%20Data%20Sheet.pdf

Included: numeric property values (modulus, density, yield strength), the value
basis (minimum or typical), documented thickness intervals, product forms,
document titles, and short descriptions of the table row each value came from.

Basis: these are individual facts about materials, recorded with attribution.
No datasheet text is reproduced beyond short factual identifiers, and the
explanatory notes are Hephaistos's own wording. Facts and their citation are
not Hephaistos's to license. If a source is later shown to restrict reuse of
its tabulated values, the affected record must be removed or replaced.

Attribution: keep the source name and URL with each record, as the catalog does.

## Published cantilever measurements

Files: `benchmarks/cantilever/measured-comparison.md`,
`benchmarks/cantilever/published_comparison.py`,
`benchmarks/cantilever/published-load-deflection.svg` and `.png`.

Source: Peng, Giammarino, Totaram and Scelza, *The Deflection of Beams*
(2013), section 3.4.1 and Tables 7-8,
https://study-notes-pdfs.s3.us-west-2.amazonaws.com/24712662.pdf

Included: the reported specimen dimensions, modulus, 3.48 mm unloaded reading,
and five load/indicator pairs. Predictions, residuals, slopes and the plot are
Hephaistos's own analysis of those numbers.

Basis: measurements and dimensions are facts, attributed to the report's
authors. No page image or extended text from the report is included.

## Tool-generated files

- `benchmarks/cantilever/reference-arm.FCStd` was written by FreeCAD
  (LGPL-2.1-or-later).
- `benchmarks/cantilever/mesh-study.csv` records CalculiX (GPL-2.0) output.
- `benchmarks/cantilever/published-load-deflection.svg` and `.png` were drawn
  with matplotlib (BSD-style Matplotlib license).

These tools are not bundled. Their licenses cover the programs, not the data
written by them.

## Tools used but not distributed

FreeCAD (LGPL-2.1-or-later), CalculiX (GPL-2.0) and matplotlib (BSD-style) are
optional tools. The runtime dependency list of the package is empty; see
`pyproject.toml`.
