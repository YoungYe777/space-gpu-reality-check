"""Build everything from the cached raw data: `python -m src.build`.

data/raw/*.json  ->  data/processed/*.csv  +  figures/*.png  +  results/summary.json

Every number quoted in the report is written to results/summary.json by this
script, so each one can be traced back to a run of the code. Nothing here needs
the network as long as the cache files in data/raw/ exist.
"""

import json
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")          # draw straight to PNG files; no window is needed

import numpy as np
import pandas as pd

from src import analysis, crosscheck, plots, torch_models
from src.api import (END, SITES, START, cloud_cache_path, fetch_all_solar, fetch_launches,
                     load_json)
from src.clean import launch_frame, solar_frame

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
SUMMARY_PATH = ROOT / "results" / "summary.json"


# ---------------------------------------------------------------- small helpers
def to_plain(value):
    """Turn NumPy / pandas values into plain Python types that json.dump can write.

    json only knows dict, list, str, int, float, bool and None, but results that
    come out of NumPy and pandas are np.float64, np.int64, Timestamp and so on.
    This function walks through the summary (it calls itself for nested dicts
    and lists) and converts each value. Floats are rounded to 6 decimals and NaN
    becomes None so the file is valid JSON.
    """
    if isinstance(value, dict):
        return {str(key): to_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [to_plain(item) for item in value]
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return None if np.isnan(value) else round(float(value), 6)
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    return value


def save_csv(table, name):
    """Write one DataFrame to data/processed/<name> without the row index."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(PROCESSED_DIR / name, index=False)
    print(f"  wrote data/processed/{name} ({len(table)} rows)")


def by_site(table):
    """Turn a one-row-per-site DataFrame into a dict {site name: row as a dict}.

    The summary file uses this shape so that one site's numbers can be looked up
    by name, and the order of the table (for example ranked by multiplier) is kept.
    """
    return {row["site"]: row for row in table.to_dict("records")}


def write_summary(summary):
    """Save the summary dict as results/summary.json (plain types, readable indentation)."""
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(SUMMARY_PATH, "w") as f:
        json.dump(to_plain(summary), f, indent=2)
    print(f"  wrote results/{SUMMARY_PATH.name}")


# ---------------------------------------------------------------- data
def build_data():
    """Load the raw JSON, clean it and save the tidy tables. Returns (solar, launches, summary).

    Both fetch functions check data/raw/ first, so with the cache in place no
    request is sent. The summary records how much data there is and what the
    missing-value audit found, which is what section 3 of the report quotes.
    """
    raw_solar = fetch_all_solar()
    raw_launches = fetch_launches()
    if not raw_solar or raw_launches is None:
        raise SystemExit("No raw data. Run `python -m src.api` once with a network connection.")

    solar, audit = solar_frame(raw_solar)
    launches = launch_frame(raw_launches["results"])
    save_csv(solar, "solar_daily.csv")
    save_csv(audit, "solar_missing_audit.csv")
    save_csv(launches, "launches.csv")

    summary = {
        "solar_start": START,
        "solar_end": END,
        "solar_sites": solar["site"].nunique(),
        "solar_rows": len(solar),
        "solar_days_per_site": audit["rows"].max(),
        "solar_missing_energy_values": audit["missing_mj"].sum(),
        "solar_missing_sunshine_values": audit["missing_sunshine"].sum(),
        "solar_rows_dropped": audit["rows_dropped"].sum(),
        "solar_complete_years_per_site": audit["complete_years"].min(),
        "launch_source": raw_launches["source"],
        "launch_fetched": raw_launches["fetched"],
        "launch_records_raw": len(raw_launches["results"]),
        "launch_pages": int(np.ceil(len(raw_launches["results"]) / raw_launches["params"]["limit"])),
        "launch_attempts": len(launches),
        "launch_status_counts": launches["status"].value_counts().to_dict(),
        "launch_vehicle_counts": launches["vehicle"].value_counts().to_dict(),
        "launch_first": launches["net"].min(),
        "launch_last": launches["net"].max(),
    }
    return solar, launches, summary


# ---------------------------------------------------------------- Q1
def build_q1(solar):
    """Q1: space multiplier per site. Returns (q1 table, summary dict).

    The per-site table comes from analysis.q1_table(); a groupby on the category
    column then compares desert sites with real data-center locations, and
    analysis.q1_decomposition() splits each multiplier into a geometry factor
    and a weather factor.
    """
    q1 = analysis.q1_table(solar)
    save_csv(q1, "q1_sites.csv")
    plots.save_figure(plots.plot_q1_multipliers(q1), "q1_space_multiplier")

    by_category = q1.groupby("category")["space_multiplier"].agg(["mean", "min", "max"])
    best, worst = q1.iloc[0], q1.iloc[-1]

    # where the multiplier comes from: geometry (latitude) x atmosphere and weather
    parts = analysis.q1_decomposition(solar)
    save_csv(parts, "q1_decomposition.csv")
    plots.save_figure(plots.plot_q1_decomposition(parts), "q1_decomposition")
    by_geometry = parts.sort_values("geometry_factor")
    by_weather = parts.sort_values("weather_factor")
    decomposition = {
        "geometry_min": by_geometry.iloc[0]["geometry_factor"],
        "geometry_min_site": by_geometry.iloc[0]["site"],
        "geometry_max": by_geometry.iloc[-1]["geometry_factor"],
        "geometry_max_site": by_geometry.iloc[-1]["site"],
        "weather_min": by_weather.iloc[0]["weather_factor"],
        "weather_min_site": by_weather.iloc[0]["site"],
        "weather_max": by_weather.iloc[-1]["weather_factor"],
        "weather_max_site": by_weather.iloc[-1]["site"],
        "clearness_min": parts["clearness_index"].min(),
        "clearness_max": parts["clearness_index"].max(),
        "corr_multiplier_geometry": np.corrcoef(parts["space_multiplier"], parts["geometry_factor"])[0, 1],
        "corr_multiplier_weather": np.corrcoef(parts["space_multiplier"], parts["weather_factor"])[0, 1],
        "corr_clearness_sunshine": np.corrcoef(parts["clearness_index"], parts["sunshine_h"])[0, 1],
        "by_site": by_site(parts),
    }
    summary = {
        "space_kwh_per_day": analysis.SPACE_KWH_PER_DAY,
        "leo_sunlit_fraction": analysis.LEO_SUNLIT_FRACTION,
        "leo_kwh_per_day": analysis.SPACE_KWH_PER_DAY * analysis.LEO_SUNLIT_FRACTION,
        "claimed_multiplier": analysis.CLAIMED_MULTIPLIER,
        "best_site": best["site"],
        "best_multiplier": best["space_multiplier"],
        "worst_site": worst["site"],
        "worst_multiplier": worst["space_multiplier"],
        "sites_at_or_below_claim": (q1["space_multiplier"] <= analysis.CLAIMED_MULTIPLIER).sum(),
        "leo_sites_at_or_below_claim": (q1["leo_multiplier"] <= analysis.CLAIMED_MULTIPLIER).sum(),
        "leo_min_multiplier": q1["leo_multiplier"].min(),
        "leo_max_multiplier": q1["leo_multiplier"].max(),
        "by_category": by_category.to_dict("index"),
        "by_site": by_site(q1),
        "decomposition": decomposition,
    }
    return q1, summary


# ---------------------------------------------------------------- Q2
def build_q2(solar, q1):
    """Q2: how much ground solar varies. Returns a summary dict.

    Three views of variability: the month x site pivot (seasons), the low-sun
    streak and worst 7-day window per site (the events storage must cover), and
    the correlation between the sites' monthly profiles (whether spreading
    panels over several sites would smooth the supply).
    """
    site_order = list(q1["site"])

    # seasons
    pivot, ratios = analysis.q2_seasonality(solar)
    ratios["best_month_name"] = [plots.MONTH_NAMES[month - 1] for month in ratios["best_month"]]
    ratios["worst_month_name"] = [plots.MONTH_NAMES[month - 1] for month in ratios["worst_month"]]
    save_csv(pivot.reset_index(), "q2_monthly_pivot.csv")
    plots.save_figure(plots.plot_q2_heatmap(pivot, site_order), "q2_month_site_heatmap")

    # streaks and worst week, joined to the seasonal table and to the Q1 columns
    variability = analysis.q2_variability(solar)
    q2 = ratios.merge(variability, on="site")
    q2 = q2.merge(q1[["site", "category", "cv", "p10_share_of_mean"]], on="site")
    save_csv(q2, "q2_variability.csv")
    plots.save_figure(plots.plot_q2_low_sun(variability, q1), "q2_low_sun")
    by_category = q2.groupby("category").agg(
        median_low_run_days=("longest_low_run_days", "median"),
        max_low_run_days=("longest_low_run_days", "max"),
        mean_worst_week_share=("worst_week_share_of_mean", "mean"),
        min_worst_week_share=("worst_week_share_of_mean", "min"),
        max_worst_week_share=("worst_week_share_of_mean", "max"),
        mean_best_worst_ratio=("best_worst_ratio", "mean"),
    )

    # correlation between sites
    correlation = analysis.q2_site_correlation(pivot)
    save_csv(correlation.reset_index().rename(columns={"index": "site"}), "q2_site_correlation.csv")
    plots.save_figure(plots.plot_q2_correlation(correlation, site_order), "q2_site_correlation")
    site_a, site_b, lowest_r = analysis.lowest_correlation_pair(correlation)
    upper = correlation.to_numpy()[np.triu_indices(len(correlation), k=1)]   # each pair once

    flattest, most_seasonal = ratios.iloc[0], ratios.iloc[-1]
    longest = q2.sort_values("longest_low_run_days").iloc[-1]
    worst_week = q2.sort_values("worst_week_share_of_mean").iloc[0]
    best_week = q2.sort_values("worst_week_share_of_mean").iloc[-1]
    summary = {
        "flattest_site": flattest["site"],
        "flattest_ratio": flattest["best_worst_ratio"],
        "most_seasonal_site": most_seasonal["site"],
        "most_seasonal_ratio": most_seasonal["best_worst_ratio"],
        "p10_share_min": q1["p10_share_of_mean"].min(),
        "p10_share_max": q1["p10_share_of_mean"].max(),
        "low_day_share_of_mean": analysis.LOW_DAY_SHARE,
        "window_days": analysis.WINDOW_DAYS,
        "longest_low_run_site": longest["site"],
        "longest_low_run_days": longest["longest_low_run_days"],
        "longest_low_run_start": longest["low_run_start"],
        "longest_low_run_end": longest["low_run_end"],
        "shortest_low_run_days": q2["longest_low_run_days"].min(),
        "worst_week_site": worst_week["site"],
        "worst_week_share": worst_week["worst_week_share_of_mean"],
        "mildest_worst_week_site": best_week["site"],
        "mildest_worst_week_share": best_week["worst_week_share_of_mean"],
        "by_category": by_category.to_dict("index"),
        "correlation_pairs": len(upper),
        "correlation_pairs_above_0_9": (upper > 0.9).sum(),
        "correlation_lowest_pair": [site_a, site_b],
        "correlation_lowest_r": lowest_r,
        "correlation_pair_ratio_a": pivot[site_a].max() / pivot[site_a].min(),
        "correlation_pair_ratio_b": pivot[site_b].max() / pivot[site_b].min(),
        "correlation_pair_ratio_combined": analysis.combined_best_worst_ratio(pivot, site_a, site_b),
        "by_site": by_site(q2),
    }
    return summary


# ---------------------------------------------------------------- Q3
def build_q3(launches):
    """Q3: launch cadence, the exponential trend and how far it can be trusted.

    Returns (q3 dict, summary dict). analysis.q3_fit() gives the main fit; the
    rest are checks on it: a linear model on the same points, shorter fit
    windows, a bootstrap interval, the fit without suborbital prototype flights,
    and a what-if that adds the unfinished year at its pace so far.
    """
    q3 = analysis.q3_fit(launches)
    per_year = q3["per_year"]
    years, counts = q3["fit_years"], q3["fit_counts"]
    host_name, musk_name = list(analysis.LAUNCH_TARGETS)
    target = analysis.LAUNCH_TARGETS[host_name]
    last_complete = int(years.max())
    partial_year = q3["last_year"]
    save_csv(per_year.rename("launches").reset_index(), "q3_launches_per_year.csv")
    plots.save_figure(plots.plot_q3_launches(q3), "q3_launch_cadence")

    # launches per year by vehicle
    by_vehicle = analysis.q3_by_vehicle(launches)
    save_csv(by_vehicle.reset_index(), "q3_launches_by_vehicle.csv")

    # model choice: exponential vs linear, fit window, bootstrap
    models = analysis.q3_model_comparison(years, counts, target)
    windows = analysis.q3_window_sensitivity(years, counts, target, {
        "all complete years": int(years.min()),
        "last 10 years": last_complete - 9,
        "last 5 years": last_complete - 4,
    })
    bootstrap = analysis.bootstrap_year_reached(years, counts, target)
    save_csv(windows, "q3_window_sensitivity.csv")
    plots.save_figure(plots.plot_q3_models(q3, models, bootstrap, target), "q3_model_comparison")

    # data check: Launch Library also lists suborbital Starship prototype hops
    orbital_only = launches[launches["vehicle"] != "Starship Prototype"]
    q3_orbital = analysis.q3_fit(orbital_only)

    # what if the unfinished year ends at its pace so far and is added to the fit?
    last_launch = launches["net"].max()
    days_in_partial_year = 366 if last_launch.is_leap_year else 365
    partial_annualized = per_year[partial_year] * days_in_partial_year / last_launch.day_of_year
    a_with, b_with = analysis.fit_exponential(np.append(years, partial_year),
                                              np.append(counts, partial_annualized))

    # how far the projected year moves across the exponential variants, and the best single year so far
    main_year = q3["year_reached"][host_name]
    variant_years = list(windows["year_reached"]) + [q3_orbital["year_reached"][host_name],
                                                     analysis.year_reached(target, a_with, b_with)]
    back_to_back = np.diff(years) == 1                 # pairs of consecutive calendar years
    yearly_growth = counts[1:][back_to_back] / counts[:-1][back_to_back]

    last_row = by_vehicle.loc[last_complete]
    declines = years[1:][np.diff(counts) < 0]       # complete years with fewer launches than the year before
    required_growth = (target / per_year[last_complete]) ** (1 / (analysis.CLAIM_DEADLINE_YEAR - last_complete))

    summary = {
        "per_year": per_year.to_dict(),
        "by_vehicle": by_vehicle.to_dict("index"),
        "last_complete_starship": int(last_row.get("Starship", 0)),
        "last_complete_falcon9_share": last_row.get("Falcon 9", 0) / last_row["total"],
        "last_decline_year": declines.max() if len(declines) else None,
        "years_without_launches": [year for year in range(int(years.min()), last_complete + 1)
                                   if year not in per_year.index],
        "deadline_year": analysis.CLAIM_DEADLINE_YEAR,
        "required_growth_factor_by_deadline": required_growth,
        "required_growth_percent_by_deadline": (required_growth - 1) * 100,
        "best_single_year_growth_factor": yearly_growth.max(),
        "variants_earliest_year": min(variant_years),
        "variants_max_shift_years": max(abs(year - main_year) for year in variant_years),
        "fit_first_year": years.min(),
        "fit_last_year": last_complete,
        "fit_points": len(years),
        "a": q3["a"],
        "b": q3["b"],
        "r2_log": q3["r_squared"],
        "growth_factor": q3["growth_factor"],
        "growth_percent": (q3["growth_factor"] - 1) * 100,
        "doubling_time_years": q3["doubling_time_years"],
        "target_gw_per_year": analysis.TARGET_GW_PER_YEAR,
        "mw_per_launch_host": analysis.MW_PER_LAUNCH_HOST,
        "mw_per_launch_musk": analysis.MW_PER_LAUNCH_MUSK,
        "target_host": target,
        "target_musk": analysis.LAUNCH_TARGETS[musk_name],
        "year_reached_host": q3["year_reached"][host_name],
        "year_reached_musk": q3["year_reached"][musk_name],
        "last_complete_count": per_year[last_complete],
        "partial_year": partial_year,
        "partial_count": per_year[partial_year],
        "partial_trend_prediction": analysis.fitted_counts(partial_year, q3["a"], q3["b"]),
        "partial_annualized": partial_annualized,
        "with_partial_growth_factor": np.exp(a_with),
        "with_partial_year_reached_host": analysis.year_reached(target, a_with, b_with),
        "median_gap_hours_all": q3["median_gap_hours_all"],
        "median_gap_hours_partial_year": q3["median_gap_hours_last_year"],
        "hours_between_launches_needed_host": 365 * 24 / target,
        "success_rate": q3["success_rate"],
        "models": models,
        "linear_years_from_last_complete": models["linear"]["year_reached"] - last_complete,
        "windows": {row["window"]: row for row in windows.to_dict("records")},
        "bootstrap": {key: value for key, value in bootstrap.items() if key != "samples"},
        "prototype_launches": len(launches) - len(orbital_only),
        "orbital_only_growth_factor": q3_orbital["growth_factor"],
        "orbital_only_year_reached_host": q3_orbital["year_reached"][host_name],
    }
    return q3, summary


# ---------------------------------------------------------------- NASA POWER cross-check
def build_crosscheck(solar):
    """Compare Open-Meteo with NASA POWER for two sites. Returns a summary dict.

    If NASA POWER cannot be reached and there is no cache, the step is skipped
    and the summary says so, instead of stopping the whole build.
    """
    merged, stats, info = crosscheck.run_crosscheck(solar)
    if not stats:
        print("  NASA POWER data unavailable: cross-check skipped")
        return {"available": False}

    save_csv(merged, "crosscheck_nasa_power.csv")
    categories = {site: SITES[site][2] for site in stats}
    plots.save_figure(plots.plot_crosscheck(merged, stats, categories), "crosscheck_nasa_power")
    header = info["header"]
    return {
        "available": True,
        "parameter": crosscheck.POWER_PARAMETER,
        "units": info["units"],
        "fetched": info["fetched"],
        "nasa_sources": ", ".join(header.get("sources", [])),
        "time_standard": header.get("time_standard"),
        "sites": list(stats),
        "largest_bias_percent": max(abs(numbers["bias_percent"]) for numbers in stats.values()),
        "lowest_correlation": min(numbers["correlation"] for numbers in stats.values()),
        "by_site": stats,
    }


# ---------------------------------------------------------------- PyTorch (optional)
def build_torch(solar, q3):
    """Optional PyTorch step: the autograd refit of Q3 and the daily-energy models.

    Returns a summary dict. Without PyTorch the step is skipped and everything
    else in the build still runs.
    """
    if not torch_models.TORCH_AVAILABLE:
        print("  PyTorch is not installed: step skipped")
        return {"available": False}

    # (a) the Q3 log-linear model again, by gradient descent
    a, b, loss = torch_models.fit_loglinear_autograd(q3["fit_years"], q3["fit_counts"])
    agree = bool(np.allclose([a, b], [q3["a"], q3["b"]], rtol=1e-6))
    print(f"  slope a     : autograd {a:.6f} | np.polyfit {q3['a']:.6f}")
    print(f"  intercept b : autograd {b:.4f} | np.polyfit {q3['b']:.4f}")
    print("  the two methods agree" if agree else "  WARNING: the two methods do not agree")

    # (b) three models for daily ground energy
    cloud = torch_models.cloud_frame()
    scores, predictions, info = torch_models.run_energy_models(solar, cloud)
    print(scores[["label", "rmse", "mae"]].round(3).to_string(index=False))
    save_csv(scores, "torch_model_scores.csv")
    save_csv(predictions, "torch_test_predictions.csv")

    site = torch_models.EXAMPLE_SITE
    year = int(predictions["date"].dt.year.max())
    example = predictions[(predictions["site"] == site) & (predictions["date"].dt.year == year)]
    plots.save_figure(plots.plot_torch_prediction(example, site, year), "torch_predicted_vs_actual")

    by_model = {row["model"]: row for row in scores.to_dict("records")}
    cloud_used = "cloud_cover" in info["features"]
    summary = {
        "available": True,
        "torch_version": torch_models.torch.__version__,
        "autograd": {
            "steps": torch_models.AUTOGRAD_STEPS,
            "learning_rate": torch_models.AUTOGRAD_LEARNING_RATE,
            "a": a, "b": b, "final_loss": loss,
            "polyfit_a": q3["a"], "polyfit_b": q3["b"],
            "a_difference": abs(a - q3["a"]), "b_difference": abs(b - q3["b"]),
            "agree": agree,
            "verdict": "agree" if agree else "do NOT agree",
        },
        "cloud_cover_used": cloud_used,
        "cloud_fetched": load_json(cloud_cache_path(site))["fetched"] if cloud_used else None,
        "hidden_units": torch_models.HIDDEN_UNITS,
        "seed": torch_models.SEED,
        "scores": by_model,
        "linear_vs_persistence_rmse_cut_percent":
            100 * (1 - by_model["linear"]["rmse"] / by_model["persistence"]["rmse"]),
        "mlp_vs_linear_rmse_cut_percent":
            100 * (1 - by_model["mlp"]["rmse"] / by_model["linear"]["rmse"]),
        "test_mean_kwh": predictions["kwh"].mean(),
        "mlp_rmse_share_of_mean": by_model["mlp"]["rmse"] / predictions["kwh"].mean(),
        "example_site": site,
        "example_year": year,
        "example_rmse_linear": torch_models.rmse(example["kwh"], example["linear"]),
        "example_rmse_mlp": torch_models.rmse(example["kwh"], example["mlp"]),
    }
    summary.update(info)
    summary["feature_count"] = len(info["features"])
    return summary


# ---------------------------------------------------------------- command line
def main():
    """Run the whole pipeline in order and write results/summary.json at the end."""
    summary = {"generated": date.today().isoformat()}

    print("== data ==")
    solar, launches, summary["data"] = build_data()
    print("== Q1 space multiplier ==")
    q1, summary["q1"] = build_q1(solar)
    print("== Q2 variability ==")
    summary["q2"] = build_q2(solar, q1)
    print("== Q3 launch cadence ==")
    q3, summary["q3"] = build_q3(launches)
    print("== NASA POWER cross-check ==")
    summary["crosscheck"] = build_crosscheck(solar)
    print("== PyTorch component ==")
    summary["torch"] = build_torch(solar, q3)

    write_summary(summary)
    print("build finished")


if __name__ == "__main__":
    main()
