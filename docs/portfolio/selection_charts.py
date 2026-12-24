"""Generate the portfolio selection charts and the real-vs-synthetic figure.

The mass and governing-region charts use the teaching cantilever geometry from
``cases/support_arm_reference.json`` together with cited public screening
properties for 6061-T6, 5052-H32 and mild steel represented by ASTM A36.
Those values are not catalog records, not mill certificates, and not design
allowables.

The comparison figure plots only the invented readings already recorded in
``benchmarks/cantilever/synthetic-comparison.md``. No real Hephaistos bench
curve is drawn, because issue #5 has no committed readings.

Run from the repository root:

    python docs/portfolio/selection_charts.py

The script uses only the Python standard library.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from metron.beam import beam_mass, tip_deflection, yield_safety_factor, maximum_bending_stress

OUTPUT = Path(__file__).resolve().parent

# Teaching cantilever, matching cases/support_arm_reference.json.
LENGTH_M = 0.100
WIDTH_M = 0.020
FORCE_N = 10.0
MAX_DEFLECTION_M = 0.00050
MIN_SAFETY_FACTOR = 2.0
TEACHING_THICKNESSES_MM = (3.0, 4.0, 5.0)

# Cited public screening values. See selection-charts.md for locators.
# 6061-T6: Aluminum Association typical values reproduced by Anchor Harvey / Glemco.
# 5052-H32: Gabrian 5052 alloy properties sheet.
# Mild steel: ASTM A36 row in Engineering ToolBox, density from the same site's
# steel row and SSAB's approximate steel density.
MATERIALS = (
    {
        "id": "6061-T6",
        "name": "6061-T6",
        "color": "#1f4e79",
        "elastic_modulus_pa": 68.9e9,
        "density_kg_m3": 2700.0,
        "yield_strength_pa": 276e6,
        "yield_basis": "AA typical",
    },
    {
        "id": "5052-H32",
        "name": "5052-H32",
        "color": "#c47b17",
        "dash": "6 3",
        "elastic_modulus_pa": 70.3e9,
        "density_kg_m3": 2680.0,
        "yield_strength_pa": 193e6,
        "yield_basis": "published typical",
    },
    {
        "id": "A36",
        "name": "Mild steel (ASTM A36)",
        "color": "#4a4a4a",
        "elastic_modulus_pa": 200e9,
        "density_kg_m3": 7850.0,
        "yield_strength_pa": 250e6,
        "yield_basis": "listed A36 yield",
    },
)


def min_thickness_deflection_m(modulus_pa: float) -> float:
    """Smallest t that meets the tip-deflection limit: t = (4 F L^3 / (E b δ_max))^(1/3)."""
    return (4.0 * FORCE_N * LENGTH_M**3 / (modulus_pa * WIDTH_M * MAX_DEFLECTION_M)) ** (1.0 / 3.0)


def min_thickness_yield_m(yield_pa: float) -> float:
    """Smallest t that meets the yield safety factor: t = sqrt(6 F L SF_min / (b S_y))."""
    return math.sqrt(6.0 * FORCE_N * LENGTH_M * MIN_SAFETY_FACTOR / (WIDTH_M * yield_pa))


def crossover_thickness_m(modulus_pa: float, yield_pa: float) -> float:
    """Thickness at which the deflection and yield load limits are equal."""
    return (2.0 * yield_pa * LENGTH_M**2) / (
        3.0 * MIN_SAFETY_FACTOR * MAX_DEFLECTION_M * modulus_pa
    )


def deflection_load_limit_n(modulus_pa: float, thickness_m: float) -> float:
    """Tip load that reaches the deflection limit at this thickness."""
    inertia = WIDTH_M * thickness_m**3 / 12.0
    return MAX_DEFLECTION_M * 3.0 * modulus_pa * inertia / LENGTH_M**3


def yield_load_limit_n(yield_pa: float, thickness_m: float) -> float:
    """Tip load that reaches the minimum yield safety factor at this thickness."""
    return yield_pa * WIDTH_M * thickness_m**2 / (6.0 * LENGTH_M * MIN_SAFETY_FACTOR)


def mass_g(density_kg_m3: float, thickness_m: float) -> float:
    return 1000.0 * beam_mass(density_kg_m3, WIDTH_M, thickness_m, LENGTH_M)


def candidate_row(material: dict, thickness_mm: float) -> dict:
    thickness_m = thickness_mm / 1000.0
    deflection_m = tip_deflection(
        FORCE_N, LENGTH_M, WIDTH_M, thickness_m, material["elastic_modulus_pa"]
    )
    stress_pa = maximum_bending_stress(FORCE_N, LENGTH_M, WIDTH_M, thickness_m)
    safety = yield_safety_factor(material["yield_strength_pa"], stress_pa)
    deflection_util = deflection_m / MAX_DEFLECTION_M
    yield_util = MIN_SAFETY_FACTOR / safety
    if abs(deflection_util - yield_util) <= 1e-12:
        governing = "both"
    elif deflection_util > yield_util:
        governing = "deflection"
    else:
        governing = "yield"
    return {
        "material_id": material["id"],
        "thickness_mm": thickness_mm,
        "mass_g": mass_g(material["density_kg_m3"], thickness_m),
        "deflection_mm": 1000.0 * deflection_m,
        "safety_factor": safety,
        "deflection_passes": deflection_m <= MAX_DEFLECTION_M,
        "yield_passes": safety >= MIN_SAFETY_FACTOR,
        "governing": governing,
        "feasible": deflection_m <= MAX_DEFLECTION_M and safety >= MIN_SAFETY_FACTOR,
    }


def material_summary(material: dict) -> dict:
    t_def = min_thickness_deflection_m(material["elastic_modulus_pa"])
    t_yield = min_thickness_yield_m(material["yield_strength_pa"])
    t_min = max(t_def, t_yield)
    t_cross = crossover_thickness_m(material["elastic_modulus_pa"], material["yield_strength_pa"])
    teaching = [candidate_row(material, thickness) for thickness in TEACHING_THICKNESSES_MM]
    feasible_teaching = [row for row in teaching if row["feasible"]]
    selected = min(feasible_teaching, key=lambda row: (row["mass_g"], row["thickness_mm"])) if feasible_teaching else None
    return {
        "material": material,
        "t_def_mm": 1000.0 * t_def,
        "t_yield_mm": 1000.0 * t_yield,
        "t_min_mm": 1000.0 * t_min,
        "t_crossover_mm": 1000.0 * t_cross,
        "mass_at_t_min_g": mass_g(material["density_kg_m3"], t_min),
        "governing_at_t_min": "deflection" if t_def > t_yield else "yield",
        "teaching": teaching,
        "selected_teaching": selected,
    }


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _write_svg(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


class _Scale:
    def __init__(self, data_min: float, data_max: float, pixel_min: float, pixel_max: float) -> None:
        self.data_min = data_min
        self.data_max = data_max
        self.pixel_min = pixel_min
        self.pixel_max = pixel_max

    def __call__(self, value: float) -> float:
        span = self.data_max - self.data_min
        return self.pixel_min + (value - self.data_min) / span * (self.pixel_max - self.pixel_min)


def _polyline(points: list[tuple[float, float]], color: str, width: float = 2.0, dash: str | None = None) -> str:
    coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<polyline fill="none" stroke="{color}" stroke-width="{width}" '
        f'stroke-linejoin="round" stroke-linecap="round"{dash_attr} points="{coords}"/>'
    )


def write_mass_chart(path: Path, summaries: list[dict]) -> None:
    width, height = 860, 520
    left, right, top, bottom = 72, 620, 86, 410
    x = _Scale(2.0, 8.0, left, right)
    y = _Scale(0.0, 90.0, bottom, top)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">',
        "<title>Mass versus thickness for 6061-T6, 5052-H32 and mild steel</title>",
        '<rect width="100%" height="100%" fill="#f7f5f0"/>',
        '<g font-family="DejaVu Sans, Liberation Sans, sans-serif" fill="#1d1d1d">',
        '<text x="24" y="28" font-size="18" font-weight="bold">Mass versus stock thickness</text>',
        '<text x="24" y="48" font-size="12">Teaching cantilever: L = 100 mm, b = 20 mm, F = 10 N, delta_max = 0.50 mm, SF_min = 2.0</text>',
        '<text x="24" y="66" font-size="11" fill="#555555">Cited public screening values. Not catalog records, mill certificates or design allowables.</text>',
        f'<rect x="{left}" y="{top}" width="{right - left}" height="{bottom - top}" fill="#ffffff" stroke="#c8c2b6"/>',
    ]
    for tick in (2, 3, 4, 5, 6, 7, 8):
        px = x(tick)
        lines.append(f'<line x1="{px:.2f}" y1="{top}" x2="{px:.2f}" y2="{bottom}" stroke="#ece7dc"/>')
        lines.append(f'<text x="{px:.2f}" y="{bottom + 16}" font-size="11" text-anchor="middle">{tick}</text>')
    for tick in (0, 15, 30, 45, 60, 75, 90):
        py = y(tick)
        lines.append(f'<line x1="{left}" y1="{py:.2f}" x2="{right}" y2="{py:.2f}" stroke="#ece7dc"/>')
        lines.append(f'<text x="{left - 8}" y="{py + 4:.2f}" font-size="11" text-anchor="end">{tick}</text>')
    lines.append(
        f'<text x="{(left + right) / 2:.1f}" y="{bottom + 36}" font-size="12" text-anchor="middle">Stock thickness t (mm)</text>'
    )
    lines.append(
        f'<text x="20" y="{(top + bottom) / 2:.1f}" font-size="12" text-anchor="middle" '
        f'transform="rotate(-90 20 {(top + bottom) / 2:.1f})">Mass of 100 mm × 20 mm arm (g)</text>'
    )

    thicknesses = [2.0 + 0.05 * i for i in range(121)]
    legend_y = 92
    for summary in summaries:
        material = summary["material"]
        color = material["color"]
        points = [(x(t), y(mass_g(material["density_kg_m3"], t / 1000.0))) for t in thicknesses]
        lines.append(_polyline(points, color, 2.2, dash=material.get("dash")))
        t_min = summary["t_min_mm"]
        if 2.0 <= t_min <= 8.0:
            px = x(t_min)
            lines.append(
                f'<line x1="{px:.2f}" y1="{top}" x2="{px:.2f}" y2="{bottom}" '
                f'stroke="{color}" stroke-width="1" stroke-dasharray="3 3"/>'
            )
            lines.append(
                f'<circle cx="{px:.2f}" cy="{y(summary["mass_at_t_min_g"]):.2f}" r="4.5" '
                f'fill="#ffffff" stroke="{color}" stroke-width="2"/>'
            )
        for row in summary["teaching"]:
            fill = color if row["feasible"] else "#ffffff"
            lines.append(
                f'<circle cx="{x(row["thickness_mm"]):.2f}" cy="{y(row["mass_g"]):.2f}" r="4" '
                f'fill="{fill}" stroke="{color}" stroke-width="1.6"/>'
            )
        selected = summary["selected_teaching"]
        if selected is not None:
            lines.append(
                f'<circle cx="{x(selected["thickness_mm"]):.2f}" cy="{y(selected["mass_g"]):.2f}" '
                f'r="7" fill="none" stroke="{color}" stroke-width="1.6"/>'
            )
        lines.append(f'<rect x="648" y="{legend_y - 8}" width="14" height="4" fill="{color}"/>')
        lines.append(
            f'<text x="668" y="{legend_y}" font-size="11">{_escape(material["name"])}</text>'
        )
        legend_y += 18

    lines.extend(
        [
            '<text x="648" y="168" font-size="10" fill="#555555">Open circle: continuous t_min</text>',
            '<text x="648" y="184" font-size="10" fill="#555555">Filled: 3/4/5 mm stock that passes</text>',
            '<text x="648" y="200" font-size="10" fill="#555555">Hollow: 3/4/5 mm stock rejected</text>',
            '<text x="648" y="216" font-size="10" fill="#555555">Ring: lightest passing teaching stock</text>',
            '<text x="648" y="248" font-size="10" fill="#555555">Dashed vertical: continuous</text>',
            '<text x="648" y="262" font-size="10" fill="#555555">minimum feasible thickness</text>',
            '<text x="24" y="468" font-size="11">At 10 N, deflection sets the minimum thickness for all three materials. A36 is thinner at its stiffness limit, and denser, so it is heavier.</text>',
            '<text x="24" y="488" font-size="11" fill="#555555">Sources and the independent hand check are in docs/portfolio/selection-charts.md.</text>',
            "</g>",
            "</svg>",
        ]
    )
    _write_svg(path, lines)


def write_governing_chart(path: Path, summaries: list[dict]) -> None:
    width, height = 1000, 470
    y_max = 400.0
    t_max = 35.0
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">',
        "<title>Deflection-governed and yield-governed regions versus thickness and tip load</title>",
        '<rect width="100%" height="100%" fill="#f7f5f0"/>',
        '<g font-family="DejaVu Sans, Liberation Sans, sans-serif" fill="#1d1d1d">',
        '<text x="24" y="26" font-size="18" font-weight="bold">Deflection-governed and yield-governed regions</text>',
        '<text x="24" y="46" font-size="12">Each panel: allowable tip load versus thickness. Feasible designs lie below both limit curves. The lower curve governs.</text>',
        '<text x="24" y="62" font-size="11" fill="#555555">Cited screening values for the teaching arm. Curves are clipped at 400 N. Numerical model limits only; not a physical validation.</text>',
    ]
    panel_w = 292
    thicknesses = [1.5 + 0.1 * i for i in range(336)]  # 1.5 to 35.0 mm
    for index, summary in enumerate(summaries):
        material = summary["material"]
        origin_x = 28 + index * 322
        left, right, top, bottom = origin_x + 46, origin_x + panel_w, 100, 338
        x = _Scale(1.5, t_max, left, right)
        y = _Scale(0.0, y_max, bottom, top)
        lines.append(
            f'<text x="{(left + right) / 2:.1f}" y="88" font-size="13" font-weight="bold" text-anchor="middle">'
            f'{_escape(material["name"])}</text>'
        )
        lines.append(
            f'<rect x="{left}" y="{top}" width="{right - left}" height="{bottom - top}" fill="#ffffff" stroke="#c8c2b6"/>'
        )
        for t_mm in thicknesses[:-1]:
            t_m = t_mm / 1000.0
            f_def = min(y_max, deflection_load_limit_n(material["elastic_modulus_pa"], t_m))
            f_yield = min(y_max, yield_load_limit_n(material["yield_strength_pa"], t_m))
            f_gov = min(f_def, f_yield)
            x0, x1 = x(t_mm), x(min(t_max, t_mm + 0.1))
            y0, y1 = y(f_gov), y(0.0)
            fill = "#d9e6f2" if f_def <= f_yield else "#f3e0c4"
            lines.append(
                f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{max(x1 - x0, 0.4):.2f}" '
                f'height="{max(y1 - y0, 0.0):.2f}" fill="{fill}"/>'
            )
        def_points = []
        yield_points = []
        for t_mm in thicknesses:
            t_m = t_mm / 1000.0
            def_points.append((x(t_mm), y(min(y_max, deflection_load_limit_n(material["elastic_modulus_pa"], t_m)))))
            yield_points.append((x(t_mm), y(min(y_max, yield_load_limit_n(material["yield_strength_pa"], t_m)))))
        lines.append(_polyline(def_points, "#1f4e79", 2.0))
        lines.append(_polyline(yield_points, "#a33b20", 2.0, dash="5 3"))
        y10 = y(FORCE_N)
        lines.append(
            f'<line x1="{left}" y1="{y10:.2f}" x2="{right}" y2="{y10:.2f}" stroke="#2f6f3e" stroke-width="1.2"/>'
        )
        lines.append(f'<text x="{left + 4}" y="{y10 - 4:.2f}" font-size="9" fill="#2f6f3e">10 N</text>')
        t_cross = summary["t_crossover_mm"]
        if 1.5 <= t_cross <= t_max:
            px = x(t_cross)
            lines.append(
                f'<line x1="{px:.2f}" y1="{top}" x2="{px:.2f}" y2="{bottom}" stroke="#666666" stroke-dasharray="2 3"/>'
            )
        for tick in (5, 10, 15, 20, 25, 30, 35):
            px = x(tick)
            lines.append(f'<text x="{px:.2f}" y="{bottom + 14}" font-size="10" text-anchor="middle">{tick}</text>')
        for tick in (0, 100, 200, 300, 400):
            py = y(tick)
            lines.append(f'<text x="{left - 6}" y="{py + 3:.2f}" font-size="10" text-anchor="end">{tick}</text>')
        lines.append(
            f'<text x="{(left + right) / 2:.1f}" y="{bottom + 30}" font-size="11" text-anchor="middle">Thickness t (mm)</text>'
        )
        lines.append(
            f'<text x="{origin_x + 10}" y="{(top + bottom) / 2:.1f}" font-size="11" text-anchor="middle" '
            f'transform="rotate(-90 {origin_x + 10} {(top + bottom) / 2:.1f})">Tip load F (N)</text>'
        )
        lines.append(
            f'<text x="{left}" y="384" font-size="10">t_delta = {summary["t_def_mm"]:.2f} mm; '
            f't_yield = {summary["t_yield_mm"]:.2f} mm</text>'
        )
        lines.append(
            f'<text x="{left}" y="398" font-size="10">Crossover t = {summary["t_crossover_mm"]:.1f} mm</text>'
        )

    lines.extend(
        [
            '<rect x="36" y="424" width="12" height="12" fill="#d9e6f2" stroke="#c8c2b6"/>',
            '<text x="54" y="434" font-size="11">Feasible, deflection governs</text>',
            '<rect x="230" y="424" width="12" height="12" fill="#f3e0c4" stroke="#c8c2b6"/>',
            '<text x="248" y="434" font-size="11">Feasible, yield governs</text>',
            '<line x1="430" y1="430" x2="458" y2="430" stroke="#1f4e79" stroke-width="2"/>',
            '<text x="464" y="434" font-size="11">Deflection limit</text>',
            '<line x1="560" y1="430" x2="588" y2="430" stroke="#a33b20" stroke-width="2" stroke-dasharray="5 3"/>',
            '<text x="594" y="434" font-size="11">Yield-SF limit</text>',
            '<text x="720" y="434" font-size="11">Dashed vertical: crossover thickness</text>',
            '<text x="24" y="456" font-size="11" fill="#555555">At the 10 N teaching load, 3-5 mm stock is deflection-governed for all three materials. Yield governs only after the crossover thickness, at much higher load.</text>',
            "</g>",
            "</svg>",
        ]
    )
    _write_svg(path, lines)


def _load_synthetic_comparison():
    path = ROOT / "benchmarks" / "cantilever" / "synthetic_comparison.py"
    spec = importlib.util.spec_from_file_location("synthetic_comparison", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_comparison_chart(path: Path) -> None:
    comparison = _load_synthetic_comparison()
    rows, summary = comparison.summarize()
    width, height = 880, 470
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">',
        "<title>Synthetic comparison beside the missing real bench curve</title>",
        '<rect width="100%" height="100%" fill="#f7f5f0"/>',
        '<g font-family="DejaVu Sans, Liberation Sans, sans-serif" fill="#1d1d1d">',
        '<text x="24" y="26" font-size="18" font-weight="bold">Synthetic comparison and the missing real curve</text>',
        '<text x="24" y="46" font-size="12">Left: invented Hephaistos workflow data. Right: no real readings are available to plot.</text>',
    ]

    # Left panel: synthetic data already in the repo.
    left, right, top, bottom = 70, 410, 92, 330
    x = _Scale(0.0, 5.4, left, right)
    y = _Scale(0.0, 4.8, bottom, top)
    lines.append(
        f'<text x="{(left + right) / 2:.1f}" y="80" font-size="13" font-weight="bold" text-anchor="middle">Synthetic specimen (invented)</text>'
    )
    lines.append(f'<rect x="{left}" y="{top}" width="{right - left}" height="{bottom - top}" fill="#ffffff" stroke="#c8c2b6"/>')
    for tick in (0, 1, 2, 3, 4, 5):
        px = x(tick)
        lines.append(f'<text x="{px:.2f}" y="{bottom + 16}" font-size="10" text-anchor="middle">{tick}</text>')
    for tick in (0, 1, 2, 3, 4):
        py = y(tick)
        lines.append(f'<line x1="{left}" y1="{py:.2f}" x2="{right}" y2="{py:.2f}" stroke="#ece7dc"/>')
        lines.append(f'<text x="{left - 6}" y="{py + 3:.2f}" font-size="10" text-anchor="end">{tick}</text>')
    pred_pts = [(x(load), y(predicted)) for load, _measured, predicted, _residual in rows]
    meas_pts = [(x(load), y(measured)) for load, measured, _predicted, _residual in rows]
    lines.append(_polyline([(x(0), y(0)), (x(5), y(summary["predicted_slope_mm_per_n"] * 5))], "#1f4e79", 1.4, dash="2 3"))
    lines.append(_polyline(pred_pts, "#1f4e79", 2.0))
    for px, py in meas_pts:
        lines.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="4" fill="#c00000"/>')
    lines.append(f'<text x="{(left + right) / 2:.1f}" y="{bottom + 34}" font-size="11" text-anchor="middle">Tip load (N)</text>')
    lines.append(
        f'<text x="22" y="{(top + bottom) / 2:.1f}" font-size="11" text-anchor="middle" '
        f'transform="rotate(-90 22 {(top + bottom) / 2:.1f})">Tared deflection (mm)</text>'
    )
    lines.append('<text x="78" y="118" font-size="10" fill="#1f4e79">Line: Metron prediction</text>')
    lines.append('<text x="78" y="132" font-size="10" fill="#c00000">Points: invented dial readings</text>')

    # Right panel: empty, labeled as missing real data.
    left, right, top, bottom = 500, 840, 92, 330
    lines.append(
        f'<text x="{(left + right) / 2:.1f}" y="80" font-size="13" font-weight="bold" text-anchor="middle">Real / in-house bench</text>'
    )
    lines.append(f'<rect x="{left}" y="{top}" width="{right - left}" height="{bottom - top}" fill="#ffffff" stroke="#c8c2b6"/>')
    lines.append(f'<text x="{(left + right) / 2:.1f}" y="190" font-size="13" text-anchor="middle">No real curve is plotted.</text>')
    lines.append(f'<text x="{(left + right) / 2:.1f}" y="212" font-size="12" text-anchor="middle">Issue #5 readings are not in the repository.</text>')
    lines.append(f'<text x="{(left + right) / 2:.1f}" y="232" font-size="12" text-anchor="middle">The bench table in bench-procedure.md is blank.</text>')
    lines.append(f'<text x="{(left + right) / 2:.1f}" y="252" font-size="12" text-anchor="middle">A fabricated measured series would be false.</text>')
    lines.append(f'<text x="{(left + right) / 2:.1f}" y="{bottom + 34}" font-size="11" text-anchor="middle">Awaiting equipment</text>')

    lines.extend(
        [
            '<text x="24" y="400" font-size="11">The left panel repeats the synthetic workflow already recorded in benchmarks/cantilever/synthetic-comparison.md.</text>',
            '<text x="24" y="418" font-size="11">Those residuals show that the comparison script runs. They are not evidence about a real beam, clamp or alloy.</text>',
            '<text x="24" y="442" font-size="11" fill="#555555">See docs/portfolio/real-vs-synthetic.md. Physical validation remains pending under issue #5.</text>',
            "</g>",
            "</svg>",
        ]
    )
    _write_svg(path, lines)


def print_tables(summaries: list[dict]) -> None:
    print("Teaching cantilever screening, cited public properties, F = 10 N")
    print(
        f"{'Material':<22} {'t_d (mm)':>9} {'t_y (mm)':>9} {'t_x (mm)':>9} "
        f"{'m(t_min)':>10} {'3/4/5 mm selection'}"
    )
    for summary in summaries:
        selected = summary["selected_teaching"]
        selected_text = (
            f"{selected['thickness_mm']:.0f} mm, {selected['mass_g']:.3f} g"
            if selected
            else "none"
        )
        print(
            f"{summary['material']['name']:<22} {summary['t_def_mm']:9.3f} "
            f"{summary['t_yield_mm']:9.3f} {summary['t_crossover_mm']:9.2f} "
            f"{summary['mass_at_t_min_g']:10.3f} {selected_text}"
        )
        for row in summary["teaching"]:
            status = "pass" if row["feasible"] else "fail"
            print(
                f"    {row['thickness_mm']:.0f} mm  mass {row['mass_g']:.3f} g  "
                f"δ {row['deflection_mm']:.4f} mm  SF {row['safety_factor']:.3f}  "
                f"{status}, governs {row['governing']}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    summaries = [material_summary(material) for material in MATERIALS]
    print_tables(summaries)
    mass_path = args.output_dir / "mass-vs-thickness.svg"
    region_path = args.output_dir / "governing-regions.svg"
    comparison_path = args.output_dir / "real-vs-synthetic.svg"
    write_mass_chart(mass_path, summaries)
    write_governing_chart(region_path, summaries)
    write_comparison_chart(comparison_path)
    print(f"Wrote {mass_path}")
    print(f"Wrote {region_path}")
    print(f"Wrote {comparison_path}")


if __name__ == "__main__":
    main()
