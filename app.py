"""Space GPU Reality Check: Streamlit app.

Run with:  streamlit run app.py      (after `python -m src.build`)

Tab "Sun":     pick one of the 11 project sites or type any latitude/longitude and
               see the monthly profile, the space multiplier, the variability
               numbers and the rank among the 11 sites.
Tab "Rockets": SpaceX launches per year with the fitted trend. Two sliders turn
               an assumption (MW of compute per launch, target GW per year) into
               a required launch cadence and the year the trend would reach it.

Every number on screen is computed from the processed tables in data/processed/
or, for a custom location, from a fresh Open-Meteo response that goes through
the same cleaning and analysis functions as the 11 project sites.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src import analysis, plots
from src.api import coordinate_error, fetch_solar
from src.clean import solar_frame

PROCESSED_DIR = Path(__file__).resolve().parent / "data" / "processed"


# ---------------------------------------------------------------- data loading
@st.cache_data
def load_processed():
    """Read the tidy tables written by `python -m src.build` (cached: read from disk once)."""
    solar = pd.read_csv(PROCESSED_DIR / "solar_daily.csv", parse_dates=["date"])
    launches = pd.read_csv(PROCESSED_DIR / "launches.csv", parse_dates=["net"])
    return solar, launches


@st.cache_data(show_spinner="Fetching ten years of daily data from Open-Meteo...")
def load_custom_site(lat, lon):
    """Fetch and clean one custom location; return its daily table or None if the request failed.

    st.cache_data remembers the result for each (lat, lon) while the app runs,
    and fetch_solar() also saves the raw response in data/raw/, so a location is
    downloaded only once. The table gets the category "custom".
    """
    name = f"custom {lat:.2f} {lon:.2f}"
    raw = fetch_solar(name, lat, lon)
    if raw is None:
        return None
    df, audit = solar_frame({name: raw})
    df["category"] = "custom"
    df["lat"] = lat
    df["lon"] = lon
    return df


@st.cache_data
def bootstrap_interval(years, counts, target):
    """95% bootstrap interval for the year the trend reaches `target` (cached per target)."""
    result = analysis.bootstrap_year_reached(years, counts, target)
    return result["low"], result["high"]


def show(fig):
    """Draw a matplotlib figure in the app and close it so figures do not pile up in memory."""
    st.pyplot(fig)
    plt.close(fig)


# ---------------------------------------------------------------- Sun tab
def sun_tab(solar):
    """Tab 1: solar energy on the ground vs. in orbit for a preset or custom location."""
    q1 = analysis.q1_table(solar)
    pivot_all, ratios_all = analysis.q2_seasonality(solar)

    mode = st.radio("Location", ["One of the 11 project sites", "Any latitude / longitude"],
                    horizontal=True)
    if mode == "One of the 11 project sites":
        label = st.selectbox("Site", list(q1["site"]))
        site_days = solar[solar["site"] == label]
    else:
        left, right = st.columns(2)
        lat = left.number_input("Latitude (-90 to 90)", value=34.05, step=0.01, format="%.2f")
        lon = right.number_input("Longitude (-180 to 180)", value=-118.24, step=0.01, format="%.2f")
        problem = coordinate_error(lat, lon)
        if problem is not None:
            st.error(problem)
            return
        site_days = load_custom_site(round(lat, 2), round(lon, 2))
        if site_days is None or site_days.empty:
            st.error("Open-Meteo could not be reached or returned no data for this location. "
                     "Check the connection, or pick one of the 11 project sites (they work offline).")
            return
        label = f"Custom location ({lat:.2f}, {lon:.2f})"

    # the same analysis functions as the build script, applied to this one site
    row = analysis.q1_table(site_days).iloc[0]
    pivot, ratios = analysis.q2_seasonality(site_days)
    season = ratios.iloc[0]
    streak = analysis.q2_variability(site_days).iloc[0]
    rank = int((q1["space_multiplier"] < row["space_multiplier"]).sum()) + 1
    total = len(q1) + (1 if row["category"] == "custom" else 0)

    st.subheader(label)
    first, second, third, fourth = st.columns(4)
    first.metric("Space multiplier", f"{row['space_multiplier']:.1f}×",
                 help=f"Orbital energy ({analysis.SPACE_KWH_PER_DAY:.2f} kWh/m²/day) ÷ this site's mean. "
                      f"The podcast claim is {analysis.CLAIMED_MULTIPLIER:.0f}×.")
    second.metric(f"With a {analysis.LEO_SUNLIT_FRACTION:.0%}-sunlit orbit", f"{row['leo_multiplier']:.1f}×")
    third.metric("Mean ground energy", f"{row['mean_kwh']:.2f} kWh/m²/day")
    fourth.metric("Rank by multiplier", f"{rank} of {total}",
                  help="1 = the best ground site (smallest multiplier) among the 11 project sites"
                       + (" plus this location." if row["category"] == "custom" else "."))

    chart_column, numbers_column = st.columns([3, 2])
    with chart_column:
        title = f"Mean daily solar energy per month ({site_days['year'].min()}–{site_days['year'].max()})"
        y_max = max(pivot_all.to_numpy().max(), pivot.to_numpy().max()) * 1.08    # same scale for every site
        show(plots.plot_site_month(label, pivot.iloc[:, 0], row["mean_kwh"], row["category"], title, y_max))
    with numbers_column:
        st.markdown("**Variability: what storage would have to cover.** In orbit all four are flat.")
        first, second = st.columns(2)
        first.metric("Best ÷ worst month", f"{season['best_worst_ratio']:.1f}",
                     help=f"Best month: {plots.MONTH_NAMES[season['best_month'] - 1]}, "
                          f"worst month: {plots.MONTH_NAMES[season['worst_month'] - 1]}.")
        second.metric("10th-percentile day", f"{row['p10_share_of_mean']:.0%} of mean",
                      help=f"Coefficient of variation of daily energy: {row['cv']:.2f}.")
        first.metric("Longest low-sun streak", f"{streak['longest_low_run_days']:.0f} days",
                     help=f"Consecutive days below {analysis.LOW_DAY_SHARE:.0%} of the site's mean. "
                          f"From {streak['low_run_start']:%Y-%m-%d} to {streak['low_run_end']:%Y-%m-%d}.")
        second.metric("Worst 7-day window", f"{streak['worst_week_share_of_mean']:.0%} of mean",
                      help=f"The week ending {streak['worst_week_end']:%Y-%m-%d}.")
        st.caption(f"Capacity factor {row['capacity_factor']:.1%}. Day-to-day coefficient of variation "
                   f"{row['cv']:.2f}. Source: Open-Meteo, {len(site_days):,} daily values.")

    with st.expander("Compare with the 11 project sites"):
        columns = ["site", "category", "mean_kwh", "space_multiplier", "leo_multiplier", "capacity_factor"]
        table = q1[columns]
        if row["category"] == "custom":
            custom_row = pd.DataFrame([row[columns]]).assign(site=label)
            table = pd.concat([table, custom_row]).sort_values("space_multiplier")
        st.dataframe(table.round(3), hide_index=True, width="stretch")
        show(plots.plot_q1_multipliers(q1))


# ---------------------------------------------------------------- Rockets tab
def rockets_tab(launches):
    """Tab 2: launch cadence, the fitted trend and the year a chosen target would be reached."""
    q3 = analysis.q3_fit(launches)
    per_year = q3["per_year"]
    years, counts = q3["fit_years"], q3["fit_counts"]

    left, right = st.columns(2)
    mw_per_launch = left.slider("Compute per launch (MW)", 5.0, 20.0, analysis.MW_PER_LAUNCH_HOST, 0.5,
                                format="%.1f",
                                help="Podcast host: 10 MW per Starship launch. Musk: 150 t × 100 kW/t = 15 MW.")
    target_gw = right.slider("Target of new orbital compute per year (GW)", 10, 1000,
                             int(analysis.TARGET_GW_PER_YEAR), 10)

    needed = target_gw * 1000 / mw_per_launch                     # launches per year
    year = analysis.year_reached(needed, q3["a"], q3["b"])
    low, high = bootstrap_interval(years, counts, needed)
    models = analysis.q3_model_comparison(years, counts, needed)

    first, second, third, fourth = st.columns(4)
    first.metric("Launches needed per year", f"{needed:,.0f}",
                 help=f"{target_gw} GW × 1000 ÷ {mw_per_launch:g} MW per launch.")
    second.metric("One launch every", f"{365 * 24 / needed:.1f} hours",
                  help=f"Median gap in {q3['last_year']} so far: {q3['median_gap_hours_last_year']:.0f} hours.")
    third.metric("Trend reaches it in", f"{year:.0f}",
                 help=f"Exponential fit: ×{q3['growth_factor']:.2f} per year, "
                      f"doubling every {q3['doubling_time_years']:.1f} years.")
    fourth.metric("95% bootstrap interval", f"{low:.0f}–{high:.0f}",
                  help="1000 resamples of the annual points; it covers the scatter of the points, "
                       "not the risk that growth slows down.")

    chart_column, notes_column = st.columns([3, 2])
    with chart_column:
        show(plots.plot_q3_launches(q3, {"your scenario": needed}))
    with notes_column:
        last_complete = int(years.max())
        st.markdown(
            f"**How to read this.** The fit uses {len(years)} complete years ({years.min()}–{last_complete}); "
            f"R² = {q3['r_squared']:.2f} on the log scale. SpaceX flew {per_year[last_complete]} launches in "
            f"{last_complete} and {per_year[q3['last_year']]} so far in {q3['last_year']} "
            f"(data to {launches['net'].max():%Y-%m-%d}).")
        st.markdown(
            f"This is a past trend continued, not a forecast. A straight-line model fitted to the same "
            f"points would need until about the year {models['linear']['year_reached']:.0f}.")
        st.markdown("**Launches per year by vehicle (last six years)**")
        by_vehicle = analysis.q3_by_vehicle(launches).drop(columns="success_rate")
        by_vehicle = by_vehicle.rename(columns={"Starship Prototype": "Prototype"})
        st.dataframe(by_vehicle.tail(6), width="stretch")


# ---------------------------------------------------------------- page
def main():
    """Build the page: a title, a short explanation and the two tabs."""
    st.set_page_config(page_title="Space GPU Reality Check", layout="wide")
    st.title("Space GPU Reality Check")
    st.caption("A data check of the orbital data center thesis. Solar: Open-Meteo Historical Weather API "
               "(ERA5 reanalysis). Launches: Launch Library 2 (The Space Devs). DSCI 510 project, Fall 2026.")

    if not (PROCESSED_DIR / "solar_daily.csv").exists():
        st.error("No processed data found. Run `python -m src.build` first, then reload this page.")
        st.stop()
    solar, launches = load_processed()

    sun, rockets = st.tabs(["Sun: ground vs. orbit", "Rockets: launch cadence"])
    with sun:
        sun_tab(solar)
    with rockets:
        rockets_tab(launches)


main()
