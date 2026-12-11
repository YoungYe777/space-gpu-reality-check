# Data dictionary

Everything in `data/raw/` is an unmodified API response fetched by `src/api.py` or
`src/crosscheck.py`. Everything in `data/processed/` is written by `python -m src.build`
and can be deleted and rebuilt at any time.

## data/raw/ (API responses, JSON)

| File | Source | Content | Accessed |
| --- | --- | --- | --- |
| `solar_<site>.json` (11 files) | Open-Meteo Historical Weather API | `daily.time`, `daily.shortwave_radiation_sum` (MJ/m²), `daily.sunshine_duration` (s), 2015-01-01 to 2024-12-31 | 2026-11-24 |
| `cloud_<site>.json` (11 files) | Open-Meteo Historical Weather API | `data.daily.cloud_cover_mean` (%), same dates; the file also stores `source`, `fetched` and `params` | 2026-12-10 |
| `launches.json` | Launch Library 2 | `results`: one nested record per SpaceX launch since 2010; also `source`, `fetched`, `params` | 2026-11-24 |
| `nasa_<site>.json` (2 files) | NASA POWER Daily API | `data.properties.parameter.ALLSKY_SFC_SW_DWN` (kWh/m²/day, fill value -999); also `source`, `fetched`, `params` | 2026-12-10 |

## data/processed/ (tidy tables, CSV)

| File | One row per | Main columns |
| --- | --- | --- |
| `solar_daily.csv` | site and day | `date`, `site`, `category`, `lat`, `lon`, `mj` (MJ/m²), `kwh` (kWh/m²), `sunshine_h` (hours), `year`, `month` |
| `solar_missing_audit.csv` | site | rows, first and last day, missing values, rows dropped, complete years |
| `launches.csv` | launch attempt | `net` (UTC time), `name`, `vehicle`, `status`, `year`, `success` |
| `q1_sites.csv` | site | `mean_kwh`, `space_multiplier`, `leo_multiplier`, `capacity_factor`, `cv`, `p10_kwh`, `p10_share_of_mean` |
| `q1_decomposition.csv` | site | `toa_kwh` (top of atmosphere), `geometry_factor`, `weather_factor`, `clearness_index`, `sunshine_h` |
| `q2_monthly_pivot.csv` | calendar month | one column per site: mean daily kWh/m² |
| `q2_variability.csv` | site | best and worst month, `best_worst_ratio`, `longest_low_run_days`, `worst_week_share_of_mean`, `cv` |
| `q2_site_correlation.csv` | site | one column per site: Pearson r of the monthly profiles |
| `q3_launches_per_year.csv` | year | `launches` |
| `q3_launches_by_vehicle.csv` | year | one column per vehicle, `total`, `success_rate` |
| `q3_window_sensitivity.csv` | fit window | `first_year`, `points`, `growth_factor`, `year_reached` |
| `crosscheck_nasa_power.csv` | site and day | `kwh` (Open-Meteo), `nasa_kwh` (NASA POWER) |
| `torch_model_scores.csv` | model | test `rmse` and `mae` in kWh/m²/day |
| `torch_test_predictions.csv` | site and test day | `kwh`, `persistence`, `linear`, `mlp` |

Units: energy is per square metre of horizontal surface per day. 1 kWh = 3.6 MJ.
