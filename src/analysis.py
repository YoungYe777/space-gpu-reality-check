"""Analysis for the three claims. All NumPy computations live here.

q1_table()       -> space multiplier per site          (the "5x" claim)
q2_seasonality() -> month x site table and best/worst  (the "no batteries" claim)
q3_fit()         -> exponential launch-growth fit      (the launch-cadence claim)
"""

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- constants
SOLAR_CONSTANT_W_M2 = 1361.0                              # sunlight above the atmosphere
HOURS_PER_DAY = 24
SPACE_KWH_PER_DAY = SOLAR_CONSTANT_W_M2 * HOURS_PER_DAY / 1000   # 32.66, always sunlit orbit
LEO_SUNLIT_FRACTION = 0.65                                # typical low Earth orbit
CLAIMED_MULTIPLIER = 5.0                                  # the podcast claim under test

TARGET_GW_PER_YEAR = 100.0
MW_PER_LAUNCH_HOST = 10.0                                 # Dwarkesh: 10 MW per launch
MW_PER_LAUNCH_MUSK = 15.0                                 # Musk: 150 t x 100 kW/t
CLAIM_DEADLINE_YEAR = 2030                                # "three to four years" after the Feb 2026 episode
LAUNCH_TARGETS = {
    "host (10 MW/launch)": TARGET_GW_PER_YEAR * 1000 / MW_PER_LAUNCH_HOST,   # 10,000 per year
    "Musk (15 MW/launch)": TARGET_GW_PER_YEAR * 1000 / MW_PER_LAUNCH_MUSK,   # about 6,700 per year
}


# ---------------------------------------------------------------- Q1
def q1_table(df):
    """Return one row per site with its mean ground energy and space multiplier.

    For each site the daily kWh values are taken out of the DataFrame as a NumPy
    array, and NumPy computes the mean, the coefficient of variation (std / mean,
    a unit-free measure of day-to-day variability) and the 10th percentile (a
    "bad day"). space_multiplier = orbital energy / ground energy answers the 5x
    claim; leo_multiplier repeats it for an orbit that is sunlit 65% of the time.
    Sorted so the best ground sites (smallest multiplier) come first.
    """
    rows = []
    for (site, category), group in df.groupby(["site", "category"]):
        kwh = group["kwh"].to_numpy()
        mean_kwh = np.mean(kwh)
        p10 = np.percentile(kwh, 10)
        rows.append({
            "site": site,
            "category": category,
            "mean_kwh": mean_kwh,
            "space_multiplier": SPACE_KWH_PER_DAY / mean_kwh,
            "leo_multiplier": SPACE_KWH_PER_DAY * LEO_SUNLIT_FRACTION / mean_kwh,
            "capacity_factor": mean_kwh / HOURS_PER_DAY,
            "cv": np.std(kwh) / mean_kwh,
            "p10_kwh": p10,
            "p10_share_of_mean": p10 / mean_kwh,
        })
    table = pd.DataFrame(rows)
    return table.sort_values("space_multiplier").reset_index(drop=True)


def toa_daily_kwh(lat_degrees, day_of_year):
    """Daily solar energy on a flat surface at the top of the atmosphere, in kWh/m²/day.

    This is what a horizontal panel at this latitude would collect on this day
    of the year if the Earth had no air and no clouds: only the night and the
    angle of the sun reduce it. The formula is FAO-56 equation 21, written with
    vectorized NumPy trigonometry so it works on whole arrays of days at once:
    `distance` is the small yearly change of the Earth-Sun distance,
    `declination` the tilt of the Earth toward the sun on that day and `sunset`
    the hour angle of sunset (half the day length, in radians). np.clip keeps
    the arccos valid inside the polar circles (24 hours of day or of night).
    """
    lat = np.radians(lat_degrees)
    day = np.asarray(day_of_year, dtype=float)
    distance = 1 + 0.033 * np.cos(2 * np.pi * day / 365)
    declination = 0.409 * np.sin(2 * np.pi * day / 365 - 1.39)
    sunset = np.arccos(np.clip(-np.tan(lat) * np.tan(declination), -1, 1))
    solar_constant_kw = SOLAR_CONSTANT_W_M2 / 1000
    return (HOURS_PER_DAY / np.pi) * solar_constant_kw * distance * (
        sunset * np.sin(lat) * np.sin(declination)
        + np.cos(lat) * np.cos(declination) * np.sin(sunset))


def q1_decomposition(df):
    """Split each site's space multiplier into a geometry factor and a weather factor.

    space multiplier = (orbit / top of atmosphere) x (top of atmosphere / ground)

    The first factor is geometry: night and a low sun cost a flat panel this
    much even with a perfectly clear sky, and it depends only on latitude. The
    second factor is the atmosphere and the weather: air, haze and clouds. Its
    inverse is the clearness index, the share of the top-of-atmosphere energy
    that reaches the ground. Mean daily sunshine hours are added as an
    independent sign of how cloudy a site is.
    """
    rows = []
    for (site, category), group in df.groupby(["site", "category"]):
        toa = toa_daily_kwh(group["lat"].to_numpy(), group["date"].dt.day_of_year.to_numpy())
        mean_toa = np.mean(toa)
        mean_kwh = np.mean(group["kwh"].to_numpy())
        rows.append({
            "site": site,
            "category": category,
            "lat": group["lat"].iloc[0],
            "toa_kwh": mean_toa,
            "geometry_factor": SPACE_KWH_PER_DAY / mean_toa,
            "weather_factor": mean_toa / mean_kwh,
            "clearness_index": mean_kwh / mean_toa,
            "sunshine_h": group["sunshine_h"].mean(),
            "space_multiplier": SPACE_KWH_PER_DAY / mean_kwh,
        })
    table = pd.DataFrame(rows)
    return table.sort_values("space_multiplier").reset_index(drop=True)


# ---------------------------------------------------------------- Q2
def q2_seasonality(df):
    """Return (pivot, ratios) describing how ground solar changes over the year.

    pivot is a month x site table of mean daily kWh (pivot_table), the input of
    the heatmap. ratios has one row per site: its best month, worst month and
    best/worst ratio. A ratio of 4 means the panel makes 4 times more energy in
    its best month than in its worst, which is the gap storage would have to
    cover. In orbit this ratio is 1.
    """
    pivot = df.pivot_table(index="month", columns="site", values="kwh", aggfunc="mean")
    ratios = pd.DataFrame({
        "best_month": pivot.idxmax(),
        "worst_month": pivot.idxmin(),
        "best_kwh": pivot.max(),
        "worst_kwh": pivot.min(),
    })
    ratios["best_worst_ratio"] = ratios["best_kwh"] / ratios["worst_kwh"]
    ratios = ratios.sort_values("best_worst_ratio").reset_index()
    return pivot, ratios


# ---------------------------------------------------------------- Q3
def q3_fit(launches):
    """Fit exponential growth to launches per year and return a dict of results.

    Exponential growth n = exp(a * year + b) becomes a straight line after taking
    the log: log(n) = a * year + b. np.polyfit with degree 1 finds a and b. From
    them: growth factor per year = exp(a), doubling time = log(2) / a, and the
    year a target cadence is reached = (log(target) - b) / a.

    Only complete calendar years are used for the fit: the last year in the data
    is still running, so its count is too low and would bend the line down.
    The median time between launches comes from np.diff on sorted timestamps.
    """
    per_year = launches.groupby("year").size()
    last_year = int(launches["year"].max())
    complete = per_year[per_year.index < last_year]

    years = complete.index.to_numpy()
    counts = complete.to_numpy()
    a, b = fit_exponential(years, counts)

    # hours between consecutive launches
    gaps_h = gap_hours(launches["net"])
    recent_gaps_h = gap_hours(launches.loc[launches["year"] == last_year, "net"])

    return {
        "per_year": per_year,
        "fit_years": years,
        "last_year": last_year,
        "a": a,
        "b": b,
        "fit_counts": counts,
        "r_squared": r_squared(np.log(counts), a * years + b),   # fit quality on the log scale
        "growth_factor": np.exp(a),
        "doubling_time_years": np.log(2) / a,
        "year_reached": {name: year_reached(target, a, b) for name, target in LAUNCH_TARGETS.items()},
        "median_gap_hours_all": np.median(gaps_h),
        "median_gap_hours_last_year": np.median(recent_gaps_h),
        "success_rate": launches["success"].mean(),
    }


def gap_hours(net):
    """Return a NumPy array with the hours between consecutive launch times.

    The timestamps are sorted, np.diff subtracts each one from the next, and
    dividing by one hour turns the time differences into plain numbers.
    """
    times = np.sort(net.dt.tz_localize(None).to_numpy())
    return np.diff(times) / np.timedelta64(1, "h")


def year_reached(target, a, b):
    """Return the (fractional) year in which the fitted trend reaches `target` launches/yr."""
    return (np.log(target) - b) / a


def fitted_counts(years, a, b):
    """Return the launches per year predicted by the fit for an array of years."""
    return np.exp(a * np.asarray(years) + b)


def fit_exponential(years, counts):
    """Fit counts = exp(a * year + b) and return (a, b).

    Taking the log turns exponential growth into a straight line, so a degree-1
    np.polyfit on log(counts) finds the slope a and the intercept b.
    """
    a, b = np.polyfit(years, np.log(counts), 1)
    return a, b


def fit_linear(years, counts):
    """Fit counts = slope * year + intercept (a fixed number of extra launches each year)."""
    slope, intercept = np.polyfit(years, counts, 1)
    return slope, intercept


def r_squared(actual, predicted):
    """Return R squared: the share of the variation in `actual` that `predicted` explains.

    1 means a perfect fit; 0 means no better than always predicting the mean.
    """
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    residual = np.sum((actual - predicted) ** 2)
    total = np.sum((actual - np.mean(actual)) ** 2)
    return 1 - residual / total


# ---------------------------------------------------------------- Q2 extensions
LOW_DAY_SHARE = 0.5      # a "low" day delivers less than half of the site's mean
WINDOW_DAYS = 7          # length of the "worst week" window


def longest_low_run(values, threshold):
    """Return (length, start) of the longest run of consecutive values below `threshold`.

    A plain loop: it counts how long the current streak of low days is, resets the
    count when a day is not low, and remembers the longest streak seen so far and
    where it began. NaN is never below the threshold, so a missing day ends a
    streak. If no value is low the result is (0, None).
    """
    best_length, best_start = 0, None
    run_length, run_start = 0, 0
    for position, value in enumerate(values):
        if value < threshold:
            if run_length == 0:
                run_start = position
            run_length += 1
            if run_length > best_length:
                best_length, best_start = run_length, run_start
        else:
            run_length = 0
    return best_length, best_start


def worst_window_mean(daily, window=WINDOW_DAYS):
    """Return (lowest mean, last day) of the worst `window` consecutive days of a daily Series.

    rolling(window).mean() gives the mean of every block of `window` consecutive
    days, and .min() picks the worst block. A block that contains a missing day
    is NaN and is ignored.
    """
    window_means = daily.rolling(window).mean()
    return window_means.min(), window_means.idxmin()


def q2_variability(df):
    """Return one row per site with its low-sun streak and its worst 7-day window.

    A day is "low" when it delivers less than half of the site's mean daily
    energy over all years. The longest streak of low days and the worst week are
    the events that size storage: the battery (or backup power) has to carry the
    data center through them. asfreq("D") puts the days on a gap-free calendar
    first, so a missing day would show up as NaN instead of silently joining
    two streaks.
    """
    rows = []
    for site, group in df.groupby("site"):
        daily = group.set_index("date")["kwh"].asfreq("D")
        mean_kwh = daily.mean()
        threshold = LOW_DAY_SHARE * mean_kwh
        length, start = longest_low_run(daily.to_numpy(), threshold)
        worst_kwh, worst_end = worst_window_mean(daily)
        rows.append({
            "site": site,
            "low_day_threshold_kwh": threshold,
            "low_day_share": (daily < threshold).mean(),
            "longest_low_run_days": length,
            "low_run_start": daily.index[start] if length else pd.NaT,
            "low_run_end": daily.index[start + length - 1] if length else pd.NaT,
            "worst_week_kwh": worst_kwh,
            "worst_week_share_of_mean": worst_kwh / mean_kwh,
            "worst_week_end": worst_end,
        })
    table = pd.DataFrame(rows)
    return table.sort_values("worst_week_share_of_mean", ascending=False).reset_index(drop=True)


def q2_site_correlation(pivot):
    """Return the site x site correlation matrix of the monthly profiles as a DataFrame.

    Each column of `pivot` is one site's 12 monthly means. np.corrcoef wants one
    row per variable, so the table is transposed first. +1 means two sites have
    their good and bad months together; -1 means one is strong when the other is
    weak, which is when combining them would smooth the supply.
    """
    sites = list(pivot.columns)
    matrix = np.corrcoef(pivot.to_numpy().T)
    return pd.DataFrame(matrix, index=sites, columns=sites)


def lowest_correlation_pair(correlation):
    """Return (site_a, site_b, r) for the pair of different sites with the lowest correlation."""
    best = None
    sites = list(correlation.columns)
    for i, site_a in enumerate(sites):
        for site_b in sites[i + 1:]:
            r = correlation.loc[site_a, site_b]
            if best is None or r < best[2]:
                best = (site_a, site_b, r)
    return best


def combined_best_worst_ratio(pivot, site_a, site_b):
    """Return the best-month / worst-month ratio of two sites sharing the load half and half."""
    combined = (pivot[site_a] + pivot[site_b]) / 2
    return combined.max() / combined.min()


# ---------------------------------------------------------------- Q3 extensions
def q3_by_vehicle(launches):
    """Return launches per year and vehicle (rows = years, columns = vehicles).

    groupby + size counts the launches of each vehicle in each year and unstack
    turns the vehicle level into columns. The total and the success rate per
    year are added as two more columns.
    """
    table = launches.groupby(["year", "vehicle"]).size().unstack(fill_value=0)
    table["total"] = table.sum(axis=1)
    table["success_rate"] = launches.groupby("year")["success"].mean()
    return table


def q3_model_comparison(years, counts, target):
    """Fit the exponential and the linear model to the same points and compare them.

    R squared is computed on the launch counts for both models so the two
    numbers are comparable. The models disagree enormously about when `target`
    launches per year would be reached, which shows how much the answer depends
    on the choice of model.
    """
    a, b = fit_exponential(years, counts)
    slope, intercept = fit_linear(years, counts)
    return {
        "exponential": {
            "r2_counts": r_squared(counts, fitted_counts(years, a, b)),
            "r2_log": r_squared(np.log(counts), a * years + b),
            "year_reached": year_reached(target, a, b),
        },
        "linear": {
            "slope": slope,
            "intercept": intercept,
            "r2_counts": r_squared(counts, slope * years + intercept),
            "year_reached": (target - intercept) / slope,
        },
    }


def q3_window_sensitivity(years, counts, target, first_years):
    """Refit the exponential model on shorter, more recent windows of years.

    `first_years` is a dict {label: first year of the window}. If the growth
    rate were stable the rows would agree; where they differ, the projected year
    depends on which years are included in the fit.
    """
    rows = []
    for label, first_year in first_years.items():
        keep = years >= first_year
        a, b = fit_exponential(years[keep], counts[keep])
        rows.append({
            "window": label,
            "first_year": first_year,
            "points": keep.sum(),
            "growth_factor": np.exp(a),
            "year_reached": year_reached(target, a, b),
        })
    return pd.DataFrame(rows)


def bootstrap_year_reached(years, counts, target, n_resamples=1000, seed=0):
    """Bootstrap confidence interval for the year the exponential trend reaches `target`.

    The annual points (year, count) are drawn again with replacement, the
    exponential model is refitted to each resample, and the year it reaches the
    target is stored. The spread of those years shows how much the projection
    depends on the particular years we happen to have. The 2.5th and 97.5th
    percentiles are a 95% interval. A fixed seed makes the result repeatable.
    """
    rng = np.random.default_rng(seed)
    n = len(years)
    reached = []
    for resample in range(n_resamples):
        pick = rng.integers(0, n, size=n)            # n random positions, repeats allowed
        if len(np.unique(years[pick])) < 2:          # a line needs two different years
            continue
        a, b = fit_exponential(years[pick], counts[pick])
        if a > 0:                                    # a flat or falling trend never gets there
            reached.append(year_reached(target, a, b))
    reached = np.array(reached)
    low, median, high = np.percentile(reached, [2.5, 50, 97.5])
    return {"samples": reached, "low": low, "median": median, "high": high,
            "resamples": n_resamples, "used": len(reached)}
