# Space GPU Reality Check

**DSCI 510 course project, Fall 2026.** A data check of the "orbital data center" thesis from the Dwarkesh Podcast episode with Elon Musk (February 2026).

**Start here:** [final report (PDF)](report/report.pdf) · [report as Markdown](report/report.md) · [walk-through notebook](notebooks/demo.ipynb) · [every number in the report](results/summary.json)

The thesis says AI compute will move to orbit because a solar panel makes about five times more power in space, because space needs no batteries, and because SpaceX will soon launch about {s[q3][target_host]:,.0f} times a year. This project tests those three numbers with public data fetched through Internet APIs: ten years of daily solar radiation for {s[data][solar_sites]} ground sites (five sunny deserts and six real data-center locations) from Open-Meteo, cross-checked against NASA POWER, and every SpaceX launch since 2010 from Launch Library 2. Python with `requests`, pandas and NumPy does the acquisition, cleaning and analysis. A small PyTorch component, a Streamlit app and a test suite are included.

## Findings

1. **The 5× claim is a best case.** Only {s[q1][sites_at_or_below_claim]} of {s[data][solar_sites]} sites is at or below it ({s[q1][best_site]}, {s[q1][best_multiplier]:.1f}×). Desert sites average {s[q1][by_category][desert][mean]:.1f}× and real data-center locations {s[q1][by_category][data_center][mean]:.1f}×, up to {s[q1][worst_multiplier]:.1f}× in {s[q1][worst_site]}. Most of every multiplier is geometry (night and sun angle, ×{s[q1][decomposition][geometry_min]:.1f} to ×{s[q1][decomposition][geometry_max]:.1f}); weather adds ×{s[q1][decomposition][weather_min]:.2f} to ×{s[q1][decomposition][weather_max]:.2f}. For a typical low orbit, sunlit {s[q1][leo_sunlit_fraction]:.0%} of the time, the range falls to {s[q1][leo_min_multiplier]:.1f}×–{s[q1][leo_max_multiplier]:.1f}×.
2. **The no-batteries advantage is real, and largest where the data centers are.** In {s[q2][most_seasonal_site]} the best month delivers {s[q2][most_seasonal_ratio]:.1f} times the energy of the worst, the longest run of low-sun days lasted {s[q2][longest_low_run_days]} days, and the worst week delivered {s[q2][by_site][Dublin, IE][worst_week_share_of_mean]:.0%} of a normal week. Sites in the same hemisphere have their bad months together ({s[q2][correlation_pairs_above_0_9]} of {s[q2][correlation_pairs]} site pairs correlate above 0.9).
3. **Launch cadence is the weak link.** SpaceX launches have grown {s[q3][growth_percent]:.0f}% a year, doubling every {s[q3][doubling_time_years]:.1f} years, to {s[q3][last_complete_count]} in {s[q3][fit_last_year]}. Continuing that trend reaches {s[q3][target_host]:,.0f} launches a year around {s[q3][year_reached_host]:.0f} (bootstrap 95% interval {s[q3][bootstrap][low]:.0f}–{s[q3][bootstrap][high]:.0f}); a linear model says about {s[q3][models][linear][year_reached]:.0f}. Reaching it by {s[q3][deadline_year]} would take {s[q3][required_growth_percent_by_deadline]:.0f}% growth a year, and {s[q3][partial_year]} is running below {s[q3][fit_last_year]}.

![Space multiplier per site](figures/q1_space_multiplier.png)

*How many times more solar energy a panel receives in orbit than at each ground site. The dashed line is the claimed 5×; black diamonds are for an orbit that is sunlit {s[q1][leo_sunlit_fraction]:.0%} of the time.*

The numbers above are filled in from [`results/summary.json`](results/summary.json) by `src/report.py`; none is typed by hand.

## Data sources

| Source | Data used | Authentication and limits | Access date |
| --- | --- | --- | --- |
| [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) (primary) | ERA5 reanalysis: daily `shortwave_radiation_sum` (MJ/m²) and `sunshine_duration` (s), {s[data][solar_sites]} sites, {s[data][solar_start]} to {s[data][solar_end]}, {s[data][solar_rows]:,} rows; plus daily `cloud_cover_mean` (%) for the PyTorch model | No key. Fair use under 10,000 calls a day. CC BY 4.0 | 2026-11-24 (cloud cover {s[torch][cloud_fetched]}) |
| [Launch Library 2](https://ll.thespacedevs.com/docs/), The Space Devs (supporting) | Every SpaceX launch since 2010: time, status, rocket. {s[data][launch_records_raw]} records | No key. 15 requests per hour, so responses are cached | {s[data][launch_fetched]} |
| [NASA POWER Daily API](https://power.larc.nasa.gov/docs/services/api/temporal/daily/) (cross-check) | `{s[crosscheck][parameter]}` in kWh/m²/day for 2 sites, same dates | No key | {s[crosscheck][fetched]} |

All raw responses are cached in `data/raw/`. The columns of every file are described in [data/README.md](data/README.md).

## Install and run

The project uses a [uv](https://docs.astral.sh/uv/)-managed environment. `.python-version` selects Python 3.9, the version the project was developed with; uv downloads it if it is not installed.

```bash
git clone https://github.com/YoungYe777/space-gpu-reality-check.git
cd space-gpu-reality-check
uv sync                                   # install the pinned dependencies from uv.lock
uv run pytest -q                          # tests on small synthetic inputs
uv run python -m src.build                # data/raw -> data/processed, figures/, results/summary.json
uv run python -m src.report               # fill report/report.md and this README from summary.json
uv run streamlit run app.py               # the app, at http://localhost:8501
uv run jupyter lab notebooks/demo.ipynb   # the walk-through notebook
```

Without uv: `python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`, then the same commands without `uv run`.

- **No network is needed for the build.** It reads the cached responses in `data/raw/` and takes a few seconds. To download a file again, delete it and run `uv run python -m src.api` (Launch Library allows only 15 requests per hour). Only the app's "any latitude / longitude" mode makes a live request.
- **PyTorch is optional.** Without it the build skips the PyTorch step and everything else still runs.
- **The PDF** is made by `bash report/make_pdf.sh`: pandoc with a LaTeX engine if one is installed, otherwise pandoc to one HTML file and headless Chrome to PDF.
- **Fixed seeds** make the bootstrap interval and the PyTorch models repeatable.
- **Tested twice from a clean copy:** on Python 3.9 (pandas 2.3, torch 2.8) and on Python 3.12 with the newest releases (pandas 3.1, torch 2.15). Tests, build, app and notebook ran on both, and every number in `results/summary.json` came out the same except the MLP's errors, which differ in the fourth significant digit.

## The app

`app.py` has two tabs. **Sun**: pick one of the {s[data][solar_sites]} sites or type any latitude and longitude, and see the monthly profile, the space multiplier, the variability numbers and the rank among the project sites. **Rockets**: launches per year with the fitted trend; two sliders (MW of compute per launch, target GW per year) give the launches needed and the year the trend would reach them.

![Sun tab](figures/app_sun.png)

![Rockets tab](figures/app_rockets.png)

## Repository layout

```
.
├── README.md                 this page (rendered from report/README_template.md)
├── app.py                    Streamlit app with the tabs "Sun" and "Rockets"
├── src/
│   ├── api.py                requests calls to Open-Meteo and Launch Library 2, cache, pagination generator
│   ├── clean.py              JSON -> tidy DataFrames, unit conversion, missing-value audit
│   ├── analysis.py           Q1, Q2 and Q3: the pandas and NumPy analysis
│   ├── crosscheck.py         NASA POWER cross-check of the solar data
│   ├── torch_models.py       optional PyTorch component
│   ├── plots.py              every figure, shared by the notebook, the app and the report
│   ├── build.py              `python -m src.build`: runs the whole pipeline
│   └── report.py             `python -m src.report`: fills the report and this README with the numbers
├── tests/                    pytest tests on small synthetic inputs
├── notebooks/demo.ipynb      step-by-step walk-through (demo.html is an exported copy)
├── data/raw/                 cached API responses (JSON)
├── data/processed/           tidy tables (CSV), described in data/README.md
├── figures/                  figures written by the build, plus two app screenshots
├── results/summary.json      every number quoted in the report
├── report/                   report_template.md -> report.md -> report.pdf
├── docs/                     proposal, checklist, demo script, progress log
└── pyproject.toml, uv.lock, requirements.txt
```

## AI-tool disclosure

This project was pair-programmed with an AI coding assistant (Claude Code, by Anthropic). Working from my approved proposal and my step-by-step instructions, the assistant drafted most of the code, the tests and the report. I reviewed the code and the numbers, and I can explain every line.

## Data credits

Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0), based on ERA5 from the Copernicus Climate Change Service. Launch data from [Launch Library 2](https://thespacedevs.com/llapi) by The Space Devs. Cross-check data from the [NASA POWER](https://power.larc.nasa.gov/) project.
