"""Tests for src/analysis.py on small synthetic arrays where the right answer is known."""

import numpy as np
import pandas as pd

from src import analysis


def make_site_days(site, category, values, start="2019-01-01"):
    """Build a tiny solar table for one site with the given daily kWh values."""
    days = pd.date_range(start, periods=len(values), freq="D")
    return pd.DataFrame({"date": days, "site": site, "category": category,
                         "kwh": values, "year": days.year, "month": days.month})


def make_launches(counts_per_year):
    """Build a launch table with the given {year: number of launches}, evenly spaced in time."""
    times = []
    for year, count in counts_per_year.items():
        start = pd.Timestamp(year=year, month=1, day=1, tz="UTC")
        times += [start + pd.Timedelta(hours=24 * step) for step in range(count)]
    net = pd.Series(times)
    return pd.DataFrame({"net": net, "year": net.dt.year, "success": True})


# ---------------------------------------------------------------- Q1
def test_space_multiplier_of_a_constant_site():
    one_fifth = analysis.SPACE_KWH_PER_DAY / 5           # a site that gets exactly 1/5 of orbit
    q1 = analysis.q1_table(make_site_days("X", "desert", [one_fifth] * 10))
    row = q1.iloc[0]
    assert np.isclose(row["space_multiplier"], 5.0)
    assert np.isclose(row["leo_multiplier"], 5.0 * analysis.LEO_SUNLIT_FRACTION)
    assert np.isclose(row["capacity_factor"], one_fifth / 24)
    assert np.isclose(row["cv"], 0.0)                    # no day-to-day variation


def test_q1_table_ranks_the_sunnier_site_first():
    sunny = make_site_days("Sunny", "desert", [8.0, 8.0, 8.0])
    cloudy = make_site_days("Cloudy", "data_center", [2.0, 4.0, 3.0])
    q1 = analysis.q1_table(pd.concat([cloudy, sunny]))
    assert list(q1["site"]) == ["Sunny", "Cloudy"]
    assert np.isclose(q1.iloc[1]["space_multiplier"], analysis.SPACE_KWH_PER_DAY / 3.0)


def test_top_of_atmosphere_energy_matches_known_values():
    # FAO-56 tables give about 37.9 MJ/m2/day (10.5 kWh) at the equator in March
    assert np.isclose(analysis.toa_daily_kwh(0.0, 80), 10.5, rtol=0.02)
    assert analysis.toa_daily_kwh(80.0, 355) == 0.0              # polar night in December
    summer, winter = analysis.toa_daily_kwh(40.0, np.array([172, 355]))
    assert summer > 2 * winter                                   # long high-sun days vs short low-sun days


def test_decomposition_factors_multiply_to_the_space_multiplier():
    days = make_site_days("X", "desert", [5.0] * 365)
    days["lat"] = 35.0
    days["sunshine_h"] = 9.0
    row = analysis.q1_decomposition(days).iloc[0]
    assert np.isclose(row["geometry_factor"] * row["weather_factor"], row["space_multiplier"])
    assert np.isclose(row["clearness_index"], 1 / row["weather_factor"])
    assert 3.0 < row["geometry_factor"] < 5.0                    # mid-latitude: night and sun angle cost 3-5x


# ---------------------------------------------------------------- Q2
def test_longest_low_run_finds_length_and_start():
    values = np.array([5, 1, 1, 5, 1, 1, 1, 5])
    assert analysis.longest_low_run(values, threshold=2) == (3, 4)


def test_longest_low_run_edge_cases():
    assert analysis.longest_low_run(np.array([5, 6, 7]), threshold=2) == (0, None)   # no low day
    assert analysis.longest_low_run(np.array([1, 1, 1]), threshold=2) == (3, 0)      # all low
    assert analysis.longest_low_run(np.array([1, np.nan, 1]), threshold=2) == (1, 0)  # NaN ends a run


def test_worst_window_mean_finds_the_bad_week():
    days = pd.date_range("2019-01-01", periods=21, freq="D")
    daily = pd.Series([10.0] * 7 + [1.0] * 7 + [10.0] * 7, index=days)
    worst, last_day = analysis.worst_window_mean(daily)
    assert np.isclose(worst, 1.0)
    assert last_day == pd.Timestamp("2019-01-14")


def test_q2_variability_on_a_site_with_one_dark_streak():
    values = [4.0] * 100
    values[10] = 0.5                                     # one isolated low day
    values[40:45] = [0.5] * 5                            # a five-day streak
    table = analysis.q2_variability(make_site_days("X", "desert", values))
    row = table.iloc[0]
    assert row["longest_low_run_days"] == 5
    assert row["low_run_start"] == pd.Timestamp("2019-02-10")      # day 40 after Jan 1
    assert row["low_run_end"] == pd.Timestamp("2019-02-14")
    assert np.isclose(row["low_day_share"], 6 / 100)


def test_site_correlation_of_opposite_seasons():
    months = np.arange(1, 13)
    north = 5 + 3 * np.cos(2 * np.pi * (months - 6) / 12)          # peaks in June
    south = 5 - 3 * np.cos(2 * np.pi * (months - 6) / 12)          # peaks in December
    pivot = pd.DataFrame({"North": north, "South": south, "North2": north + 1}, index=months)
    correlation = analysis.q2_site_correlation(pivot)
    assert np.isclose(correlation.loc["North", "South"], -1.0)
    assert np.isclose(correlation.loc["North", "North2"], 1.0)
    site_a, site_b, r = analysis.lowest_correlation_pair(correlation)
    assert {site_a, site_b} == {"North", "South"} or {site_a, site_b} == {"South", "North2"}
    assert np.isclose(analysis.combined_best_worst_ratio(pivot, "North", "South"), 1.0)


# ---------------------------------------------------------------- Q3
def test_fit_exponential_recovers_a_known_growth_rate():
    years = np.arange(2010, 2021)
    counts = np.exp(0.3 * (years - 2010) + 1.0)          # grows by exp(0.3) = x1.35 per year
    a, b = analysis.fit_exponential(years, counts)
    assert np.isclose(a, 0.3)
    assert np.isclose(np.exp(a), np.exp(0.3))
    np.testing.assert_allclose(analysis.fitted_counts(years, a, b), counts)


def test_year_reached_with_yearly_doubling():
    a = np.log(2)                                        # doubles every year
    b = np.log(100) - a * 2020                           # 100 launches in 2020
    assert np.isclose(analysis.year_reached(800, a, b), 2023.0)    # 100 -> 200 -> 400 -> 800


def test_q3_fit_leaves_the_unfinished_last_year_out():
    launches = make_launches({2015: 1, 2016: 2, 2017: 4, 2018: 8, 2019: 16, 2020: 32, 2021: 3})
    q3 = analysis.q3_fit(launches)
    assert q3["last_year"] == 2021
    assert q3["fit_years"].max() == 2020                 # 2021 is still running
    assert np.isclose(q3["growth_factor"], 2.0)
    assert np.isclose(q3["doubling_time_years"], 1.0)
    assert np.isclose(q3["r_squared"], 1.0)


def test_gap_hours_between_launches():
    net = pd.Series(pd.to_datetime(["2020-01-03", "2020-01-01", "2020-01-02"], utc=True))
    np.testing.assert_allclose(analysis.gap_hours(net), [24.0, 24.0])      # sorted first


def test_r_squared_perfect_fit_and_mean_only():
    actual = np.array([1.0, 2.0, 3.0, 4.0])
    assert np.isclose(analysis.r_squared(actual, actual), 1.0)
    assert np.isclose(analysis.r_squared(actual, np.full(4, actual.mean())), 0.0)


def test_exponential_model_beats_linear_on_exponential_data():
    years = np.arange(2010, 2021)
    counts = np.exp(0.3 * (years - 2010) + 1.0)
    models = analysis.q3_model_comparison(years, counts, target=10_000)
    assert np.isclose(models["exponential"]["r2_counts"], 1.0)
    assert models["linear"]["r2_counts"] < models["exponential"]["r2_counts"]
    assert models["linear"]["year_reached"] > models["exponential"]["year_reached"]


def test_bootstrap_is_repeatable_and_brackets_the_estimate():
    rng = np.random.default_rng(1)
    years = np.arange(2010, 2025)
    counts = np.exp(0.3 * (years - 2010) + 1.0 + rng.normal(0, 0.2, size=len(years)))
    a, b = analysis.fit_exponential(years, counts)
    estimate = analysis.year_reached(10_000, a, b)
    first = analysis.bootstrap_year_reached(years, counts, 10_000, n_resamples=200, seed=0)
    second = analysis.bootstrap_year_reached(years, counts, 10_000, n_resamples=200, seed=0)
    assert first["low"] == second["low"] and first["high"] == second["high"]
    assert first["low"] < estimate < first["high"]
    assert first["used"] == 200
