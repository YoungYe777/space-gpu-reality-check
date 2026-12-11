# Progress log

## Data access log

| Data | Source | Accessed | Cache |
| --- | --- | --- | --- |
| Daily solar radiation and sunshine, 11 sites, 2015-2024 | Open-Meteo Historical Weather API | 2026-11-24 | `data/raw/solar_*.json` |
| SpaceX launches since 2010 (743 records, real endpoint) | Launch Library 2 | 2026-11-24 | `data/raw/launches.json` |
| Daily all-sky surface irradiance, 2 sites | NASA POWER Daily API | 2026-12-10 | `data/raw/nasa_*.json` |
| Daily mean cloud cover, 11 sites | Open-Meteo Historical Weather API | 2026-12-10 | `data/raw/cloud_*.json` |

## 2026-11-24: MVP and in-class demo

- `src/api.py`, `src/clean.py`, `src/analysis.py` and `notebooks/demo.ipynb`: acquisition with
  caching, cleaning with a missing-value audit, Q1 multipliers, Q2 seasonality, Q3 exponential fit.
- Demo script in `docs/DEMO_SCRIPT.md`.

## 2026-12-10: final phase

What was done

- `src/build.py`: one command rebuilds `data/processed/`, `figures/` and `results/summary.json`.
- `src/plots.py`: all chart code moved out of the notebook, so notebook, app and report share figures.
- `tests/`: pytest tests on synthetic inputs for cleaning, analysis, the API helpers, the
  cross-check and the PyTorch helpers.
- Q1: geometry-versus-weather decomposition with the FAO-56 top-of-atmosphere formula.
- Q2: longest low-sun streak, worst 7-day window, correlation matrix of the monthly profiles.
- Q3: launches by vehicle, linear versus exponential model with R², fit-window sensitivity,
  bootstrap interval for the year 10,000 launches a year is reached.
- `src/crosscheck.py`: NASA POWER cross-check for the Mojave Desert and Dublin.
- `src/torch_models.py`: autograd refit of the Q3 model; persistence, linear and MLP models for
  daily ground energy.
- `app.py`: Streamlit app with the Sun and Rockets tabs.
- The final report: `src/report.py` fills its numbers into a template from `results/summary.json`.
- `src/api.py`: launch pagination is now a generator (`iter_launch_pages`) and there is a `Site`
  dataclass. The launch data was not fetched again; the pagination is tested against a fake API.

What was learned

- The worst 7-day window has to be the minimum of the 7-day rolling *mean*
  (`rolling(7).mean().min()`); `rolling(7).min()` alone only returns the single worst day.
- Most of every space multiplier is geometry (night and sun angle), not weather.
- A bootstrap interval measures the scatter of the points, not the risk that the model is wrong:
  the exponential and the linear model disagree by about a thousand years.
- No LaTeX engine is installed on this machine, so the PDF is made by pandoc (Markdown to one
  self-contained HTML file) and headless Chrome (HTML to PDF).

- Running the clean copy on Python 3.12 pulled in pandas 3, which flagged `.dt.dayofyear` as
  deprecated; `.dt.day_of_year` works on both versions. All results were the same on both
  environments except the MLP's errors in the fourth significant digit.

Open questions

- The cross-check covers 2 of 11 sites.
- Flat panels only; a tilted or tracking panel would lower every multiplier.
- Launch counts are not mass to orbit.

Nothing on the final-phase list was skipped.

## 2026-12-10: report folder taken out of the repository

- The written report is submitted on Brightspace, so the `report/` folder (template, Markdown,
  PDF and the PDF script) is no longer kept in the repository and the README no longer links to it.
- The README template moved to `docs/README_template.md`. `src/report.py` fills the README from
  it and skips the report template where the `report/` folder does not exist.
- `src/report.py` now stops instead of overwriting a rendered file that was edited by hand after
  the last rendering.
