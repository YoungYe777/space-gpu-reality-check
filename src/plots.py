"""Matplotlib figures for the project, one function per chart.

Every function takes tables that were already computed (by src/analysis.py and the
other modules), draws one figure and returns it. The notebook, the Streamlit app,
the build script and the report all call these same functions, so a chart looks
the same everywhere and there is only one place to fix it.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from src.analysis import (CLAIMED_MULTIPLIER, LAUNCH_TARGETS, LEO_SUNLIT_FRACTION,
                          fitted_counts, year_reached)

FIGURE_DIR = Path(__file__).resolve().parent.parent / "figures"

# ---------------------------------------------------------------- shared style
BLUE, ORANGE, AQUA, YELLOW = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
INK, SECONDARY, MUTED, GRID = "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
COLORS = {"desert": ORANGE, "data_center": BLUE, "custom": AQUA}
LABELS = {"desert": "Best-sun desert site", "data_center": "Real data-center location",
          "custom": "Custom location"}

# one-hue ramp for magnitudes (light = little energy, dark = a lot)
BLUE_RAMP = LinearSegmentedColormap.from_list(
    "blue_ramp", ["#fcfcfb", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])
# two-hue ramp with a neutral middle for correlations (-1 red, 0 gray, +1 blue)
RED_GRAY_BLUE = LinearSegmentedColormap.from_list(
    "red_gray_blue", ["#8f1f1f", "#e34948", "#f0efec", "#2a78d6", "#104281"])

MONTH_NAMES = [pd.Timestamp(2000, month, 1).strftime("%b") for month in range(1, 13)]


def set_style():
    """Apply the shared chart style (light grid, no top/right frame, muted axis text).

    Called once when this module is imported, so every figure in the notebook, the
    app and the report uses the same look.
    """
    plt.rcParams.update({
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#c3c2b7", "axes.labelcolor": SECONDARY,
        "axes.titlesize": 11, "axes.titleweight": "bold",
        "xtick.color": MUTED, "ytick.color": SECONDARY,
        "grid.color": GRID, "axes.axisbelow": True, "font.size": 10,
        "figure.facecolor": "white", "savefig.facecolor": "white",
    })


set_style()


def save_figure(fig, name):
    """Save a figure as figures/<name>.png, close it and return the file path.

    Closing matters in the build script: it draws about ten figures in a row and
    open figures would pile up in memory.
    """
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURE_DIR / f"{name}.png"
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return path


# ---------------------------------------------------------------- Q1
def plot_q1_multipliers(q1):
    """Horizontal bars of the space multiplier per site with the claimed 5x as a dashed line.

    Bars are coloured by site category; the black diamonds repeat the calculation
    for an orbit that is sunlit only 65% of the time, so the reader sees how much
    the answer depends on the orbit.
    """
    fig, ax = plt.subplots(figsize=(9, 5))
    for category in ["desert", "data_center"]:
        part = q1[q1["category"] == category]
        ax.barh(part["site"], part["space_multiplier"], height=0.6,
                color=COLORS[category], label=LABELS[category])
    ax.scatter(q1["leo_multiplier"], q1["site"], marker="D", s=36, color=INK,
               edgecolor="white", linewidth=1, zorder=3,
               label=f"Same site, orbit sunlit {LEO_SUNLIT_FRACTION:.0%} of the time")
    for site, value in zip(q1["site"], q1["space_multiplier"]):
        ax.text(value + 0.12, site, f"{value:.1f}×", va="center", color=INK)
    ax.axvline(CLAIMED_MULTIPLIER, color=INK, linestyle="--", linewidth=1.2)
    ax.text(CLAIMED_MULTIPLIER, len(q1) - 0.35, f" claimed {CLAIMED_MULTIPLIER:.0f}×",
            color=INK, va="bottom")
    ax.set_yticks(range(len(q1)))
    ax.set_yticklabels(q1["site"])
    ax.set_ylim(-0.6, len(q1) + 0.2)
    ax.invert_yaxis()
    ax.set_xlabel("Space multiplier (orbital kWh/m²/day ÷ ground kWh/m²/day)")
    ax.set_title("How many times more solar energy in orbit than at each ground site (2015–2024)",
                 loc="left")
    ax.grid(axis="x", linewidth=0.6)
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    return fig


def plot_site_month(site, monthly, mean_kwh, category, title, y_max=None):
    """Bar chart of one site's mean daily energy per calendar month.

    Used by the notebook dropdown and by the Streamlit app. `monthly` is a Series
    indexed by month number 1-12; the dashed line marks the site's overall mean.
    Passing the same `y_max` for every site keeps the bars comparable between sites.
    """
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.bar(MONTH_NAMES, monthly.to_numpy(), width=0.7, color=COLORS[category])
    ax.axhline(mean_kwh, color=INK, linestyle="--", linewidth=1)
    ax.text(len(MONTH_NAMES) - 0.5, mean_kwh, " annual mean", va="bottom", ha="right", color=INK)
    if y_max is not None:
        ax.set_ylim(0, y_max)
    ax.set_ylabel("Mean daily solar energy (kWh/m²/day)")
    ax.set_title(title, loc="left")
    ax.grid(axis="y", linewidth=0.6)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- Q2
def plot_q2_heatmap(pivot, site_order):
    """Month x site heatmap of mean daily ground energy (darker = more energy).

    Sites are rows, in the same order as the Q1 chart, so the two figures can be
    read side by side. In orbit every cell would have the same colour.
    """
    heat = pivot[site_order].T                       # rows = sites, columns = months
    fig, ax = plt.subplots(figsize=(9, 4.8))
    image = ax.imshow(heat.to_numpy(), cmap=BLUE_RAMP, aspect="auto", vmin=0)
    ax.set_xticks(range(12))
    ax.set_xticklabels(MONTH_NAMES)
    ax.set_yticks(range(len(site_order)))
    ax.set_yticklabels(site_order)
    ax.set_xticks(np.arange(-0.5, 12), minor=True)          # thin white gaps between cells
    ax.set_yticks(np.arange(-0.5, len(site_order)), minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="both", length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    colorbar = fig.colorbar(image, ax=ax, pad=0.02)
    colorbar.set_label("Mean daily solar energy (kWh/m²/day)")
    colorbar.outline.set_visible(False)
    ax.set_title("Mean daily ground solar energy by month and site (2015–2024)", loc="left")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- Q3
def plot_q3_launches(q3, targets=None):
    """Launches per year on a log axis with the exponential fit and the target cadences.

    `q3` is the dict returned by analysis.q3_fit(). `targets` is a dict
    {label: launches per year}; by default the two podcast scenarios. The app
    passes its own target computed from the sliders. The unfinished last year is
    drawn hollow because it is not part of the fit.
    """
    if targets is None:
        targets = LAUNCH_TARGETS
    per_year = q3["per_year"]
    last_year = q3["last_year"]
    complete = per_year[per_year.index < last_year]
    furthest = max(year_reached(target, q3["a"], q3["b"]) for target in targets.values())
    line_years = np.arange(q3["fit_years"].min(), np.ceil(furthest) + 2)

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.scatter(complete.index, complete.to_numpy(), s=48, color=BLUE, zorder=3,
               label="Launches per year (complete years, used in fit)")
    ax.scatter([last_year], [per_year[last_year]], s=48, facecolor="white", edgecolor=BLUE,
               linewidth=2, zorder=3, label=f"{last_year} so far (not in fit)")
    ax.plot(line_years, fitted_counts(line_years, q3["a"], q3["b"]), color=ORANGE, linewidth=2,
            label=f"Exponential fit: ×{q3['growth_factor']:.2f} per year")
    highest = max(targets.values())
    for name, target in targets.items():
        ax.axhline(target, color=INK, linestyle="--", linewidth=1)
        above = target == highest                  # label the top line above it, the other below
        ax.text(line_years.min(), target * (1.12 if above else 0.88),
                f"{target:,.0f} launches/yr needed, {name}", color=INK,
                va="bottom" if above else "top")
    ax.set_yscale("log")
    ax.set_ylim(1, highest * 4)
    ax.set_xlabel("Year")
    ax.set_ylabel("SpaceX launches per year (log scale)")
    ax.set_title("SpaceX launch cadence vs. the cadence the orbital-compute target needs",
                 loc="left")
    ax.grid(axis="y", linewidth=0.6)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- Q2 extensions
def plot_q2_low_sun(variability, q1):
    """Two bar panels per site: the worst 7-day window and the longest low-sun streak.

    Left: the mean energy of the worst week as a share of the site's normal day.
    Right: the longest run of consecutive days below half of the mean. Both
    panels share the site axis and use the Q1 site order and category colours.
    """
    table = q1[["site", "category"]].merge(variability, on="site")      # keeps the Q1 order
    colors = [COLORS[category] for category in table["category"]]
    positions = np.arange(len(table))

    fig, (left, right) = plt.subplots(1, 2, figsize=(9.5, 4.6), sharey=True)
    left.barh(positions, 100 * table["worst_week_share_of_mean"], height=0.6, color=colors)
    for position, value in zip(positions, 100 * table["worst_week_share_of_mean"]):
        left.text(value + 1, position, f"{value:.0f}%", va="center", color=INK)
    left.set_xlim(0, 100)
    left.set_xlabel("Worst 7-day window (% of the site's mean day)")
    left.set_title("Worst week in ten years", loc="left")

    right.barh(positions, table["longest_low_run_days"], height=0.6, color=colors)
    for position, value in zip(positions, table["longest_low_run_days"]):
        right.text(value + 1.5, position, f"{value:.0f}", va="center", color=INK)
    right.set_xlim(0, table["longest_low_run_days"].max() * 1.15)
    right.set_xlabel("Longest run of days below 50% of the mean (days)")
    right.set_title("Longest low-sun streak", loc="left")

    left.set_yticks(positions)
    left.set_yticklabels(table["site"])
    left.invert_yaxis()
    for ax in (left, right):
        ax.grid(axis="x", linewidth=0.6)
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLORS[category]) for category in ["desert", "data_center"]]
    right.legend(handles, [LABELS["desert"], LABELS["data_center"]], frameon=False, loc="center right")
    fig.tight_layout()
    return fig


def plot_q2_correlation(correlation, site_order):
    """Site x site correlation matrix of the monthly profiles, with the value in every cell.

    Blue cells are sites whose good and bad months coincide; red cells are sites
    with opposite seasons. The numbers are printed so the chart does not depend
    on colour alone.
    """
    matrix = correlation.loc[site_order, site_order].to_numpy()
    count = len(site_order)
    fig, ax = plt.subplots(figsize=(7.6, 6.2))
    image = ax.imshow(matrix, cmap=RED_GRAY_BLUE, vmin=-1, vmax=1)
    for row in range(count):
        for column in range(count):
            value = matrix[row, column]
            ax.text(column, row, f"{value:.2f}", ha="center", va="center", fontsize=7,
                    color="white" if abs(value) > 0.6 else INK)
    ax.set_xticks(range(count))
    ax.set_xticklabels(site_order, rotation=45, ha="right")
    ax.set_yticks(range(count))
    ax.set_yticklabels(site_order)
    ax.set_xticks(np.arange(-0.5, count), minor=True)
    ax.set_yticks(np.arange(-0.5, count), minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="both", length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    colorbar = fig.colorbar(image, ax=ax, pad=0.02, shrink=0.85)
    colorbar.set_label("Correlation of monthly profiles (Pearson r)")
    colorbar.outline.set_visible(False)
    ax.set_title("Do the sites have their good and bad months together?", loc="left")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- Q3 extensions
def plot_q3_models(q3, models, bootstrap, target):
    """Left: exponential vs linear fit on a normal (not log) axis. Right: bootstrap histogram.

    The left panel shows why the exponential model is the better description of
    the annual counts. The right panel shows the spread of the year the
    exponential trend reaches `target` launches per year over the bootstrap
    resamples, with the 95% interval marked.
    """
    years, counts = q3["fit_years"], q3["fit_counts"]
    line_years = np.linspace(years.min(), years.max(), 200)
    linear = models["linear"]

    fig, (left, right) = plt.subplots(1, 2, figsize=(9.5, 4.2))
    left.scatter(years, counts, s=40, color=BLUE, zorder=3, label="Launches per year")
    left.plot(line_years, fitted_counts(line_years, q3["a"], q3["b"]), color=ORANGE, linewidth=2,
              label=f"Exponential fit, R² = {models['exponential']['r2_counts']:.2f}")
    left.plot(line_years, linear["slope"] * line_years + linear["intercept"], color=AQUA,
              linewidth=2, linestyle="--", label=f"Linear fit, R² = {linear['r2_counts']:.2f}")
    left.axhline(0, color=MUTED, linewidth=0.8)
    left.set_xlabel("Year")
    left.set_ylabel("SpaceX launches per year")
    left.set_title("Which model fits the annual counts?", loc="left")
    left.grid(axis="y", linewidth=0.6)
    left.legend(frameon=False, loc="upper left")

    right.hist(bootstrap["samples"], bins=30, color=BLUE, edgecolor="white", linewidth=0.6)
    for value, style in [(bootstrap["low"], "--"), (bootstrap["median"], "-"), (bootstrap["high"], "--")]:
        right.axvline(value, color=INK, linestyle=style, linewidth=1.2)
    top = right.get_ylim()[1] * 1.08                       # a little head room for the two labels
    right.set_ylim(0, top)
    right.text(bootstrap["low"], top, f"{bootstrap['low']:.1f} ", ha="right", va="top", color=INK)
    right.text(bootstrap["high"], top, f" {bootstrap['high']:.1f}", ha="left", va="top", color=INK)
    right.set_xlabel(f"Year the exponential trend reaches {target:,.0f} launches/yr")
    right.set_ylabel(f"Bootstrap resamples (of {bootstrap['used']})")
    right.set_title("Bootstrap 95% interval (dashed)", loc="left")
    right.grid(axis="y", linewidth=0.6)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- NASA POWER cross-check
def plot_crosscheck(merged, stats, categories):
    """One scatter panel per site: NASA POWER on x, Open-Meteo on y, with the 1:1 line.

    Each dot is one day. Dots on the dashed line mean the two sources agree; a
    cloud that sits above the line means Open-Meteo is higher on average (a
    positive bias). `categories` is {site: category} and only picks the colour.
    """
    sites = list(stats)
    fig, axes = plt.subplots(1, len(sites), figsize=(9.5, 4.8))
    for ax, site in zip(np.atleast_1d(axes), sites):
        part = merged[merged["site"] == site]
        top = max(part["kwh"].max(), part["nasa_kwh"].max()) * 1.05
        ax.scatter(part["nasa_kwh"], part["kwh"], s=7, alpha=0.25, linewidths=0,
                   color=COLORS[categories[site]])
        ax.plot([0, top], [0, top], color=INK, linewidth=1.2, linestyle="--",
                label="1:1 line (perfect agreement)")
        ax.set_xlim(0, top)
        ax.set_ylim(0, top)
        ax.set_aspect("equal")
        ax.set_xlabel("NASA POWER (kWh/m²/day)")
        ax.set_ylabel("Open-Meteo (kWh/m²/day)")
        ax.set_title(f"{site}: one dot per day", loc="left")
        numbers = stats[site]
        ax.text(0.97, 0.04,
                f"bias {numbers['bias']:+.2f} kWh/m²/day ({numbers['bias_percent']:+.1f}%)\n"
                f"mean absolute error {numbers['mae']:.2f}\n"
                f"correlation r = {numbers['correlation']:.3f}",
                transform=ax.transAxes, ha="right", va="bottom", color=INK)
        ax.grid(linewidth=0.6)
        ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- PyTorch models
def plot_torch_prediction(example, site, year):
    """Predicted vs. actual daily energy for one site in one test year.

    Left: the year as a time series, actual values against the MLP's estimates.
    Right: predicted against actual for the linear model and the MLP; a perfect
    model would put every dot on the dashed 1:1 line. `example` has the columns
    date, kwh, linear and mlp for that site and year.
    """
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 4.3), gridspec_kw={"width_ratios": [1.6, 1]})
    left.plot(example["date"], example["kwh"], color=MUTED, linewidth=1.3, label="Actual (Open-Meteo)")
    left.plot(example["date"], example["mlp"], color=BLUE, linewidth=1.3, label="MLP estimate")
    left.set_ylabel("Daily ground solar energy (kWh/m²/day)")
    left.set_title(f"{site}, {year}: a test year the models never saw", loc="left")
    left.set_ylim(bottom=0)
    left.set_xticks(pd.date_range(f"{year}-01-01", f"{year}-12-01", freq="2MS"))
    left.set_xticklabels([MONTH_NAMES[month - 1] for month in range(1, 13, 2)])
    left.grid(axis="y", linewidth=0.6)
    left.legend(frameon=False, loc="upper left", ncol=2)

    top = max(example["kwh"].max(), example["mlp"].max(), example["linear"].max()) * 1.05
    right.scatter(example["kwh"], example["linear"], s=9, alpha=0.55, linewidths=0, color=ORANGE,
                  label="Linear model")
    right.scatter(example["kwh"], example["mlp"], s=9, alpha=0.55, linewidths=0, color=BLUE,
                  label="MLP")
    right.plot([0, top], [0, top], color=INK, linewidth=1.2, linestyle="--", label="1:1 line")
    right.set_xlim(0, top)
    right.set_ylim(min(0, example["linear"].min() * 1.05), top)
    right.set_xlabel("Actual (kWh/m²/day)")
    right.set_ylabel("Predicted (kWh/m²/day)")
    right.set_title("Predicted vs. actual", loc="left")
    right.grid(linewidth=0.6)
    right.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- Q1 decomposition
def plot_q1_decomposition(decomposition):
    """Each site's multiplier as two multiplied steps on a log axis: geometry, then weather.

    On a log axis multiplying is the same as adding lengths, so the two segments
    of a bar can be stacked: the first runs from 1x to the geometry factor, the
    second from there to the full space multiplier. The factor is printed inside
    each segment, so the chart can be read without the colours.
    """
    positions = np.arange(len(decomposition))
    geometry = decomposition["geometry_factor"].to_numpy()
    weather = decomposition["weather_factor"].to_numpy()
    total = decomposition["space_multiplier"].to_numpy()

    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.barh(positions, geometry - 1, left=1, height=0.62, color=AQUA, edgecolor="white", linewidth=2,
            label="Geometry: night and sun angle (what a clear, airless sky would still cost)")
    ax.barh(positions, total - geometry, left=geometry, height=0.62, color=YELLOW, edgecolor="white",
            linewidth=2, label="Atmosphere and weather: air, haze and clouds")
    for position, g, w, m in zip(positions, geometry, weather, total):
        ax.text(np.sqrt(g), position, f"×{g:.1f}", ha="center", va="center", color=INK)       # middle of 1..g on a log axis
        ax.text(np.sqrt(g * m), position, f"×{w:.2f}", ha="center", va="center", color=INK)   # middle of g..m
        ax.text(m * 1.03, position, f"= {m:.1f}×", va="center", color=INK)
    ax.axvline(CLAIMED_MULTIPLIER, color=INK, linestyle="--", linewidth=1.2, zorder=0.5)   # behind the bars
    ax.text(CLAIMED_MULTIPLIER, len(decomposition) - 0.35, f" claimed {CLAIMED_MULTIPLIER:.0f}×",
            color=INK, va="bottom")
    ax.set_xscale("log")
    ax.set_xlim(1, 17)
    ax.set_xticks([1, 2, 3, 5, 10])
    ax.set_xticklabels(["1×", "2×", "3×", "5×", "10×"])
    ax.minorticks_off()
    ax.set_yticks(positions)
    ax.set_yticklabels(decomposition["site"])
    ax.set_ylim(-0.6, len(decomposition) + 0.2)
    ax.invert_yaxis()
    ax.set_xlabel("Space multiplier (log scale): orbit ÷ ground = geometry factor × weather factor")
    ax.set_title("Where each site's multiplier comes from", loc="left")
    ax.grid(axis="x", linewidth=0.6)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=1)
    fig.tight_layout()
    return fig
