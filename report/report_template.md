# Space GPU Reality Check: Testing the Orbital Data Center Thesis with Open Data

**DSCI 510 Final Report, Fall 2026** · Yue (Nick) Ouyang · December 10, 2026

Code and data: <https://github.com/YoungYe777/space-gpu-reality-check>

## 1. Introduction, motivation and project questions

In a Dwarkesh Podcast episode published on February 5, 2026, Elon Musk argued that AI compute will move to orbit. The argument rests on a few numbers. A solar panel "can do about five times more power in space than on the ground". Space needs no batteries, because sunlight there does not change with season or weather. And within three to four years SpaceX would launch enough mass to add about {s[q3][target_gw_per_year]:.0f} GW of orbital compute per year. In the companion post *Notes on Space GPUs*, the host estimated about {s[q3][mw_per_launch_host]:.0f} MW of compute per Starship launch, so {s[q3][target_gw_per_year]:.0f} GW a year means about {s[q3][target_host]:,.0f} launches a year, roughly one per hour. Musk's own figures (150 t per launch × 100 kW per ton = {s[q3][mw_per_launch_musk]:.0f} MW) give about {s[q3][target_musk]:,.0f}.

Neither speaker checked these numbers against data. This is a rare public technology debate that comes down to a handful of numbers, and the data needed to test them is free: ten years of daily solar radiation for any point on Earth, and a record of every orbital launch. The problem also has the shape this course teaches: Internet API → JSON → Python structures → cleaning → pandas → NumPy → results.

The project asks three questions, one per claim.

- **Q1, the 5× claim.** How many times more solar energy does a panel receive in orbit than at real ground sites, and does the gap come from latitude or from weather? I compare five of the sunniest desert sites with six places where AI data centers are actually built.
- **Q2, the no-batteries claim.** How much does ground solar vary by season and from day to day? That variability is what forces ground operators to buy storage, and it is what orbit avoids.
- **Q3, the launch-cadence claim.** How fast has SpaceX's launch cadence grown, and if that growth simply continued, when would it reach the thousands of launches per year the thesis needs?

**Findings in brief** (the full claims-versus-evidence table is at the end of section 7).

1. *The 5× figure is a best case.* Only {s[q1][sites_at_or_below_claim]} of {s[data][solar_sites]} sites is at or below it ({s[q1][best_site]}, {s[q1][best_multiplier]:.1f}×). Desert sites average {s[q1][by_category][desert][mean]:.1f}× and real data-center locations {s[q1][by_category][data_center][mean]:.1f}×, up to {s[q1][worst_multiplier]:.1f}× in {s[q1][worst_site]}. Most of every multiplier is geometry (night and sun angle), not weather. But the claim also assumes an orbit that never enters the Earth's shadow: for a typical low orbit, sunlit {s[q1][leo_sunlit_fraction]:.0%} of the time, the range falls to {s[q1][leo_min_multiplier]:.1f}×–{s[q1][leo_max_multiplier]:.1f}×.
2. *The no-batteries advantage is real, and largest where the data centers are.* In {s[q2][most_seasonal_site]} the best month delivers {s[q2][most_seasonal_ratio]:.1f} times the energy of the worst, the longest run of low-sun days lasted {s[q2][longest_low_run_days]} days, and the worst week delivered {s[q2][by_site][Dublin, IE][worst_week_share_of_mean]:.0%} of a normal week.
3. *Launch cadence is the weak link.* SpaceX launches have grown {s[q3][growth_percent]:.0f}% a year, doubling every {s[q3][doubling_time_years]:.1f} years, to {s[q3][last_complete_count]} in {s[q3][fit_last_year]}. Continuing that trend reaches {s[q3][target_host]:,.0f} launches a year around {s[q3][year_reached_host]:.0f} (bootstrap 95% interval {s[q3][bootstrap][low]:.0f}–{s[q3][bootstrap][high]:.0f}). Reaching it by {s[q3][deadline_year]} would take {s[q3][required_growth_percent_by_deadline]:.0f}% growth a year, and {s[q3][partial_year]} is running below {s[q3][fit_last_year]}.

## 2. API/data sources and programmatic acquisition

All data is fetched by Python with `requests`; nothing is downloaded by hand. Every raw response is saved as JSON in `data/raw/`, so the analysis re-runs offline and stays inside the rate limits.

| Source and documentation | Data used | Authentication and limits | Access date |
| --- | --- | --- | --- |
| **Open-Meteo Historical Weather API** (primary). [Documentation](https://open-meteo.com/en/docs/historical-weather-api) | ERA5 reanalysis on a grid of about 25 km. Daily `shortwave_radiation_sum` (MJ/m²) and `sunshine_duration` (s) for {s[data][solar_sites]} sites, {s[data][solar_start]} to {s[data][solar_end]}: {s[data][solar_rows]:,} rows. A second request per site adds `cloud_cover_mean` (%) for section 6 | No key. Fair use under 10,000 calls a day. CC BY 4.0 | 2026-11-24; cloud cover {s[torch][cloud_fetched]} |
| **Launch Library 2**, The Space Devs (supporting). [Documentation](https://ll.thespacedevs.com/docs/) | Every SpaceX launch since 2010: time (`net`), status and rocket. {s[data][launch_records_raw]} records in {s[data][launch_pages]} pages | No key. 15 requests per hour, so responses are cached | {s[data][launch_fetched]} |
| **NASA POWER Daily API** (cross-check). [Documentation](https://power.larc.nasa.gov/docs/services/api/temporal/daily/) | Satellite-derived `{s[crosscheck][parameter]}` in `{s[crosscheck][units]}` (source {s[crosscheck][nasa_sources]}) for 2 sites, same dates | No key | {s[crosscheck][fetched]} |

*Table 1. Data sources. All three return JSON over HTTPS; the endpoints are constants at the top of `src/api.py` and `src/crosscheck.py`.*

**Sites.** Five best-sun desert sites (Mojave Desert, Boulder City, Phoenix, Midland, and the Atacama Desert in Chile) and six real AI data-center locations (Ashburn, Hillsboro, Memphis, Abilene, Dublin, Singapore). The coordinates live in one dictionary, `SITES`, in `src/api.py`.

**How the code acquires the data (`src/api.py`, `src/crosscheck.py`).**

- *One function for every request.* `get_json(url, params)` sends the GET request with a 30-second timeout, calls `raise_for_status()`, and catches `requests.RequestException` (timeouts, connection errors, HTTP error codes) and `ValueError` (a body that is not JSON). On failure it returns `None`, so one bad site cannot stop the pipeline.
- *Open-Meteo.* `fetch_solar(site, lat, lon)` makes one request per site; a single call returns all {s[data][solar_days_per_site]:,} days. The `daily` block of the response is a dictionary of parallel lists (`time`, `shortwave_radiation_sum`, `sunshine_duration`).
- *Launch Library 2.* The API returns 100 launches per page with a `next` URL. `iter_launch_pages()` is a generator that yields one page at a time and follows `next` until it is `null`; a generator fits because the number of pages is not known in advance. The `next` URL already contains the query string, so the parameters are sent only with the first page.
- *NASA POWER.* `fetch_nasa_power()` goes through the same `get_json()` and stores the access date next to the response.
- *Cache first.* Each fetch function checks for its file in `data/raw/` before using the network. If the launch endpoint answers HTTP 429 (rate limited), the code falls back to the development mirror and records which source was used; the data in this report came from the real endpoint.
- *Input checks.* The app accepts any latitude and longitude, so `coordinate_error()` validates the ranges before a request is sent. A small `Site` dataclass holds a location's name, latitude, longitude and category as named fields.

## 3. Data structure, cleaning and transformation

**Solar data (`src/clean.py`, `solar_frame`).** Each of the {s[data][solar_sites]} responses becomes a DataFrame with `pd.DataFrame(data["daily"])`; JSON `null` becomes `NaN`. The frames are stacked with `pd.concat` into one long table with one row per site per day ({s[data][solar_rows]:,} rows) and the columns `date`, `site`, `category`, `lat`, `lon`, `mj`, `kwh`, `sunshine_h`, `year`, `month`. The transformations are:

- `pd.to_datetime` on the date strings, then `.dt.year` and `.dt.month`;
- a unit conversion, `kwh = mj / 3.6` (1 kWh = 3.6 MJ), and sunshine seconds to hours;
- a `merge` with a small site table (category, latitude, longitude) built from `SITES` with a list comprehension;
- a missing-value audit per site, computed **before** any row is removed;
- a complete-year filter: a site-year is kept only if every one of its 365 or 366 days has a value, so a year with a missing season cannot bias a mean.

The audit found {s[data][solar_missing_energy_values]} missing radiation values and {s[data][solar_missing_sunshine_values]} missing sunshine values, so {s[data][solar_rows_dropped]} rows were dropped and all {s[data][solar_complete_years_per_site]} years are complete at every site. That is expected from a reanalysis, which has no sensor outages, but the filter stays in the pipeline because the app accepts any location, and the tests show that it drops a year with a single missing day.

**Launch data (`src/clean.py`, `launch_frame`).** Each launch is a nested dictionary, which `pd.json_normalize` flattens into columns such as `status.abbrev` and `rocket.configuration.name`. The cleaning keeps only launches in the past and only real attempts (status Success, Failure or Partial Failure), because scheduled or cancelled entries would inflate the yearly counts, and it drops duplicates. The result has {s[data][launch_attempts]} launch attempts from {s[data][launch_first]} to {s[data][launch_last]}: {s[data][launch_status_counts][Success]} successes, {s[data][launch_status_counts][Failure]} failures and {s[data][launch_status_counts][Partial Failure]} partial failures. {s[q3][prototype_launches]} of them are suborbital Starship prototype flights that Launch Library also lists; they are kept, and section 7 shows that removing them barely changes the result.

**Cross-check against NASA POWER (`src/crosscheck.py`).** ERA5 is a model product, so I compared it with an independent source at the sunniest US site and at the cloudiest site. NASA POWER marks missing days with the fill value −999, which the code turns into `NaN` (there were {s[crosscheck][by_site][Mojave Desert, CA][nasa_missing_days]} such days here). The two sources are aligned by date with an inner `merge`, and NumPy computes the bias (mean difference), the mean absolute error and the Pearson correlation.

{t[crosscheck]}

*Table 2. Open-Meteo against NASA POWER, daily values in kWh/m²/day, {s[data][solar_start]} to {s[data][solar_end]}. A positive bias means Open-Meteo is higher.*

![Open-Meteo against NASA POWER](../figures/crosscheck_nasa_power.png)

*Figure 1. Daily energy from the two sources. Dots on the dashed 1:1 line mean perfect agreement.*

*What the disagreement means for Q1.* The space multiplier depends only on the ten-year mean, so the bias is what matters. Open-Meteo is higher than NASA POWER by {s[crosscheck][by_site][Mojave Desert, CA][bias_percent]:.1f}% in the Mojave and by {s[crosscheck][by_site][Dublin, IE][bias_percent]:.1f}% in Dublin. With NASA POWER the multipliers would be {s[crosscheck][by_site][Mojave Desert, CA][multiplier_nasa]:.2f}× instead of {s[crosscheck][by_site][Mojave Desert, CA][multiplier_open_meteo]:.2f}×, and {s[crosscheck][by_site][Dublin, IE][multiplier_nasa]:.1f}× instead of {s[crosscheck][by_site][Dublin, IE][multiplier_open_meteo]:.1f}×. So the Q1 result holds to within about {s[crosscheck][largest_bias_percent]:.1f}% whichever source is used, the ranking of the sites does not change, and at the cloudy site the correction makes the gap to the claimed 5× larger, not smaller. Single days are less certain than the means: the sources differ by {s[crosscheck][by_site][Mojave Desert, CA][mae]:.2f} kWh/m²/day on a typical day in the Mojave ({s[crosscheck][by_site][Mojave Desert, CA][mae_percent]:.0f}% of the mean) and by {s[crosscheck][by_site][Dublin, IE][mae]:.2f} in Dublin ({s[crosscheck][by_site][Dublin, IE][mae_percent]:.0f}%), so the day-level statistics of Q2 carry more uncertainty than the multipliers.

**Processed files.** `python -m src.build` writes the tidy tables to `data/processed/`, the figures to `figures/`, and every number quoted in this report to `results/summary.json`.

## 4. pandas processing and analysis

pandas does the table work at every stage of the pipeline.

| Operation | Where | Purpose |
| --- | --- | --- |
| `pd.DataFrame`, `pd.concat`, `pd.json_normalize` | `clean.py` | Build tables from the JSON responses |
| `pd.to_datetime`, `.dt.year`, `.dt.day_of_year`, new columns | `clean.py`, `torch_models.py` | Dates, unit conversions, model features |
| `merge` | `clean.py`, `crosscheck.py`, `build.py` | Attach site metadata to every daily row; align Open-Meteo and NASA POWER by date; join the Q2 tables |
| `groupby().agg()`, `groupby().transform("count")` | `clean.py`, `build.py` | Missing-value audit; days with data per site-year; desert sites against data-center sites |
| boolean filters, `isin`, `mask`, `dropna`, `drop_duplicates`, `sort_values` | `clean.py`, `crosscheck.py` | Complete years, real launch attempts, fill values to `NaN` |
| `pivot_table(index="month", columns="site")`, `idxmax`, `idxmin` | `analysis.py` | Seasonal profile per site; best and worst month |
| `set_index("date").asfreq("D")`, `rolling(7).mean().min()` | `analysis.py` | A gap-free daily calendar per site; the worst 7-day window |
| `groupby("year").size()`, `groupby(["year", "vehicle"]).size().unstack()`, `value_counts` | `analysis.py` | Launches per year, per vehicle, per status |

*Table 3. pandas operations used in the project.*

The main result table of Q1 has one row per site, sorted by space multiplier.

{t[q1]}

*Table 4. Mean daily ground solar energy on a horizontal surface ({s[data][solar_start]} to {s[data][solar_end]}) and the resulting space multipliers. The capacity factor is the mean energy divided by 24 hours of full sun at 1 kW/m².*

## 5. NumPy computations and their purpose

**Space multiplier and variability (Q1, Q2).** For each site the daily kWh values are taken out of the DataFrame as a NumPy array. `np.mean` gives the mean ground energy, and the multiplier is the orbital energy divided by that mean. The orbital energy is not typed in: it is the solar constant, 1361 W/m² × 24 h ÷ 1000 = {s[q1][space_kwh_per_day]:.2f} kWh/m²/day, for a panel that always faces the sun and is never in shadow. `np.std / np.mean` is the coefficient of variation, a unit-free measure of day-to-day variability, and `np.percentile(kwh, 10)` is a "bad day". These quantities size storage on the ground.

**Top-of-atmosphere energy by vectorized trigonometry (Q1).** To separate latitude from weather, `toa_daily_kwh()` computes the energy a flat surface would receive with no atmosphere at all, from latitude and day of year (FAO-56 equation 21, with `np.sin`, `np.cos`, `np.tan` and `np.arccos` applied to whole arrays of days). Then multiplier = (orbit ÷ top of atmosphere) × (top of atmosphere ÷ ground): a geometry factor that depends only on latitude, and a weather factor.

**Exponential growth fit (Q3).** Launch counts grow by a percentage each year, not by a fixed number. That is exponential growth, `n = exp(a · year + b)`, and its logarithm is a straight line, so `a, b = np.polyfit(years, np.log(counts), 1)` fits it. The slope has a direct meaning: `np.exp(a)` is the yearly growth factor, `np.log(2) / a` is the doubling time, and solving the line for a target gives the year that cadence would be reached, `(np.log(target) - b) / a`. Only complete years are used: {s[q3][partial_year]} is unfinished, and {s[q3][years_without_launches][0]} had no launches (the logarithm of zero is undefined). A second `np.polyfit` on the raw counts gives a linear model for comparison, with R² computed for both.

**Bootstrap confidence interval (Q3).** The projected year rests on only {s[q3][fit_points]} points. With `np.random.default_rng(0)` the code draws the annual points again with replacement {s[q3][bootstrap][resamples]:,} times, refits the model each time, and takes the 2.5th and 97.5th percentiles of the projected year with `np.percentile`. The fixed seed makes the interval repeatable.

**Correlation (Q2 and the cross-check).** `np.corrcoef` on the monthly profiles gives an {s[data][solar_sites]} × {s[data][solar_sites]} matrix that says whether sites have their good and bad months together, and the same function gives the Pearson correlation between Open-Meteo and NASA POWER.

**Time between launches (Q3).** `np.diff` on the sorted launch timestamps gives the gap between consecutive launches, and `np.median` summarises it in hours. This turns "launches per year" into the quantity the thesis is really about: one launch per hour.

## 6. PyTorch component

PyTorch is optional in this course, so `src/torch_models.py` is guarded: if `import torch` fails, the build skips this step and everything else still runs. It does two things.

**(a) The Q3 fit again, with autograd.** The slope and intercept of the log-linear model are two tensors with `requires_grad=True`. The loss is the mean squared error on the log counts, `loss.backward()` computes the gradients, and `torch.optim.Adam` takes {s[torch][autograd][steps]:,} steps. The years are standardized first, because raw years near 2000 make gradient descent very slow. Converted back to the original scale, autograd gives a = {s[torch][autograd][a]:.6f} and b = {s[torch][autograd][b]:.4f}; `np.polyfit` gives a = {s[torch][autograd][polyfit_a]:.6f} and b = {s[torch][autograd][polyfit_b]:.4f}. The two methods {s[torch][autograd][verdict]} to the digits shown. This shows what `polyfit` does internally: it finds the line with the smallest squared error.

**(b) A small model for daily ground energy.** The target is a day's ground energy in kWh/m²/day. The {s[torch][feature_count]} inputs are the sine and cosine of the day of year, the latitude, the day's sunshine hours and its mean cloud cover. Inputs and target are standardized with NumPy using the training rows only. The models train on {s[torch][train_years]} ({s[torch][train_rows]:,} rows from all sites) and are scored on {s[torch][test_years]} ({s[torch][test_rows]:,} rows), years they never saw. Training uses the full batch, a fixed seed and {s[torch][steps]:,} Adam steps, and runs in seconds on a laptop CPU.

{t[torch]}

*Table 5. Errors on the test years {s[torch][test_years]}, all {s[data][solar_sites]} sites together. The mean daily energy in the test set is {s[torch][test_mean_kwh]:.2f} kWh/m²/day.*

![Predicted against actual](../figures/torch_predicted_vs_actual.png)

*Figure 2. {s[torch][example_site]} in {s[torch][example_year]}, a test year. Left: actual values and the MLP's estimates. Right: predicted against actual for the linear model and the MLP.*

*What the MLP adds, and what it does not.* The linear model cuts the persistence baseline's RMSE by {s[torch][linear_vs_persistence_rmse_cut_percent]:.0f}%, and the MLP cuts the linear model's by a further {s[torch][mlp_vs_linear_rmse_cut_percent]:.0f}%, to {s[torch][mlp_rmse_share_of_mean]:.0%} of the mean. The reason is physics, not magic. A day's energy is roughly the hours of sun multiplied by how high the sun stands, and that height depends on season and latitude. A linear model can only add its inputs, so an hour of sunshine is worth the same in June and in December, and on dark winter days it even predicts negative energy (Figure 2, right). One hidden layer with {s[torch][hidden_units]} ReLU units can bend enough to approximate the product. A hand-made feature such as sunshine hours × top-of-atmosphere energy would likely give the linear model most of that gain, which is why I call this a modest tabular problem: {s[torch][feature_count]} inputs, {s[torch][mlp_parameters]} parameters, no need for a deep network. Two more cautions. The sunshine hours and the cloud cover are from the same day as the target, so the model *estimates* a day's energy from that day's weather; it does not forecast. And the target is itself a reanalysis product, so part of what the network learns is how ERA5 turns clouds into radiation. The persistence baseline shows the other extreme: without same-day weather, the value from the same date one year earlier misses by {s[torch][scores][persistence][rmse]:.2f} kWh/m²/day, because weather does not repeat on a calendar.

## 7. Results, visualizations and interpretation

### Q1. Is it really 5× more power in space?

![Space multiplier per site](../figures/q1_space_multiplier.png)

*Figure 3. Space multiplier for each site: orbital energy ({s[q1][space_kwh_per_day]:.2f} kWh/m²/day) divided by the site's mean ground energy. The dashed line is the claimed 5×. Black diamonds repeat the calculation for an orbit that is sunlit {s[q1][leo_sunlit_fraction]:.0%} of the time.*

The claimed 5× is close to right for the best deserts and too low everywhere else. Desert sites range from {s[q1][by_category][desert][min]:.1f}× to {s[q1][by_category][desert][max]:.1f}× (mean {s[q1][by_category][desert][mean]:.1f}×). Real data-center locations range from {s[q1][by_category][data_center][min]:.1f}× to {s[q1][by_category][data_center][max]:.1f}× (mean {s[q1][by_category][data_center][mean]:.1f}×). So for the places where compute is actually built, the advantage of orbit is larger than Musk said.

![Geometry and weather factors](../figures/q1_decomposition.png)

*Figure 4. Each multiplier as a product of two factors on a log axis: geometry (orbit ÷ top of atmosphere at the site's latitude) and weather (top of atmosphere ÷ ground).*

Figure 4 answers "latitude or weather?". The geometry factor is what a flat panel loses to night and to a low sun even under a perfectly clear, airless sky. It depends only on latitude and runs from ×{s[q1][decomposition][geometry_min]:.1f} in {s[q1][decomposition][geometry_min_site]} to ×{s[q1][decomposition][geometry_max]:.1f} in {s[q1][decomposition][geometry_max_site]}. The weather factor is the further loss in the atmosphere: ×{s[q1][decomposition][weather_min]:.2f} in the {s[q1][decomposition][weather_min_site]}, where {s[q1][decomposition][clearness_max]:.0%} of the top-of-atmosphere energy reaches the ground, to ×{s[q1][decomposition][weather_max]:.2f} in {s[q1][decomposition][weather_max_site]}, where {s[q1][decomposition][clearness_min]:.0%} does. So geometry is the larger part of every multiplier, while the differences between sites come from both in about equal measure (correlation with the multiplier across the {s[data][solar_sites]} sites: {s[q1][decomposition][corr_multiplier_geometry]:.2f} for geometry, {s[q1][decomposition][corr_multiplier_weather]:.2f} for weather). Singapore shows the two apart: the best geometry of all sites and nearly the worst weather. The share of energy that gets through also tracks the sites' mean sunshine hours (r = {s[q1][decomposition][corr_clearness_sunshine]:.2f}), a second variable from the same API.

The orbit assumption matters as much as the site. The {s[q1][space_kwh_per_day]:.2f} kWh/m²/day figure is for a dawn–dusk sun-synchronous orbit that never enters the Earth's shadow. A typical low Earth orbit is sunlit about {s[q1][leo_sunlit_fraction]:.0%} of the time, which gives {s[q1][leo_kwh_per_day]:.1f} kWh/m²/day. Then the multipliers fall to {s[q1][leo_min_multiplier]:.1f}×–{s[q1][leo_max_multiplier]:.1f}×, and {s[q1][leo_sites_at_or_below_claim]} of {s[data][solar_sites]} sites are at or below 5×.

### Q2. How much does ground solar vary?

![Month by site heatmap](../figures/q2_month_site_heatmap.png)

*Figure 5. Mean daily ground solar energy by calendar month and site (darker = more energy). In orbit every cell would have the same colour.*

{t[q2]}

*Table 6. Variability per site. CV is the standard deviation of daily energy divided by its mean; the 10th-percentile day and the worst 7-day window are shares of the site's mean day; a low-sun day is below {s[q2][low_day_share_of_mean]:.0%} of that mean.*

![Worst week and longest low-sun streak](../figures/q2_low_sun.png)

*Figure 6. Left: the mean of the worst {s[q2][window_days]} consecutive days in ten years, as a share of the site's normal day. Right: the longest run of consecutive low-sun days.*

Ground solar is strongly seasonal away from the equator. The best month delivers {s[q2][most_seasonal_ratio]:.1f} times the energy of the worst month in {s[q2][most_seasonal_site]} and only {s[q2][flattest_ratio]:.1f} times in {s[q2][flattest_site]}; data-center sites average {s[q2][by_category][data_center][mean_best_worst_ratio]:.1f} and desert sites {s[q2][by_category][desert][mean_best_worst_ratio]:.1f}. The events that size storage are worse than the averages suggest. In {s[q2][longest_low_run_site]} the longest run of days below half of the mean lasted {s[q2][longest_low_run_days]} days, from {s[q2][longest_low_run_start]} to {s[q2][longest_low_run_end]}: a whole winter, far beyond what a battery can bridge. In {s[q2][worst_week_site]} the worst week delivered {s[q2][worst_week_share]:.0%} of a normal week. Even the desert sites had weeks at {s[q2][by_category][desert][min_worst_week_share]:.0%}–{s[q2][by_category][desert][max_worst_week_share]:.0%} of normal, although their longest low-sun streak is only {s[q2][by_category][desert][max_low_run_days]} days.

![Correlation between sites](../figures/q2_site_correlation.png)

*Figure 7. Correlation of the monthly profiles between sites (`np.corrcoef`). Blue: good and bad months coincide. Red: opposite seasons.*

Could panels at several sites smooth each other out? Figure 7 says: not within one hemisphere. Of the {s[q2][correlation_pairs]} pairs of sites, {s[q2][correlation_pairs_above_0_9]} have a correlation above 0.9; every northern site has its bad months at the same time, so spreading panels across the United States does not remove winter. The most opposite pair is {s[q2][correlation_lowest_pair][0]} and {s[q2][correlation_lowest_pair][1]} (r = {s[q2][correlation_lowest_r]:.2f}). Sharing a load half and half between them would give a best-to-worst month ratio of {s[q2][correlation_pair_ratio_combined]:.2f}, against {s[q2][correlation_pair_ratio_a]:.1f} and {s[q2][correlation_pair_ratio_b]:.1f} alone, but that needs a power line between continents. In orbit all of these numbers are flat. So the no-batteries advantage is real, and it is largest exactly where data centers are built today.

### Q3. How far is launch cadence from what the thesis needs?

![Launch cadence](../figures/q3_launch_cadence.png)

*Figure 8. SpaceX launches per year on a log axis, with the exponential fit and the two target cadences. The hollow point is {s[q3][partial_year]}, which is unfinished and not used in the fit.*

Over the {s[q3][fit_points]} complete years with launches ({s[q3][fit_first_year]}–{s[q3][fit_last_year]}) the fit gives a growth factor of ×{s[q3][growth_factor]:.2f} per year ({s[q3][growth_percent]:.0f}% a year), a doubling time of {s[q3][doubling_time_years]:.1f} years, and R² = {s[q3][r2_log]:.3f} on the log scale. SpaceX flew {s[q3][last_complete_count]} launches in {s[q3][fit_last_year]}, with an overall success rate of {s[q3][success_rate]:.1%}. If the trend simply continued, it would reach {s[q3][target_host]:,.0f} launches a year around {s[q3][year_reached_host]:.0f} and {s[q3][target_musk]:,.0f} around {s[q3][year_reached_musk]:.0f}. To get there by {s[q3][deadline_year]}, the "three to four years" of the podcast, launches would have to grow ×{s[q3][required_growth_factor_by_deadline]:.2f} every year from {s[q3][fit_last_year]} on; the fitted rate is ×{s[q3][growth_factor]:.2f}, and the best single year in the record was ×{s[q3][best_single_year_growth_factor]:.1f}. The median time between launches in {s[q3][partial_year]} is {s[q3][median_gap_hours_partial_year]:.0f} hours; {s[q3][target_host]:,.0f} launches a year means one every {s[q3][hours_between_launches_needed_host]:.1f} hours.

![Model comparison and bootstrap](../figures/q3_model_comparison.png)

*Figure 9. Left: the exponential and the linear model on a normal axis. Right: the year the exponential trend reaches {s[q3][target_host]:,.0f} launches a year in {s[q3][bootstrap][used]:,} bootstrap resamples of the annual points.*

{t[q3_sensitivity]}

*Table 7. How the projected year depends on the model and on the data used. The first row is the main result.*

How far can that date be trusted? Three checks. First, the model. The exponential model describes the counts far better than a linear one (R² {s[q3][models][exponential][r2_counts]:.2f} against {s[q3][models][linear][r2_counts]:.2f}), but the two disagree completely about the future: the linear model reaches the target only around the year {s[q3][models][linear][year_reached]:.0f}. The date depends entirely on growth staying exponential. Second, the points. The bootstrap interval is {s[q3][bootstrap][low]:.1f} to {s[q3][bootstrap][high]:.1f}, and the other exponential rows of Table 7 (shorter fit windows, no prototype flights, {s[q3][partial_year]} added) move the date by at most {s[q3][variants_max_shift_years]:.1f} years. The interval is narrow because the points lie close to the line; it measures the scatter of past years, not the risk that growth slows. Third, the newest data. In {s[q3][partial_year]} there were {s[q3][partial_count]} launches up to {s[data][launch_last]}, a pace of about {s[q3][partial_annualized]:.0f} for the full year, where the trend predicts {s[q3][partial_trend_prediction]:.0f}. If the year ends at that pace it will be the first decline since {s[q3][last_decline_year]}. Even the most optimistic row of Table 7 puts the target in {s[q3][variants_earliest_year]:.0f}, not within three or four years.

### The app

![The Streamlit app](../figures/app_sun.png)

*Figure 10. The "Sun" tab of the Streamlit app (`app.py`) for a location typed in by the user. The "Rockets" tab has sliders for MW per launch and target GW.*

The app makes the analysis reusable for any place and any assumption. In the first tab the user picks one of the {s[data][solar_sites]} sites or types a latitude and longitude; the app fetches ten years of data, runs the same cleaning and analysis functions as the build, and shows the multiplier, the monthly profile, the variability numbers and the rank among the project sites. In the second tab two sliders set the MW of compute per launch (5–20) and the target in GW per year (10–1,000), and the app shows the launches needed, the year the trend reaches them and its bootstrap interval.

### Claims versus evidence

| Claim | What the data shows | Confidence |
| --- | --- | --- |
| "Any given solar panel can do about five times more power in space than on the ground." | For an always-sunlit orbit: {s[q1][best_multiplier]:.1f}× at the best desert site, {s[q1][by_site][Mojave Desert, CA][space_multiplier]:.1f}×–{s[q1][by_category][desert][max]:.1f}× in US deserts, {s[q1][by_category][data_center][min]:.1f}×–{s[q1][by_category][data_center][max]:.1f}× at real data-center sites. Roughly right for the best ground sites, an understatement elsewhere. | **High** for the ground numbers (two independent sources agree within {s[crosscheck][largest_bias_percent]:.1f}%). **Medium** overall: flat panels and one orbit are assumed. |
| The 5× holds whatever the orbit (implied). | For an orbit sunlit {s[q1][leo_sunlit_fraction]:.0%} of the time: {s[q1][leo_min_multiplier]:.1f}×–{s[q1][leo_max_multiplier]:.1f}×; {s[q1][leo_sites_at_or_below_claim]} of {s[data][solar_sites]} sites at or below 5×. The claim needs a dawn–dusk orbit. | **Medium**: {s[q1][leo_sunlit_fraction]:.0%} is a typical value, not a design. |
| Space needs no batteries; the ground does. | Best-to-worst month ratio {s[q2][flattest_ratio]:.1f}–{s[q2][most_seasonal_ratio]:.1f}; worst week {s[q2][worst_week_share]:.0%}–{s[q2][mildest_worst_week_share]:.0%} of normal; low-sun streaks of {s[q2][shortest_low_run_days]}–{s[q2][longest_low_run_days]} days; northern sites move together. | **High** for the direction. **Medium** for the size: daily values differ between sources by {s[crosscheck][by_site][Mojave Desert, CA][mae_percent]:.0f}–{s[crosscheck][by_site][Dublin, IE][mae_percent]:.0f}%. |
| About {s[q3][target_host]:,.0f} launches a year within three to four years. | {s[q3][last_complete_count]} launches in {s[q3][fit_last_year]}; growth {s[q3][growth_percent]:.0f}% a year; trend reaches {s[q3][target_host]:,.0f} around {s[q3][year_reached_host]:.0f} ({s[q3][bootstrap][low]:.0f}–{s[q3][bootstrap][high]:.0f}); {s[q3][partial_year]} is below trend. | **High** that it is not three to four years at past growth rates. **Low** for any specific year: a {s[q3][fit_points]}-point extrapolation that depends on the model. |

*Table 8. The podcast's claims against the evidence in this report.*

## 8. Limitations and possible improvements

- **ERA5 is a reanalysis.** The solar values come from a weather model fitted to observations on a grid of about 25 km, not from a sensor at the site. The NASA POWER cross-check covers 2 of {s[data][solar_sites]} sites and found a bias of up to {s[crosscheck][largest_bias_percent]:.1f}%; the sunshine hours are a model output too.
- **Flat against tracking panels.** The ground numbers are for a horizontal surface, while the orbital panel always faces the sun. A tilted or sun-tracking panel on the ground recovers the sun-angle part of the geometry factor (not the night), so it would lower every multiplier.
- **Orbit assumption.** Only two cases are reported, always sunlit and {s[q1][leo_sunlit_fraction]:.0%} sunlit. Heat rejection, panel degradation and transmission are outside this project.
- **Launches are not mass to orbit.** Q3 counts launches, and {s[q3][last_complete_falcon9_share]:.0%} of the {s[q3][fit_last_year]} launches were Falcon 9; only {s[q3][last_complete_starship]} were Starship, the vehicle the thesis depends on. A count cannot show a shift to heavier vehicles.
- **Only {s[q3][fit_points]} annual points, and a partial year.** The fit has {s[q3][fit_points]} points, and {s[q3][partial_year]} ends on {s[data][launch_last]} in the data. Adding it at its pace so far moves the date only from {s[q3][year_reached_host]:.1f} to {s[q3][with_partial_year_reached_host]:.1f}, because one point among {s[q3][fit_points]} has little weight; that is a weakness of the method, not reassurance.
- **Model-choice sensitivity.** The same points give {s[q3][year_reached_host]:.0f} with an exponential model and about {s[q3][models][linear][year_reached]:.0f} with a linear one. Real growth usually follows an S-curve that looks exponential early on, and {s[q3][fit_points]} points cannot tell where it bends.
- **The PyTorch model estimates, it does not forecast** (section 6).

**Possible improvements.** Use hourly data and a panel model to compute tilted and tracking multipliers; weight launches by payload mass and fit a logistic curve; cross-check all {s[data][solar_sites]} sites and add ground-station measurements where they exist; add the "flat electricity generation" claim with the EIA API; and turn the Q2 statistics into a battery size in hours of storage.

## 9. Reproducibility, repository link and AI-tool disclosure

**Repository.** <https://github.com/YoungYe777/space-gpu-reality-check>

**How to run.** The project uses a `uv`-managed environment (Python 3.9; it also ran unchanged on Python 3.12 with pandas 3).

```
git clone https://github.com/YoungYe777/space-gpu-reality-check.git
cd space-gpu-reality-check
uv sync                          # install the pinned dependencies from uv.lock
uv run pytest -q                 # tests on small synthetic inputs
uv run python -m src.build       # data/raw -> data/processed, figures, results/summary.json
uv run python -m src.report      # fill this report's numbers from results/summary.json
uv run streamlit run app.py      # the app
```

Without `uv`: `pip install -r requirements.txt`, then the same commands without `uv run`. The raw API responses are cached in `data/raw/`, so the build needs no network; deleting a cache file makes the code download it again. Random steps use fixed seeds (bootstrap seed 0, PyTorch seed {s[torch][seed]}). The tests in `tests/` check the unit conversion, the complete-year filter, the low-sun streak, the recovery of a known growth rate, the pagination generator against a fake API, and the NASA fill value. Every number in this report is a placeholder in `report/report_template.md` that `src/report.py` fills from `results/summary.json`; none is typed by hand. The notebook `notebooks/demo.ipynb` walks through the pipeline step by step with the same functions and figures.

**AI-tool disclosure.** This project was pair-programmed with an AI coding assistant (Claude Code, by Anthropic). Working from my approved proposal (topic, questions, sites and data sources) and my step-by-step instructions, the assistant drafted most of the code in `src/`, `tests/`, `app.py` and the notebook, and drafted this report. I reviewed the code and the numbers, and I can explain every line.

## References

- Dwarkesh Podcast, "Elon Musk" episode, published February 5, 2026. <https://www.dwarkesh.com/p/elon-musk>
- Dwarkesh Patel, *Notes on Space GPUs*. <https://www.dwarkesh.com/p/notes-on-space-gpus>
- Open-Meteo, Historical Weather API documentation, <https://open-meteo.com/en/docs/historical-weather-api>. Zippenfenig, P. (2023). *Open-Meteo.com Weather API*. Zenodo, doi:10.5281/zenodo.7970649.
- Hersbach, H. et al. (2023). *ERA5 hourly data on single levels from 1940 to present*. Copernicus Climate Change Service.
- The Space Devs, Launch Library 2 API documentation. <https://ll.thespacedevs.com/docs/>
- NASA POWER, Daily API documentation. <https://power.larc.nasa.gov/docs/services/api/temporal/daily/>
- Kopp, G. & Lean, J. L. (2011). A new, lower value of total solar irradiance. *Geophysical Research Letters*, 38, L01706 (solar constant 1361 W/m²).
- Allen, R. G. et al. (1998). *FAO Irrigation and Drainage Paper 56*, Chapter 3 (extraterrestrial radiation, equation 21).
- DSCI 510, *Course Project Guidelines — Fall 2026*.
