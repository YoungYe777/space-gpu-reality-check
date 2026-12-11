"""Optional PyTorch component.

(a) fit_loglinear_autograd(): the Q3 log-linear model once more, this time found
    by gradient descent with autograd, to show it lands on the same slope and
    intercept as np.polyfit.
(b) run_energy_models(): a small model that estimates a day's ground solar
    energy from the calendar, the latitude and that day's weather. A persistence
    baseline, a linear model and a one-hidden-layer network are compared on
    years the models never saw.

Everything else in the project runs without PyTorch: if `import torch` fails,
TORCH_AVAILABLE is False and the build script skips this step.
"""

import numpy as np
import pandas as pd

from src.api import fetch_cloud_cover, site_list

try:
    import torch
    from torch import nn
    TORCH_AVAILABLE = True
except ImportError:                    # PyTorch is optional
    torch = None
    nn = None
    TORCH_AVAILABLE = False

SEED = 0
TRAIN_LAST_YEAR = 2022                 # train on 2015-2022, test on 2023-2024
HIDDEN_UNITS = 16
BASE_FEATURES = ["doy_sin", "doy_cos", "lat", "sunshine_h"]
EXAMPLE_SITE = "Ashburn, VA"           # the largest data-center hub, used for the figure
AUTOGRAD_STEPS = 2000                  # fixed number of Adam steps for the Q3 refit
AUTOGRAD_LEARNING_RATE = 0.05


# ---------------------------------------------------------------- (a) autograd refit
def fit_loglinear_autograd(years, counts, steps=AUTOGRAD_STEPS, learning_rate=AUTOGRAD_LEARNING_RATE):
    """Fit log(counts) = a * year + b by gradient descent; return (a, b, final loss).

    The years are standardized first ((year - mean) / std). Raw years are near
    2000, which makes the loss surface a long narrow valley where gradient
    descent crawls. The slope and intercept start at zero with
    requires_grad=True; each step computes the mean squared error on the log
    counts, loss.backward() lets autograd fill in the two gradients, and Adam
    moves the parameters. At the end the two numbers are converted back to the
    original year scale so they can be compared with np.polyfit.
    """
    years = np.asarray(years, dtype=float)
    mean, std = years.mean(), years.std()
    x = torch.tensor((years - mean) / std, dtype=torch.float64)
    y = torch.tensor(np.log(counts), dtype=torch.float64)

    slope = torch.zeros(1, dtype=torch.float64, requires_grad=True)
    intercept = torch.zeros(1, dtype=torch.float64, requires_grad=True)
    optimizer = torch.optim.Adam([slope, intercept], lr=learning_rate)
    for step in range(steps):
        optimizer.zero_grad()
        loss = torch.mean((slope * x + intercept - y) ** 2)
        loss.backward()
        optimizer.step()

    a = slope.item() / std                                   # undo the standardization
    b = intercept.item() - slope.item() * mean / std
    return a, b, loss.item()


# ---------------------------------------------------------------- (b) data preparation
def cloud_frame():
    """Return daily mean cloud cover for all sites (date, site, cloud_cover), or None.

    One extra Open-Meteo request per site, cached in data/raw/. If any site is
    missing, None is returned and the models run without the feature, so the
    training table has the same columns for every site.
    """
    frames = []
    for site in site_list():
        cached = fetch_cloud_cover(site.name, site.lat, site.lon)
        if cached is None:
            return None
        daily = cached["data"]["daily"]
        frames.append(pd.DataFrame({"date": pd.to_datetime(daily["time"]), "site": site.name,
                                    "cloud_cover": daily["cloud_cover_mean"]}))
    cloud = pd.concat(frames, ignore_index=True)
    cloud["cloud_cover"] = pd.to_numeric(cloud["cloud_cover"], errors="coerce")
    return cloud


def add_features(solar, cloud=None):
    """Return (table with the model inputs added, list of feature names).

    Day of year is a circle (December 31 is next to January 1), so it enters as
    a sine and a cosine. Cloud cover is merged in by site and date when it is
    available and has no gaps.
    """
    df = solar.copy()
    angle = 2 * np.pi * df["date"].dt.day_of_year / 365.25
    df["doy_sin"] = np.sin(angle)
    df["doy_cos"] = np.cos(angle)
    features = list(BASE_FEATURES)
    if cloud is not None:
        merged = df.merge(cloud, on=["site", "date"], how="left")
        if merged["cloud_cover"].notna().all():
            df = merged
            features.append("cloud_cover")
    return df, features


def add_persistence(df):
    """Add the baseline column `persistence`: the same site's value one year earlier.

    Every row is copied with its date moved one year forward and merged back, so
    2024-03-05 gets the energy of 2023-03-05. February 29 has no partner in the
    previous year and takes the value of the day before. The first year has no
    previous year and stays NaN (it is only used for training the other models).
    """
    previous = df[["site", "date", "kwh"]].copy()
    previous["date"] = previous["date"] + pd.DateOffset(years=1)
    previous = previous.rename(columns={"kwh": "persistence"}).drop_duplicates(["site", "date"])
    out = df.merge(previous, on=["site", "date"], how="left").sort_values(["site", "date"])
    out["persistence"] = out.groupby("site")["persistence"].ffill()      # fills February 29
    return out.reset_index(drop=True)


def standardize(train, test):
    """Scale each column to mean 0 and standard deviation 1, using the training rows only.

    The test rows are scaled with the TRAINING mean and std: the model must not
    learn anything, not even an average, from the years it is tested on.
    Returns (train_scaled, test_scaled, mean, std).
    """
    mean = train.mean(axis=0)
    std = train.std(axis=0)
    return (train - mean) / std, (test - mean) / std, mean, std


def rmse(actual, predicted):
    """Root mean squared error: like the typical error, but large misses count more."""
    return np.sqrt(np.mean((np.asarray(actual) - np.asarray(predicted)) ** 2))


def mae(actual, predicted):
    """Mean absolute error: the typical size of the error, in the units of the target."""
    return np.mean(np.abs(np.asarray(actual) - np.asarray(predicted)))


# ---------------------------------------------------------------- (b) models
def train_model(model, x_train, y_train, steps, learning_rate):
    """Train a model on the whole training set for a fixed number of Adam steps.

    The data is small enough to use all rows in every step (full batch), so
    there is no shuffling and the result is the same on every run with the same
    seed. Returns the final training loss.
    """
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
    loss_function = nn.MSELoss()
    for step in range(steps):
        optimizer.zero_grad()
        loss = loss_function(model(x_train), y_train)
        loss.backward()
        optimizer.step()
    return loss.item()


def run_energy_models(solar, cloud=None, steps=1500, learning_rate=0.01):
    """Train and test the three models. Returns (scores table, test rows with predictions, info).

    Target: daily ground energy in kWh/m²/day. Inputs and target are standardized
    with NumPy. The models are trained on 2015-2022 and scored on 2023-2024:
      persistence  the same calendar day one year earlier (uses no model at all)
      linear       nn.Linear(features, 1)
      mlp          nn.Linear(features, 16) -> ReLU -> nn.Linear(16, 1)
    """
    df, features = add_features(solar, cloud)
    df = add_persistence(df)
    train = df[df["year"] <= TRAIN_LAST_YEAR]
    test = df[df["year"] > TRAIN_LAST_YEAR].copy()

    x_train, x_test, x_mean, x_std = standardize(train[features].to_numpy(), test[features].to_numpy())
    y_mean, y_std = train["kwh"].mean(), train["kwh"].std()
    y_train = (train["kwh"].to_numpy() - y_mean) / y_std

    torch.set_num_threads(1)           # one thread: the same sums in the same order on every run
    x_train_t = torch.tensor(x_train, dtype=torch.float32)
    y_train_t = torch.tensor(y_train, dtype=torch.float32).reshape(-1, 1)
    x_test_t = torch.tensor(x_test, dtype=torch.float32)

    torch.manual_seed(SEED)
    linear = nn.Linear(len(features), 1)
    train_model(linear, x_train_t, y_train_t, steps, learning_rate)

    torch.manual_seed(SEED)
    mlp = nn.Sequential(nn.Linear(len(features), HIDDEN_UNITS), nn.ReLU(), nn.Linear(HIDDEN_UNITS, 1))
    train_model(mlp, x_train_t, y_train_t, steps, learning_rate)

    with torch.no_grad():                                    # predictions back in kWh/m²/day
        test["linear"] = linear(x_test_t).numpy().ravel() * y_std + y_mean
        test["mlp"] = mlp(x_test_t).numpy().ravel() * y_std + y_mean

    labels = {"persistence": "Persistence (same day, previous year)",
              "linear": "Linear model (nn.Linear)",
              "mlp": f"MLP (one hidden layer, {HIDDEN_UNITS} units)"}
    actual = test["kwh"].to_numpy()
    scores = pd.DataFrame([
        {"model": name, "label": label,
         "rmse": rmse(actual, test[name]), "mae": mae(actual, test[name])}
        for name, label in labels.items()
    ])
    info = {
        "features": features,
        "train_rows": len(train),
        "test_rows": len(test),
        "train_years": f"{train['year'].min()}-{train['year'].max()}",
        "test_years": f"{test['year'].min()}-{test['year'].max()}",
        "steps": steps,
        "learning_rate": learning_rate,
        "mlp_parameters": sum(parameter.numel() for parameter in mlp.parameters()),
        "linear_parameters": sum(parameter.numel() for parameter in linear.parameters()),
    }
    columns = ["date", "site", "kwh", "persistence", "linear", "mlp"]
    return scores, test[columns].reset_index(drop=True), info
