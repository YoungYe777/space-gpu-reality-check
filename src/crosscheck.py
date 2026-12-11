"""Cross-check of the Open-Meteo solar values against NASA POWER for two sites.

NASA POWER is an independent, satellite-based estimate of the same quantity:
the daily all-sky shortwave energy that reaches a horizontal surface
(parameter ALLSKY_SFC_SW_DWN, kWh/m²/day in the "RE" community).
Docs: https://power.larc.nasa.gov/docs/services/api/temporal/daily/

If the two sources agree, the Q1 multipliers do not depend on which data set is
used. If they disagree, the size of the disagreement is an honest error bar.
"""

import time
from datetime import date

import numpy as np
import pandas as pd

from src.analysis import SPACE_KWH_PER_DAY
from src.api import (END, PAUSE_SECONDS, RAW_DIR, SITES, START, get_json, load_json,
                     save_json, site_slug)
from src.clean import mj_to_kwh

POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
POWER_PARAMETER = "ALLSKY_SFC_SW_DWN"
POWER_FILL_VALUE = -999                      # NASA POWER writes -999 where it has no value
CROSSCHECK_SITES = ["Mojave Desert, CA", "Dublin, IE"]     # the sunniest US site and the cloudiest site


def nasa_cache_path(site):
    """Return the cache file for one site's NASA POWER response, e.g. data/raw/nasa_dublin_ie.json."""
    return RAW_DIR / f"nasa_{site_slug(site)}.json"


def fetch_nasa_power(site, lat, lon, start=START, end=END, use_cache=True):
    """Return NASA POWER daily data for one site as {source, fetched, params, data}.

    Same pattern as the other fetch functions: the cache file is checked first,
    the request goes through get_json() (timeout, HTTP errors and bad JSON are
    handled there) and the response is saved together with the access date.
    Returns None if the request failed, so the build can skip the cross-check.
    """
    path = nasa_cache_path(site)
    if use_cache and path.exists():
        print(f"{site}: NASA POWER loaded from cache")
        return load_json(path)

    params = {
        "parameters": POWER_PARAMETER,
        "community": "RE",                   # renewable-energy units: kWh/m²/day
        "latitude": lat,
        "longitude": lon,
        "start": start.replace("-", ""),     # the API wants YYYYMMDD
        "end": end.replace("-", ""),
        "format": "JSON",
    }
    data, status = get_json(POWER_URL, params)
    time.sleep(PAUSE_SECONDS)
    if data is None or "properties" not in data:
        print(f"{site}: NASA POWER request FAILED (status {status})")
        return None
    cached = {"source": POWER_URL, "fetched": date.today().isoformat(), "params": params, "data": data}
    save_json(path, cached)
    print(f"{site}: NASA POWER fetched (status {status})")
    return cached


def nasa_frame(cached, site):
    """Turn one cached NASA POWER response into a DataFrame: date, site, nasa_kwh.

    The values arrive as a dict {"20150101": 3.21, ...}. The fill value -999
    means "no data" and becomes NaN, otherwise it would wreck every mean. If the
    API ever answered in MJ/m²/day the values are converted to kWh.
    """
    values = cached["data"]["properties"]["parameter"][POWER_PARAMETER]
    df = pd.DataFrame({"day": list(values.keys()), "nasa_kwh": list(values.values())})
    df["date"] = pd.to_datetime(df["day"], format="%Y%m%d")
    df["nasa_kwh"] = df["nasa_kwh"].mask(df["nasa_kwh"] <= POWER_FILL_VALUE)     # -999 -> NaN
    if "MJ" in power_units(cached):
        df["nasa_kwh"] = mj_to_kwh(df["nasa_kwh"])
    df["site"] = site
    return df[["date", "site", "nasa_kwh"]]


def power_units(cached):
    """Return the unit string NASA POWER reports for the parameter (e.g. "kW-hr/m^2/day")."""
    return cached["data"]["parameters"][POWER_PARAMETER]["units"]


def agreement_stats(open_meteo, nasa):
    """Compare two aligned NumPy arrays of daily energy and return a dict of statistics.

    bias is the mean difference (positive = Open-Meteo is higher), which moves
    the long-run mean and therefore the Q1 multiplier. The mean absolute error
    is the typical size of the disagreement on a single day. The Pearson
    correlation (np.corrcoef) says whether the two sources rise and fall together.
    """
    difference = open_meteo - nasa
    return {
        "days": len(difference),
        "open_meteo_mean": np.mean(open_meteo),
        "nasa_mean": np.mean(nasa),
        "bias": np.mean(difference),
        "bias_percent": 100 * np.mean(difference) / np.mean(nasa),
        "mae": np.mean(np.abs(difference)),
        "mae_percent": 100 * np.mean(np.abs(difference)) / np.mean(nasa),
        "correlation": np.corrcoef(open_meteo, nasa)[0, 1],
    }


def crosscheck_site(solar, site, cached):
    """Align the two sources by date for one site. Returns (merged table, stats dict).

    An inner merge on the date keeps only days both sources cover; days where
    NASA POWER has the fill value are counted and then dropped. The stats also
    include the space multiplier computed from each source on the same days.
    """
    ours = solar.loc[solar["site"] == site, ["date", "site", "kwh"]]
    merged = ours.merge(nasa_frame(cached, site), on=["date", "site"], how="inner")
    missing = merged["nasa_kwh"].isna().sum()
    merged = merged.dropna(subset=["kwh", "nasa_kwh"])

    stats = agreement_stats(merged["kwh"].to_numpy(), merged["nasa_kwh"].to_numpy())
    stats["nasa_missing_days"] = missing
    stats["multiplier_open_meteo"] = SPACE_KWH_PER_DAY / stats["open_meteo_mean"]
    stats["multiplier_nasa"] = SPACE_KWH_PER_DAY / stats["nasa_mean"]
    stats["multiplier_change_percent"] = 100 * (stats["multiplier_nasa"] / stats["multiplier_open_meteo"] - 1)
    return merged, stats


def run_crosscheck(solar, sites=CROSSCHECK_SITES):
    """Fetch (or load) NASA POWER for each site and compare it with the Open-Meteo values.

    Returns (merged table of all sites, {site: stats}, info dict). A site whose
    request failed is skipped, so the result can be empty when there is no
    network and no cache.
    """
    tables, stats, info = [], {}, {}
    for site in sites:
        lat, lon, category = SITES[site]
        cached = fetch_nasa_power(site, lat, lon)
        if cached is None:
            continue
        merged, stats[site] = crosscheck_site(solar, site, cached)
        tables.append(merged)
        info = {"fetched": cached["fetched"], "units": power_units(cached),
                "header": cached["data"].get("header", {})}
    merged_all = pd.concat(tables, ignore_index=True) if tables else pd.DataFrame()
    return merged_all, stats, info
