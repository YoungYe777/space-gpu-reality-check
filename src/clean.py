"""Cleaning: turn the raw API JSON into tidy pandas DataFrames.

solar_frame()  -> one long table, one row per site per day, plus a missing-value audit
launch_frame() -> one row per real SpaceX launch attempt in the past
"""

import pandas as pd

from src.api import SITES

MJ_PER_KWH = 3.6            # 1 kWh = 3.6 MJ
SECONDS_PER_HOUR = 3600
REAL_ATTEMPTS = ["Success", "Failure", "Partial Failure"]   # status.abbrev values we keep


def mj_to_kwh(mj):
    """Convert energy from megajoules to kilowatt-hours (1 kWh = 3.6 MJ).

    Works on a single number, a NumPy array or a pandas Series, because the
    division is applied element by element. It is its own function so the unit
    conversion can be tested on its own.
    """
    return mj / MJ_PER_KWH


def complete_year_mask(df):
    """Return a boolean Series that is True for rows in a complete site-year.

    A site-year is complete when every one of its 365 (or 366) days has a kwh
    value. `transform("count")` writes the number of non-missing days of the
    row's own site-year next to every row, so it can be compared with the
    number of days that year should have.
    """
    days_with_data = df.groupby(["site", "year"])["kwh"].transform("count")
    days_in_year = df["date"].dt.is_leap_year.map({True: 366, False: 365})
    return days_with_data == days_in_year


def site_table():
    """Return a small DataFrame with one row per site: site, category, lat, lon.

    It is built from the SITES dict with a list comprehension and later merged
    into the solar data, so every daily row knows its site's category and position.
    """
    rows = [
        {"site": site, "category": category, "lat": lat, "lon": lon}
        for site, (lat, lon, category) in SITES.items()
    ]
    return pd.DataFrame(rows)


def solar_frame(raw):
    """Build the tidy solar table and a per-site missing-value audit.

    `raw` is the dict {site: Open-Meteo JSON} from fetch_all_solar(). Each
    response's "daily" block is a dict of parallel lists, which pandas turns
    into a DataFrame directly (JSON null becomes NaN). We convert MJ to kWh and
    seconds to hours, merge the site metadata, count missing values per site
    BEFORE dropping anything, and then keep only complete site-years so that
    yearly and monthly means are not biased by gaps.

    Returns (df, audit). df columns: date, site, category, lat, lon, mj, kwh,
    sunshine_h, year, month.
    """
    frames = []
    for site, data in raw.items():
        one = pd.DataFrame(data["daily"])
        one["site"] = site
        frames.append(one)
    df = pd.concat(frames, ignore_index=True)

    # types, names and units
    df["date"] = pd.to_datetime(df["time"])
    df["mj"] = pd.to_numeric(df["shortwave_radiation_sum"], errors="coerce")
    df["kwh"] = mj_to_kwh(df["mj"])
    df["sunshine_h"] = pd.to_numeric(df["sunshine_duration"], errors="coerce") / SECONDS_PER_HOUR
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month

    # add category / lat / lon to every row
    df = df.merge(site_table(), on="site", how="left")

    # audit: how many values are missing per site, before any row is removed
    audit = df.groupby("site").agg(
        rows=("date", "size"),
        first_day=("date", "min"),
        last_day=("date", "max"),
        missing_mj=("mj", lambda s: s.isna().sum()),
        missing_sunshine=("sunshine_h", lambda s: s.isna().sum()),
    )
    audit["missing_pct"] = 100 * audit["missing_mj"] / audit["rows"]

    # keep only complete years: every day of the year must have a kwh value
    complete = complete_year_mask(df)
    audit["rows_dropped"] = (~complete).groupby(df["site"]).sum()
    df = df[complete]

    audit["complete_years"] = df.groupby("site")["year"].nunique()
    audit = audit.reset_index()

    columns = ["date", "site", "category", "lat", "lon", "mj", "kwh",
               "sunshine_h", "year", "month"]
    df = df[columns].sort_values(["site", "date"]).reset_index(drop=True)
    return df, audit


def launch_frame(results):
    """Build the tidy launch table from the list of Launch Library launch dicts.

    Each launch is a nested dict (status -> abbrev, rocket -> configuration ->
    name), so pd.json_normalize flattens it into columns such as "status.abbrev".
    We keep only launches that already happened and were real attempts (Success,
    Failure or Partial Failure); scheduled or cancelled entries would inflate the
    yearly counts.

    Returns columns: net (UTC datetime), year, vehicle, status, success (bool).
    """
    flat = pd.json_normalize(results)
    df = pd.DataFrame({
        "net": pd.to_datetime(flat["net"], utc=True, errors="coerce"),
        "name": flat["name"],
        "vehicle": flat["rocket.configuration.name"],
        "status": flat["status.abbrev"],
    })
    df = df.dropna(subset=["net"])

    now = pd.Timestamp.now(tz="UTC")
    in_past = df["net"] <= now
    real_attempt = df["status"].isin(REAL_ATTEMPTS)
    df = df[in_past & real_attempt].copy()

    df["year"] = df["net"].dt.year
    df["success"] = df["status"] == "Success"
    df = df.drop_duplicates(subset=["net", "name"])
    return df.sort_values("net").reset_index(drop=True)
