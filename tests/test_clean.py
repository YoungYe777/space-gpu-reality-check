"""Tests for src/clean.py on small synthetic inputs (no network, no real data)."""

import numpy as np
import pandas as pd

from src.clean import complete_year_mask, launch_frame, mj_to_kwh, solar_frame

SITE = "Mojave Desert, CA"      # a real site name, so the merge with the site table finds it


def make_raw_site(start, end, missing_day=None):
    """Build a fake Open-Meteo response: 18 MJ/m² and 10 hours of sun on every day.

    `missing_day` (a "YYYY-MM-DD" string) gets a JSON null instead of a value,
    which is how the real API reports a missing observation.
    """
    days = list(pd.date_range(start, end, freq="D").strftime("%Y-%m-%d"))
    radiation = [18.0] * len(days)
    if missing_day is not None:
        radiation[days.index(missing_day)] = None
    return {"daily": {"time": days,
                      "shortwave_radiation_sum": radiation,
                      "sunshine_duration": [36000.0] * len(days)}}


def make_launch(net, name, status, vehicle="Falcon 9"):
    """Build one fake Launch Library record with the nested fields launch_frame() reads."""
    return {"net": net, "name": name, "status": {"abbrev": status},
            "rocket": {"configuration": {"name": vehicle}}}


def test_mj_to_kwh_on_a_number_and_an_array():
    assert mj_to_kwh(3.6) == 1.0
    np.testing.assert_allclose(mj_to_kwh(np.array([0.0, 7.2, 36.0])), [0.0, 2.0, 10.0])


def test_solar_frame_converts_units_and_merges_site_metadata():
    df, audit = solar_frame({SITE: make_raw_site("2019-01-01", "2019-12-31")})
    assert len(df) == 365
    np.testing.assert_allclose(df["kwh"], 5.0)             # 18 MJ / 3.6
    np.testing.assert_allclose(df["sunshine_h"], 10.0)     # 36000 s / 3600
    assert set(df["category"]) == {"desert"}
    assert list(df["month"].unique()) == list(range(1, 13))


def test_complete_year_filter_drops_the_year_with_a_gap():
    raw = {SITE: make_raw_site("2019-01-01", "2020-12-31", missing_day="2020-07-04")}
    df, audit = solar_frame(raw)
    assert list(df["year"].unique()) == [2019]             # 2020 has one missing day
    assert len(df) == 365
    row = audit.iloc[0]
    assert row["missing_mj"] == 1
    assert row["rows_dropped"] == 366                      # the whole leap year 2020
    assert row["complete_years"] == 1


def test_complete_year_mask_knows_leap_years():
    days = pd.date_range("2020-01-01", "2020-12-31", freq="D")      # 366 days
    full = pd.DataFrame({"site": "X", "date": days, "year": 2020, "kwh": 5.0})
    assert complete_year_mask(full).all()
    without_feb_29 = full[full["date"] != "2020-02-29"]
    assert not complete_year_mask(without_feb_29).any()


def test_launch_frame_keeps_only_past_real_attempts():
    results = [
        make_launch("2020-05-30T19:22:45Z", "Demo-2", "Success"),
        make_launch("2020-05-30T19:22:45Z", "Demo-2", "Success"),            # duplicate record
        make_launch("2021-03-30T12:00:00Z", "Test flight", "Failure", "Starship Prototype"),
        make_launch("2022-01-01T00:00:00Z", "Cancelled", "TBD"),             # not a real attempt
        make_launch("2999-01-01T00:00:00Z", "Far future", "Success"),        # not in the past
    ]
    df = launch_frame(results)
    assert list(df["name"]) == ["Demo-2", "Test flight"]
    assert list(df["year"]) == [2020, 2021]
    assert list(df["success"]) == [True, False]
    assert list(df["vehicle"]) == ["Falcon 9", "Starship Prototype"]
