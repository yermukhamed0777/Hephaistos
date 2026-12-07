"""Reproduce the published-cantilever comparison and draw its load-deflection plot.

The specimen and readings are from Peng, Giammarino, Totaram and Scelza,
"The Deflection of Beams", section 3.4.1 and Tables 7-8. The measurements were
taken by that report's authors; this script only recomputes the prediction and
the residual from their reported dimensions, modulus and readings.

Run from the repository root:

    python benchmarks/cantilever/published_comparison.py

Requires matplotlib for the plot. The table is printed either way.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from metron.beam import tip_deflection

OUTPUT = Path(__file__).resolve().parent

# Published specimen (not the 4 mm Hephaistos teaching arm).
SPAN_M = 0.200            # load/measurement station from the clamp, as reported
WIDTH_M = 0.01899
THICKNESS_M = 0.00308
MODULUS_PA = 69e9         # reported value, held fixed
BASELINE_MM = 3.48       # unloaded dial-indicator reading
LOADS_N = (0.98, 1.96, 2.94, 3.92, 4.90)
INDICATOR_MM = (4.34, 5.14, 6.02, 6.92, 7.69)


def predict_mm(load_n: float) -> float:
    return 1000 * tip_deflection(load_n, SPAN_M, WIDTH_M, THICKNESS_M, MODULUS_PA)


def summarize() -> tuple[list[tuple[float, float, float, float]], dict[str, float]]:
    measured = [reading - BASELINE_MM for reading in INDICATOR_MM]
    predicted = [predict_mm(load) for load in LOADS_N]
    residuals = [actual - expected for actual, expected in zip(measured, predicted)]
    rmse = math.sqrt(sum(residual**2 for residual in residuals) / len(residuals))
    measured_slope = sum(load * actual for load, actual in zip(LOADS_N, measured)) / sum(
        load**2 for load in LOADS_N
    )
    predicted_slope = predicted[-1] / LOADS_N[-1]
    summary = {
        "rmse_mm": rmse,
        "measured_slope_mm_per_n": measured_slope,
        "predicted_slope_mm_per_n": predicted_slope,
        "slope_difference_percent": 100 * (measured_slope / predicted_slope - 1),
        "max_abs_residual_mm": max(abs(residual) for residual in residuals),
    }
    return list(zip(LOADS_N, measured, predicted, residuals)), summary


def _normalize_svg(path: Path) -> None:
    """Write LF line endings with no trailing whitespace, so reruns diff cleanly."""
    text = path.read_text(encoding="utf-8")
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines) + "\n")


def plot(rows, summary, svg: Path, png: Path | None) -> None:
    try:
        import matplotlib
    except ImportError:
        print("matplotlib is not installed; skipped the plot.")
        return

    matplotlib.use("Agg")
    matplotlib.rcParams["svg.hashsalt"] = "metron-cantilever"
    matplotlib.rcParams["svg.fonttype"] = "none"
    import matplotlib.pyplot as plt

    loads = [row[0] for row in rows]
    measured = [row[1] for row in rows]
    predicted = [row[2] for row in rows]

    figure, axes = plt.subplots(figsize=(6.4, 4.2), dpi=150)
    axes.plot(loads, predicted, "-", color="#1f4e79", label="Metron prediction (Euler-Bernoulli)")
    axes.plot(loads, measured, "o", color="#c00000", markersize=7,
              label="Measured (published dial readings, tared)")

    # Slope lines through the tared origin for both sets.
    axes.plot([0, loads[-1]], [0, summary["predicted_slope_mm_per_n"] * loads[-1]],
              ":", color="#1f4e79", linewidth=1)
    axes.plot([0, loads[-1]], [0, summary["measured_slope_mm_per_n"] * loads[-1]],
              ":", color="#c00000", linewidth=1)

    for load, actual, expected in zip(loads, measured, predicted):
        axes.annotate(f"{actual - expected:+.3f}", (load, actual), textcoords="offset points",
                      xytext=(6, -10), fontsize=7, color="#555555")

    axes.set_xlabel("Added tip load (N)")
    axes.set_ylabel(f"Tip deflection (mm), tared by the {BASELINE_MM} mm zero reading")
    axes.set_title(
        "Published cantilever: 18.99 x 3.08 mm aluminum, 200 mm span, E = 69 GPa\n"
        "metron prediction vs published measurements (not the 4 mm Hephaistos arm)"
    )
    axes.grid(True, linewidth=0.3, alpha=0.5)
    axes.legend(loc="upper left", fontsize=8)
    axes.set_xlim(0, loads[-1] + 0.2)
    axes.set_ylim(0, measured[-1] + 0.3)
    figure.tight_layout()
    figure.savefig(svg, metadata={"Date": None})
    _normalize_svg(svg)
    if png is not None:
        figure.savefig(png, metadata={"Software": None})
    print(f"Wrote {svg}" + (f" and {png}" if png else ""))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--svg", type=Path, default=OUTPUT / "published-load-deflection.svg")
    parser.add_argument("--png", type=Path, default=OUTPUT / "published-load-deflection.png")
    parser.add_argument("--no-png", action="store_true")
    args = parser.parse_args()

    rows, summary = summarize()
    print(f"{'Load (N)':>8} {'Measured (mm)':>13} {'Predicted (mm)':>14} {'Residual (mm)':>13}")
    for load, actual, expected, residual in rows:
        print(f"{load:8.2f} {actual:13.2f} {expected:14.3f} {residual:+13.3f}")
    print(
        f"\nRMSE {summary['rmse_mm']:.3f} mm, max |residual| "
        f"{summary['max_abs_residual_mm']:.3f} mm"
    )
    print(
        f"measured slope {summary['measured_slope_mm_per_n']:.3f} mm/N, "
        f"predicted slope {summary['predicted_slope_mm_per_n']:.3f} mm/N, "
        f"difference {summary['slope_difference_percent']:+.2f}%"
    )
    plot(rows, summary, args.svg, None if args.no_png else args.png)


if __name__ == "__main__":
    main()
