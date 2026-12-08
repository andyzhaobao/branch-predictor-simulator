#!/usr/bin/env python3
"""Draw the four graphs used in the analysis.

Reads the CSVs from run_experiments.py and writes these to graphs/ next to this
script, sized for a 6.5-inch-wide page:
  - gcc_bimodal.png, jpeg_bimodal.png, perl_bimodal.png (14 datapoints each)
  - gcc_gshare.png (203 datapoints in 14 curves)

Stops with an error if any required datapoint is missing, duplicated or unexpected.

Usage:
    python3 experiments/plot_graphs.py
"""

import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.patheffects as path_effects
import matplotlib.pyplot as plt

from run_experiments import (
    BIMODAL_BENCHMARKS,
    BIMODAL_CSV,
    GSHARE_BENCHMARK,
    GSHARE_CSV,
    M_VALUES,
    bimodal_points,
    gshare_points,
)

GRAPHS_DIR = Path(__file__).resolve().parent / "graphs"
PAGE_WIDTH_INCHES = 6.5
DPI = 300

SURFACE = "#ffffff"
TEXT_PRIMARY = "#0b0b0b"
TEXT_SECONDARY = "#52514e"
GRID = "#e4e2dc"
AXIS = "#b9b7ae"
SINGLE_SERIES_COLOR = "#2a78d6"

# m is an ordered size, so curves go light to dark as the table grows. Fourteen
# blues can't be told apart on their own, so each curve also gets a marker shape
# and a label at its end. Curves sharing a shape are 7 color steps apart.
CURVE_COLORS = dict(
    zip(
        M_VALUES,
        (
            "#86b6ef", "#75aced", "#64a1ea", "#5397e7", "#3f8be5", "#3280de", "#2976d2",
            "#266cc3", "#2062b4", "#1b59a6", "#185097", "#134789", "#0f3e7a", "#0d366b",
        ),
    )
)
CURVE_MARKERS = dict(zip(M_VALUES, "osD^vPX" * 2))

Y_LABEL = "Branch misprediction rate (%)"


def read_rows(path):
    if not path.exists():
        sys.exit(f"ERROR: {path} not found. Run run_experiments.py first.")
    with open(path, newline="") as source:
        return list(csv.DictReader(source))


def check_points(path, found, expected):
    """Require exactly one measurement for each expected datapoint."""
    problems = []
    missing = sorted(set(expected) - set(found))
    unexpected = sorted(set(found) - set(expected))
    duplicates = sorted({point for point in found if found.count(point) > 1})
    if missing:
        problems.append(f"missing {missing}")
    if unexpected:
        problems.append(f"unexpected {unexpected}")
    if duplicates:
        problems.append(f"duplicated {duplicates}")
    if problems:
        sys.exit(f"ERROR: {path} has the wrong datapoints: " + "; ".join(problems))


def load_bimodal():
    """Return {benchmark: {m: rate}}."""
    rows = read_rows(BIMODAL_CSV)
    points = [(row["benchmark"], int(row["m"])) for row in rows]
    check_points(BIMODAL_CSV, points, bimodal_points())
    rates = {benchmark: {} for benchmark in BIMODAL_BENCHMARKS}
    for (benchmark, m), row in zip(points, rows):
        rates[benchmark][m] = float(row["misprediction_rate_percent"])
    return rates


def load_gshare():
    """Return {m: {n: rate}}."""
    rows = read_rows(GSHARE_CSV)
    points = [(int(row["m"]), int(row["n"])) for row in rows]
    check_points(GSHARE_CSV, points, gshare_points())
    rates = {m: {} for m in M_VALUES}
    for (m, n), row in zip(points, rows):
        rates[m][n] = float(row["misprediction_rate_percent"])
    return rates


def new_axes(height_inches, title, x_label, x_ticks):
    figure, axes = plt.subplots(figsize=(PAGE_WIDTH_INCHES, height_inches))
    figure.patch.set_facecolor(SURFACE)
    axes.set_facecolor(SURFACE)
    axes.set_title(title, loc="left", fontsize=11, fontweight="bold", color=TEXT_PRIMARY)
    axes.set_xlabel(x_label, fontsize=9, color=TEXT_SECONDARY)
    axes.set_ylabel(Y_LABEL, fontsize=9, color=TEXT_SECONDARY)
    axes.set_xticks(list(x_ticks))
    axes.tick_params(labelsize=8, colors=TEXT_SECONDARY, length=0)
    axes.grid(True, color=GRID, linewidth=0.5, linestyle="-")
    axes.set_axisbelow(True)
    axes.spines[["top", "right"]].set_visible(False)
    axes.spines[["left", "bottom"]].set_color(AXIS)
    axes.spines[["left", "bottom"]].set_linewidth(0.5)
    return figure, axes


def save(figure, filename):
    GRAPHS_DIR.mkdir(exist_ok=True)
    path = GRAPHS_DIR / filename
    figure.savefig(path, dpi=DPI, facecolor=SURFACE, bbox_inches="tight", pad_inches=0.08)
    plt.close(figure)
    return path


def plot_bimodal(benchmark, rates):
    title = f"{benchmark}, bimodal"
    figure, axes = new_axes(3.6, title, "m", M_VALUES)
    m_values = sorted(rates)
    axes.plot(
        m_values,
        [rates[m] for m in m_values],
        color=SINGLE_SERIES_COLOR,
        linewidth=1.5,
        solid_capstyle="round",
        solid_joinstyle="round",
        marker="o",
        markersize=6,
        markeredgecolor=SURFACE,
        markeredgewidth=1,
    )
    axes.margins(x=0.03, y=0.08)
    path = save(figure, f"{benchmark}_bimodal.png")
    print(f"{title}: {len(m_values)} datapoints -> {path}")


def plot_gshare(rates):
    title = f"{GSHARE_BENCHMARK}, gshare"
    figure, axes = new_axes(5.0, title, "n", range(0, 21))
    datapoints = 0
    for m in M_VALUES:
        n_values = sorted(rates[m])
        y_values = [rates[m][n] for n in n_values]
        datapoints += len(n_values)
        axes.plot(
            n_values,
            y_values,
            label=str(m),
            color=CURVE_COLORS[m],
            linewidth=1.25,
            solid_capstyle="round",
            solid_joinstyle="round",
            marker=CURVE_MARKERS[m],
            markersize=4.5,
            markeredgecolor=SURFACE,
            markeredgewidth=0.4,
        )
        axes.annotate(
            str(m),
            (n_values[-1], y_values[-1]),
            xytext=(4, 0),
            textcoords="offset points",
            fontsize=6.5,
            va="center",
            color=TEXT_PRIMARY,
            zorder=10,
            path_effects=[path_effects.withStroke(linewidth=1.5, foreground=SURFACE)],
        )
    axes.set_xlim(-0.6, 21)
    axes.margins(y=0.04)
    legend = axes.legend(
        title="m",
        loc="center left",
        bbox_to_anchor=(1.01, 0.5),
        frameon=False,
        fontsize=7.5,
        title_fontsize=8.5,
        handlelength=2.4,
        labelspacing=0.5,
        labelcolor=TEXT_PRIMARY,
    )
    legend.get_title().set_color(TEXT_SECONDARY)
    path = save(figure, f"{GSHARE_BENCHMARK}_gshare.png")
    print(f"{title}: {datapoints} datapoints in {len(rates)} curves -> {path}")


def main():
    bimodal = load_bimodal()
    gshare = load_gshare()
    for benchmark in BIMODAL_BENCHMARKS:
        plot_bimodal(benchmark, bimodal[benchmark])
    plot_gshare(gshare)


if __name__ == "__main__":
    main()
