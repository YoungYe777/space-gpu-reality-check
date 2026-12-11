"""Tests for src/torch_models.py. Skipped automatically when PyTorch is not installed."""

import numpy as np
import pandas as pd
import pytest

from src import analysis, torch_models

needs_torch = pytest.mark.skipif(not torch_models.TORCH_AVAILABLE, reason="PyTorch is not installed")


@needs_torch
def test_autograd_fit_matches_polyfit_on_noisy_exponential_data():
    rng = np.random.default_rng(0)
    years = np.arange(2010, 2025)
    counts = np.exp(0.3 * (years - 2010) + 1.0 + rng.normal(0, 0.1, size=len(years)))
    a_numpy, b_numpy = analysis.fit_exponential(years, counts)
    a_torch, b_torch, loss = torch_models.fit_loglinear_autograd(years, counts)
    assert np.isclose(a_torch, a_numpy, rtol=1e-6)
    assert np.isclose(b_torch, b_numpy, rtol=1e-6)


def test_standardize_uses_only_the_training_rows():
    train = np.array([[1.0, 10.0], [3.0, 30.0]])
    test = np.array([[2.0, 20.0], [5.0, 50.0]])
    train_scaled, test_scaled, mean, std = torch_models.standardize(train, test)
    np.testing.assert_allclose(train_scaled.mean(axis=0), 0.0, atol=1e-12)
    np.testing.assert_allclose(train_scaled.std(axis=0), 1.0)
    np.testing.assert_allclose(test_scaled, [[0.0, 0.0], [3.0, 3.0]])     # scaled with train mean 2, std 1


def test_rmse_and_mae_on_known_errors():
    actual = np.array([1.0, 2.0, 3.0, 4.0])
    predicted = np.array([1.0, 2.0, 3.0, 8.0])           # one miss of 4
    assert np.isclose(torch_models.mae(actual, predicted), 1.0)
    assert np.isclose(torch_models.rmse(actual, predicted), 2.0)


def test_persistence_is_the_same_day_one_year_earlier():
    days = pd.date_range("2023-01-01", "2024-12-31", freq="D")
    df = pd.DataFrame({"date": days, "site": "X", "year": days.year,
                       "kwh": np.arange(len(days), dtype=float)})
    out = torch_models.add_persistence(df).set_index("date")
    assert np.isnan(out.loc["2023-06-01", "persistence"])                 # no previous year
    assert out.loc["2024-03-05", "persistence"] == out.loc["2023-03-05", "kwh"]
    assert out.loc["2024-02-29", "persistence"] == out.loc["2023-02-28", "kwh"]    # leap day


def test_add_features_puts_the_day_of_year_on_a_circle():
    days = pd.to_datetime(["2023-01-01", "2023-12-31", "2023-07-02"])
    solar = pd.DataFrame({"date": days, "site": "X", "lat": 10.0, "sunshine_h": 5.0, "kwh": 4.0})
    df, features = torch_models.add_features(solar)
    assert features == torch_models.BASE_FEATURES
    np.testing.assert_allclose(df["doy_sin"] ** 2 + df["doy_cos"] ** 2, 1.0)
    assert abs(df["doy_cos"].iloc[0] - df["doy_cos"].iloc[1]) < 0.01      # Dec 31 is next to Jan 1
    assert df["doy_cos"].iloc[2] < -0.99                                  # mid-year is opposite
