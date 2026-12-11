# DSCI 510 Project — High-Score Checklist (Orbital Data Centers Reality Check)

Grading emphasis (Guidelines §17): quality of programming, data processing, reasoning and analysis > complicated UI or advanced tools. Strategy: keep the solo scope, but deliver the depth the guidelines describe for a 2-student team (§12: 2 sources integrated, multiple NumPy computations, 3–4 questions, broader pandas analysis).

## Tier A — must have (do first, target: done by Nov 2)

| Guideline item | Where it shows up in the project |
| --- | --- |
| §2 API acquisition, documented (name, doc URL, access date, data type, limits/auth) | `src/api.py`: `fetch_solar()`, `iter_launch_pages()`; `data/README.md` data dictionary |
| §5 functions / decomposition | `src/api.py`, `src/clean.py`, `src/analysis.py`, `src/plots.py`, `app.py`; no logic in the notebook that is not in a module |
| §5 exception handling | timeouts, `raise_for_status`, `RequestException`/`ValueError`, HTTP 429 → cache fallback, per-site failure log |
| §5 comprehensions / iterators / generators / classes where natural | generator yielding Launch Library pages; `Site` dataclass; dict comprehension building the site table |
| §6 pandas (several operations, not just `df.head()`) | DataFrame from JSON, `to_datetime`, unit conversion column, `isna` audit + `dropna`/`interpolate`, filter complete years, `merge` with site metadata, `groupby`, `pivot_table`, `resample`, `rolling`, `sort_values`, `describe`, `json_normalize` |
| §7 NumPy (≥1 meaningful; plan 3+) | vectorized multiplier/capacity factor; `np.percentile`, CV; `np.polyfit` on log counts + `np.exp`; `np.diff` inter-launch gaps |
| §9 questions | Q1 5× claim, Q2 variability/storage, Q3 launch cadence |
| §10 visualization + simple UI | 4 charts with units and captions; Streamlit app, every number from processed DataFrames |
| §15 report structure | Intro/motivation/questions · sources & acquisition · data structure/cleaning · pandas analysis · NumPy & purpose · results & interpretation · limitations & improvements |

## Tier B — differentiators (independent; do in this order, stop anytime)

1. **Data cross-validation.** Pull NASA POWER daily irradiance for 2 sites; compute bias, MAE, correlation vs Open-Meteo with NumPy; one paragraph on what the disagreement means. Shows data-quality thinking.
2. **Decompose the 5×.** Waterfall: orbit 32.7 → top-of-atmosphere horizontal (`terrestrial_radiation`, night + sun angle) → clear-sky (atmosphere) → all-sky (clouds). Analytic TOA from the FAO-56 formula with vectorized trig as a check. Turns "the multiplier is X" into "here is where X comes from".
3. **Sensitivity table for Q1.** Orbit (100% vs 65% sunlit) × panel (horizontal GHI vs tracking DNI) → a range of multipliers per site; honest conclusion instead of one number.
4. **Model choice for Q3.** Exponential vs linear fit, R² for each, bootstrap confidence interval (`np.random.default_rng`) for the "year the cadence is reached"; doubling time.
5. **Site correlation matrix** (`np.corrcoef` of monthly profiles): does geographic diversity reduce variability? Links Q2 to the storage argument.
6. **Stretch Q4 with EIA API** (free key): "is electricity really flat?" — authentication = independent exploration (§11); a real 3-source integration.
7. **Tests + reproducibility.** `pytest` for cleaning/conversion functions on synthetic data (allowed for testing, §2); `requirements.txt`; `README.md` with one command to rebuild the data; fixed random seeds.
8. **Optional PyTorch (§8).** Fit the log-linear launch model by gradient descent with autograd; compare with `np.polyfit`. Small, honest, only if everything above is done.

## Tier C — presentation and demo

- Report: a "Claim vs. evidence" summary table (Musk/Dwarkesh number → what the data says → confidence); limitations: ERA5 is reanalysis, horizontal vs tracking panels, orbit assumption, launch count ≠ mass to orbit, 2015–2024 ≠ future.
- Charts: ranked multipliers with a 5× reference line; month × site seasonality heatmap; launches/year on a log axis with fitted trend and target lines; "worst 7-day window" per site. Axis labels with units, one-sentence caption each.
- Demo script (5 min): live API call (cache fallback if Wi-Fi fails) → DataFrame + cleaning audit → one NumPy computation explained → results → app with a live "any location" query. Prepare answers: why 32.7, why ERA5, how missing values are handled, why a log fit, what would change the conclusion.

## Common point-losers to avoid

Hard-coded results; notebook with no functions; pandas = `df.head()` only; NumPy = `np.array()` only; no error handling; charts without units; no limitations section; not being able to explain any line of your own code in the demo.
