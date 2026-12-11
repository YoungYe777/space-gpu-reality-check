"""Tests for src/crosscheck.py with tiny hand-made inputs (no network)."""

import numpy as np
import pandas as pd

from src import crosscheck


def make_cached(values, units="kW-hr/m^2/day"):
    """Build a fake cached NASA POWER response holding the given {YYYYMMDD: value} dict."""
    return {"fetched": "2026-12-10",
            "data": {"properties": {"parameter": {crosscheck.POWER_PARAMETER: values}},
                     "parameters": {crosscheck.POWER_PARAMETER: {"units": units}}}}


def test_agreement_stats_on_known_arrays():
    stats = crosscheck.agreement_stats(np.array([2.0, 4.0, 6.0]), np.array([1.0, 4.0, 5.0]))
    assert stats["days"] == 3
    assert np.isclose(stats["bias"], 2 / 3)              # differences are +1, 0, +1
    assert np.isclose(stats["mae"], 2 / 3)
    assert np.isclose(stats["bias_percent"], 100 * (2 / 3) / (10 / 3))


def test_agreement_stats_of_identical_arrays():
    values = np.array([1.0, 3.0, 2.0, 5.0])
    stats = crosscheck.agreement_stats(values, values)
    assert stats["bias"] == 0 and stats["mae"] == 0
    assert np.isclose(stats["correlation"], 1.0)


def test_nasa_frame_turns_the_fill_value_into_nan():
    frame = crosscheck.nasa_frame(make_cached({"20200101": 3.5, "20200102": -999.0}), "X")
    assert list(frame["date"]) == [pd.Timestamp("2020-01-01"), pd.Timestamp("2020-01-02")]
    assert frame["nasa_kwh"].iloc[0] == 3.5
    assert np.isnan(frame["nasa_kwh"].iloc[1])


def test_nasa_frame_converts_megajoules():
    frame = crosscheck.nasa_frame(make_cached({"20200101": 7.2}, units="MJ/m^2/day"), "X")
    assert np.isclose(frame["nasa_kwh"].iloc[0], 2.0)


def test_crosscheck_site_aligns_by_date_and_drops_fill_days():
    solar = pd.DataFrame({"date": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]),
                          "site": "X", "kwh": [4.0, 5.0, 6.0]})
    cached = make_cached({"20200101": 4.0, "20200102": -999.0, "20200103": 5.0, "20200104": 9.0})
    merged, stats = crosscheck.crosscheck_site(solar, "X", cached)
    assert len(merged) == 2                              # Jan 2 is a fill value, Jan 4 has no partner
    assert stats["nasa_missing_days"] == 1
    assert np.isclose(stats["bias"], 0.5)                # (0 + 1) / 2
    assert stats["multiplier_nasa"] > stats["multiplier_open_meteo"]     # lower mean, higher multiplier
