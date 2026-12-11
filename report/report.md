# Space GPU Reality Check: Testing the Orbital Data Center Thesis with Open Data

**DSCI 510 Final Report, Fall 2026** · Yue (Nick) Ouyang · December 10, 2026

Code and data: <https://github.com/YoungYe777/space-gpu-reality-check>

## 1. Introduction, motivation and project questions

In a Dwarkesh Podcast episode published on February 5, 2026, Elon Musk argued that AI compute will move to orbit. The argument rests on a few numbers. A solar panel "can do about five times more power in space than on the ground". Space needs no batteries, because sunlight there does not change with season or weather. And within three to four years SpaceX would launch enough mass to add about 100 GW of orbital compute per year. In the companion post *Notes on Space GPUs*, the host estimated about 10 MW of compute per Starship launch, so 100 GW a year means about 10,000 launches a year, roughly one per hour. Musk's own figures (150 t per launch × 100 kW per ton = 15 MW) give about 6,667.

Neither speaker checked these numbers against data. This is a rare public technology debate that comes down to a handful of numbers, and the data needed to test them is free: ten years of daily solar radiation for any point on Earth, and a record of every orbital launch. The problem also has the shape this course teaches: Internet API → JSON → Python structures → cleaning → pandas → NumPy → results.

The project asks three questions, one per claim.

- **Q1, the 5× claim.** How many times more solar energy does a panel receive in orbit than at real ground sites, and does the gap come from latitude or from weather? I compare five of the sunniest desert sites with six places where AI data centers are actually built.
- **Q2, the no-batteries claim.** How much does ground solar vary by season and from day to day? That variability is what forces ground operators to buy storage, and it is what orbit avoids.
- **Q3, the launch-cadence claim.** How fast has SpaceX's launch cadence grown, and if that growth simply continued, when would it reach the thousands of launches per year the thesis needs?

**Findings in brief** (the full claims-versus-evidence table is at the end of section 7).

1. *The 5× figure is a best case.* Only 1 of 11 sites is at or below it (Atacama Desert, CL, 4.5×). Desert sites average 5.6× and real data-center locations 8.0×, up to 11.3× in Dublin, IE. Most of every multiplier is geometry (night and sun angle), not weather. But the claim also assumes an orbit that never enters the Earth's shadow: for a typical low orbit, sunlit 65% of the time, the range falls to 2.9×–7.4×.
2. *The no-batteries advantage is real, and largest where the data centers are.* In Dublin, IE the best month delivers 10.4 times the energy of the worst, the longest run of low-sun days lasted 95 days, and the worst week delivered 10% of a normal week.
3. *Launch cadence is the weak link.* SpaceX launches have grown 37% a year, doubling every 2.2 years, to 170 in 2025. Continuing that trend reaches 10,000 launches a year around 2038 (bootstrap 95% interval 2037–2040). Reaching it by 2030 would take 126% growth a year, and 2026 is running below 2025.

## 2. API/data sources and programmatic acquisition

All data is fetched by Python with `requests`; nothing is downloaded by hand. Every raw response is saved as JSON in `data/raw/`, so the analysis re-runs offline and stays inside the rate limits.

| Source and documentation | Data used | Authentication and limits | Access date |
| --- | --- | --- | --- |
| **Open-Meteo Historical Weather API** (primary). [Documentation](https://open-meteo.com/en/docs/historical-weather-api) | ERA5 reanalysis on a grid of about 25 km. Daily `shortwave_radiation_sum` (MJ/m²) and `sunshine_duration` (s) for 11 sites, 2015-01-01 to 2024-12-31: 40,183 rows. A second request per site adds `cloud_cover_mean` (%) for section 6 | No key. Fair use under 10,000 calls a day. CC BY 4.0 | 2026-11-24; cloud cover 2026-12-10 |
| **Launch Library 2**, The Space Devs (supporting). [Documentation](https://ll.thespacedevs.com/docs/) | Every SpaceX launch since 2010: time (`net`), status and rocket. 743 records in 8 pages | No key. 15 requests per hour, so responses are cached | 2026-11-24 |
| **NASA POWER Daily API** (cross-check). [Documentation](https://power.larc.nasa.gov/docs/services/api/temporal/daily/) | Satellite-derived `ALLSKY_SFC_SW_DWN` in `kW-hr/m^2/day` (source SYN1DEG) for 2 sites, same dates | No key | 2026-12-10 |

*Table 1. Data sources. All three return JSON over HTTPS; the endpoints are constants at the top of `src/api.py` and `src/crosscheck.py`.*

**Sites.** Five best-sun desert sites (Mojave Desert, Boulder City, Phoenix, Midland, and the Atacama Desert in Chile) and six real AI data-center locations (Ashburn, Hillsboro, Memphis, Abilene, Dublin, Singapore). The coordinates live in one dictionary, `SITES`, in `src/api.py`.

**How the code acquires the data (`src/api.py`, `src/crosscheck.py`).**

- *One function for every request.* `get_json(url, params)` sends the GET request with a 30-second timeout, calls `raise_for_status()`, and catches `requests.RequestException` (timeouts, connection errors, HTTP error codes) and `ValueError` (a body that is not JSON). On failure it returns `None`, so one bad site cannot stop the pipeline.
- *Open-Meteo.* `fetch_solar(site, lat, lon)` makes one request per site; a single call returns all 3,653 days. The `daily` block of the response is a dictionary of parallel lists (`time`, `shortwave_radiation_sum`, `sunshine_duration`).
- *Launch Library 2.* The API returns 100 launches per page with a `next` URL. `iter_launch_pages()` is a generator that yields one page at a time and follows `next` until it is `null`; a generator fits because the number of pages is not known in advance. The `next` URL already contains the query string, so the parameters are sent only with the first page.
- *NASA POWER.* `fetch_nasa_power()` goes through the same `get_json()` and stores the access date next to the response.
- *Cache first.* Each fetch function checks for its file in `data/raw/` before using the network. If the launch endpoint answers HTTP 429 (rate limited), the code falls back to the development mirror and records which source was used; the data in this report came from the real endpoint.
- *Input checks.* The app accepts any latitude and longitude, so `coordinate_error()` validates the ranges before a request is sent. A small `Site` dataclass holds a location's name, latitude, longitude and category as named fields.

## 3. Data structure, cleaning and transformation

**Solar data (`src/clean.py`, `solar_frame`).** Each of the 11 responses becomes a DataFrame with `pd.DataFrame(data["daily"])`; JSON `null` becomes `NaN`. The frames are stacked with `pd.concat` into one long table with one row per site per day (40,183 rows) and the columns `date`, `site`, `category`, `lat`, `lon`, `mj`, `kwh`, `sunshine_h`, `year`, `month`. The transformations are:

- `pd.to_datetime` on the date strings, then `.dt.year` and `.dt.month`;
- a unit conversion, `kwh = mj / 3.6` (1 kWh = 3.6 MJ), and sunshine seconds to hours;
- a `merge` with a small site table (category, latitude, longitude) built from `SITES` with a list comprehension;
- a missing-value audit per site, computed **before** any row is removed;
- a complete-year filter: a site-year is kept only if every one of its 365 or 366 days has a value, so a year with a missing season cannot bias a mean.

The audit found 0 missing radiation values and 0 missing sunshine values, so 0 rows were dropped and all 10 years are complete at every site. That is expected from a reanalysis, which has no sensor outages, but the filter stays in the pipeline because the app accepts any location, and the tests show that it drops a year with a single missing day.

**Launch data (`src/clean.py`, `launch_frame`).** Each launch is a nested dictionary, which `pd.json_normalize` flattens into columns such as `status.abbrev` and `rocket.configuration.name`. The cleaning keeps only launches in the past and only real attempts (status Success, Failure or Partial Failure), because scheduled or cancelled entries would inflate the yearly counts, and it drops duplicates. The result has 743 launch attempts from 2010-06-04 to 2026-11-22: 731 successes, 8 failures and 4 partial failures. 9 of them are suborbital Starship prototype flights that Launch Library also lists; they are kept, and section 7 shows that removing them barely changes the result.

**Cross-check against NASA POWER (`src/crosscheck.py`).** ERA5 is a model product, so I compared it with an independent source at the sunniest US site and at the cloudiest site. NASA POWER marks missing days with the fill value −999, which the code turns into `NaN` (there were 0 such days here). The two sources are aligned by date with an inner `merge`, and NumPy computes the bias (mean difference), the mean absolute error and the Pearson correlation.

| Site | Days | Open-Meteo mean | NASA POWER mean | Bias | Mean abs. error | Pearson r | Space multiplier (Open-Meteo → NASA) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mojave Desert, CA | 3,653 | 5.78 | 5.77 | +0.02 (+0.3%) | 0.27 | 0.983 | 5.65× → 5.67× |
| Dublin, IE | 3,653 | 2.88 | 2.76 | +0.12 (+4.4%) | 0.41 | 0.960 | 11.34× → 11.84× |

*Table 2. Open-Meteo against NASA POWER, daily values in kWh/m²/day, 2015-01-01 to 2024-12-31. A positive bias means Open-Meteo is higher.*

![Open-Meteo against NASA POWER](../figures/crosscheck_nasa_power.png)

*Figure 1. Daily energy from the two sources. Dots on the dashed 1:1 line mean perfect agreement.*

*What the disagreement means for Q1.* The space multiplier depends only on the ten-year mean, so the bias is what matters. Open-Meteo is higher than NASA POWER by 0.3% in the Mojave and by 4.4% in Dublin. With NASA POWER the multipliers would be 5.67× instead of 5.65×, and 11.8× instead of 11.3×. So the Q1 result holds to within about 4.4% whichever source is used, the ranking of the sites does not change, and at the cloudy site the correction makes the gap to the claimed 5× larger, not smaller. Single days are less certain than the means: the sources differ by 0.27 kWh/m²/day on a typical day in the Mojave (5% of the mean) and by 0.41 in Dublin (15%), so the day-level statistics of Q2 carry more uncertainty than the multipliers.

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

| Site | Category | Ground energy (kWh/m²/day) | Space multiplier | = geometry × weather | 65%-sunlit orbit | Capacity factor |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Atacama Desert, CL | desert | 7.26 | 4.5× | 3.6 × 1.27 | 2.9× | 30.3% |
| Mojave Desert, CA | desert | 5.78 | 5.6× | 3.9 × 1.43 | 3.7× | 24.1% |
| Phoenix, AZ | desert | 5.60 | 5.8× | 3.9 × 1.50 | 3.8× | 23.3% |
| Boulder City, NV | desert | 5.59 | 5.8× | 4.0 × 1.47 | 3.8× | 23.3% |
| Midland, TX | desert | 5.46 | 6.0× | 3.8 × 1.56 | 3.9× | 22.7% |
| Abilene, TX | data center | 5.18 | 6.3× | 3.8 × 1.64 | 4.1× | 21.6% |
| Singapore, SG | data center | 4.88 | 6.7× | 3.3 × 2.04 | 4.4× | 20.3% |
| Memphis, TN | data center | 4.50 | 7.3× | 4.0 × 1.84 | 4.7× | 18.8% |
| Ashburn, VA | data center | 4.08 | 8.0× | 4.1 × 1.93 | 5.2× | 17.0% |
| Hillsboro, OR | data center | 3.76 | 8.7× | 4.5 × 1.92 | 5.6× | 15.7% |
| Dublin, IE | data center | 2.88 | 11.3× | 5.1 × 2.21 | 7.4× | 12.0% |

*Table 4. Mean daily ground solar energy on a horizontal surface (2015-01-01 to 2024-12-31) and the resulting space multipliers. The capacity factor is the mean energy divided by 24 hours of full sun at 1 kW/m².*

## 5. NumPy computations and their purpose

**Space multiplier and variability (Q1, Q2).** For each site the daily kWh values are taken out of the DataFrame as a NumPy array. `np.mean` gives the mean ground energy, and the multiplier is the orbital energy divided by that mean. The orbital energy is not typed in: it is the solar constant, 1361 W/m² × 24 h ÷ 1000 = 32.66 kWh/m²/day, for a panel that always faces the sun and is never in shadow. `np.std / np.mean` is the coefficient of variation, a unit-free measure of day-to-day variability, and `np.percentile(kwh, 10)` is a "bad day". These quantities size storage on the ground.

**Top-of-atmosphere energy by vectorized trigonometry (Q1).** To separate latitude from weather, `toa_daily_kwh()` computes the energy a flat surface would receive with no atmosphere at all, from latitude and day of year (FAO-56 equation 21, with `np.sin`, `np.cos`, `np.tan` and `np.arccos` applied to whole arrays of days). Then multiplier = (orbit ÷ top of atmosphere) × (top of atmosphere ÷ ground): a geometry factor that depends only on latitude, and a weather factor.

**Exponential growth fit (Q3).** Launch counts grow by a percentage each year, not by a fixed number. That is exponential growth, `n = exp(a · year + b)`, and its logarithm is a straight line, so `a, b = np.polyfit(years, np.log(counts), 1)` fits it. The slope has a direct meaning: `np.exp(a)` is the yearly growth factor, `np.log(2) / a` is the doubling time, and solving the line for a target gives the year that cadence would be reached, `(np.log(target) - b) / a`. Only complete years are used: 2026 is unfinished, and 2011 had no launches (the logarithm of zero is undefined). A second `np.polyfit` on the raw counts gives a linear model for comparison, with R² computed for both.

**Bootstrap confidence interval (Q3).** The projected year rests on only 15 points. With `np.random.default_rng(0)` the code draws the annual points again with replacement 1,000 times, refits the model each time, and takes the 2.5th and 97.5th percentiles of the projected year with `np.percentile`. The fixed seed makes the interval repeatable.

**Correlation (Q2 and the cross-check).** `np.corrcoef` on the monthly profiles gives an 11 × 11 matrix that says whether sites have their good and bad months together, and the same function gives the Pearson correlation between Open-Meteo and NASA POWER.

**Time between launches (Q3).** `np.diff` on the sorted launch timestamps gives the gap between consecutive launches, and `np.median` summarises it in hours. This turns "launches per year" into the quantity the thesis is really about: one launch per hour.

## 6. PyTorch component

PyTorch is optional in this course, so `src/torch_models.py` is guarded: if `import torch` fails, the build skips this step and everything else still runs. It does two things.

**(a) The Q3 fit again, with autograd.** The slope and intercept of the log-linear model are two tensors with `requires_grad=True`. The loss is the mean squared error on the log counts, `loss.backward()` computes the gradients, and `torch.optim.Adam` takes 2,000 steps. The years are standardized first, because raw years near 2000 make gradient descent very slow. Converted back to the original scale, autograd gives a = 0.313135 and b = -629.0365; `np.polyfit` gives a = 0.313135 and b = -629.0365. The two methods agree to the digits shown. This shows what `polyfit` does internally: it finds the line with the smallest squared error.

**(b) A small model for daily ground energy.** The target is a day's ground energy in kWh/m²/day. The 5 inputs are the sine and cosine of the day of year, the latitude, the day's sunshine hours and its mean cloud cover. Inputs and target are standardized with NumPy using the training rows only. The models train on 2015-2022 (32,142 rows from all sites) and are scored on 2023-2024 (8,041 rows), years they never saw. Training uses the full batch, a fixed seed and 1,500 Adam steps, and runs in seconds on a laptop CPU.

| Model | Test RMSE (kWh/m²/day) | Test MAE (kWh/m²/day) |
| --- | ---: | ---: |
| Persistence (same day, previous year) | 1.42 | 0.95 |
| Linear model (nn.Linear) | 0.88 | 0.68 |
| MLP (one hidden layer, 16 units) | 0.37 | 0.27 |

*Table 5. Errors on the test years 2023-2024, all 11 sites together. The mean daily energy in the test set is 5.06 kWh/m²/day.*

![Predicted against actual](../figures/torch_predicted_vs_actual.png)

*Figure 2. Ashburn, VA in 2024, a test year. Left: actual values and the MLP's estimates. Right: predicted against actual for the linear model and the MLP.*

*What the MLP adds, and what it does not.* The linear model cuts the persistence baseline's RMSE by 38%, and the MLP cuts the linear model's by a further 58%, to 7% of the mean. The reason is physics, not magic. A day's energy is roughly the hours of sun multiplied by how high the sun stands, and that height depends on season and latitude. A linear model can only add its inputs, so an hour of sunshine is worth the same in June and in December, and on dark winter days it even predicts negative energy (Figure 2, right). One hidden layer with 16 ReLU units can bend enough to approximate the product. A hand-made feature such as sunshine hours × top-of-atmosphere energy would likely give the linear model most of that gain, which is why I call this a modest tabular problem: 5 inputs, 113 parameters, no need for a deep network. Two more cautions. The sunshine hours and the cloud cover are from the same day as the target, so the model *estimates* a day's energy from that day's weather; it does not forecast. And the target is itself a reanalysis product, so part of what the network learns is how ERA5 turns clouds into radiation. The persistence baseline shows the other extreme: without same-day weather, the value from the same date one year earlier misses by 1.42 kWh/m²/day, because weather does not repeat on a calendar.

## 7. Results, visualizations and interpretation

### Q1. Is it really 5× more power in space?

![Space multiplier per site](../figures/q1_space_multiplier.png)

*Figure 3. Space multiplier for each site: orbital energy (32.66 kWh/m²/day) divided by the site's mean ground energy. The dashed line is the claimed 5×. Black diamonds repeat the calculation for an orbit that is sunlit 65% of the time.*

The claimed 5× is close to right for the best deserts and too low everywhere else. Desert sites range from 4.5× to 6.0× (mean 5.6×). Real data-center locations range from 6.3× to 11.3× (mean 8.0×). So for the places where compute is actually built, the advantage of orbit is larger than Musk said.

![Geometry and weather factors](../figures/q1_decomposition.png)

*Figure 4. Each multiplier as a product of two factors on a log axis: geometry (orbit ÷ top of atmosphere at the site's latitude) and weather (top of atmosphere ÷ ground).*

Figure 4 answers "latitude or weather?". The geometry factor is what a flat panel loses to night and to a low sun even under a perfectly clear, airless sky. It depends only on latitude and runs from ×3.3 in Singapore, SG to ×5.1 in Dublin, IE. The weather factor is the further loss in the atmosphere: ×1.27 in the Atacama Desert, CL, where 79% of the top-of-atmosphere energy reaches the ground, to ×2.21 in Dublin, IE, where 45% does. So geometry is the larger part of every multiplier, while the differences between sites come from both in about equal measure (correlation with the multiplier across the 11 sites: 0.85 for geometry, 0.88 for weather). Singapore shows the two apart: the best geometry of all sites and nearly the worst weather. The share of energy that gets through also tracks the sites' mean sunshine hours (r = 0.94), a second variable from the same API.

The orbit assumption matters as much as the site. The 32.66 kWh/m²/day figure is for a dawn–dusk sun-synchronous orbit that never enters the Earth's shadow. A typical low Earth orbit is sunlit about 65% of the time, which gives 21.2 kWh/m²/day. Then the multipliers fall to 2.9×–7.4×, and 8 of 11 sites are at or below 5×.

### Q2. How much does ground solar vary?

![Month by site heatmap](../figures/q2_month_site_heatmap.png)

*Figure 5. Mean daily ground solar energy by calendar month and site (darker = more energy). In orbit every cell would have the same colour.*

| Site | Best ÷ worst month | CV of daily energy | 10th-percentile day | Longest low-sun streak (days) | Worst 7-day window |
| --- | ---: | ---: | ---: | ---: | ---: |
| Atacama Desert, CL | 2.1 | 0.25 | 66% | 3 | 49% |
| Mojave Desert, CA | 2.8 | 0.35 | 55% | 6 | 34% |
| Phoenix, AZ | 2.7 | 0.34 | 58% | 6 | 34% |
| Boulder City, NV | 2.9 | 0.36 | 54% | 7 | 30% |
| Midland, TX | 2.3 | 0.34 | 58% | 5 | 36% |
| Abilene, TX | 2.4 | 0.36 | 52% | 8 | 27% |
| Singapore, SG | 1.3 | 0.23 | 68% | 4 | 45% |
| Memphis, TN | 3.0 | 0.45 | 34% | 11 | 22% |
| Ashburn, VA | 3.3 | 0.50 | 33% | 11 | 18% |
| Hillsboro, OR | 7.4 | 0.66 | 20% | 64 | 10% |
| Dublin, IE | 10.4 | 0.72 | 19% | 95 | 10% |

*Table 6. Variability per site. CV is the standard deviation of daily energy divided by its mean; the 10th-percentile day and the worst 7-day window are shares of the site's mean day; a low-sun day is below 50% of that mean.*

![Worst week and longest low-sun streak](../figures/q2_low_sun.png)

*Figure 6. Left: the mean of the worst 7 consecutive days in ten years, as a share of the site's normal day. Right: the longest run of consecutive low-sun days.*

Ground solar is strongly seasonal away from the equator. The best month delivers 10.4 times the energy of the worst month in Dublin, IE and only 1.3 times in Singapore, SG; data-center sites average 4.6 and desert sites 2.6. The events that size storage are worse than the averages suggest. In Dublin, IE the longest run of days below half of the mean lasted 95 days, from 2020-11-07 to 2021-02-09: a whole winter, far beyond what a battery can bridge. In Hillsboro, OR the worst week delivered 10% of a normal week. Even the desert sites had weeks at 30%–49% of normal, although their longest low-sun streak is only 7 days.

![Correlation between sites](../figures/q2_site_correlation.png)

*Figure 7. Correlation of the monthly profiles between sites (`np.corrcoef`). Blue: good and bad months coincide. Red: opposite seasons.*

Could panels at several sites smooth each other out? Figure 7 says: not within one hemisphere. Of the 55 pairs of sites, 36 have a correlation above 0.9; every northern site has its bad months at the same time, so spreading panels across the United States does not remove winter. The most opposite pair is Atacama Desert, CL and Dublin, IE (r = -0.99). Sharing a load half and half between them would give a best-to-worst month ratio of 1.07, against 2.1 and 10.4 alone, but that needs a power line between continents. In orbit all of these numbers are flat. So the no-batteries advantage is real, and it is largest exactly where data centers are built today.

### Q3. How far is launch cadence from what the thesis needs?

![Launch cadence](../figures/q3_launch_cadence.png)

*Figure 8. SpaceX launches per year on a log axis, with the exponential fit and the two target cadences. The hollow point is 2026, which is unfinished and not used in the fit.*

Over the 15 complete years with launches (2010–2025) the fit gives a growth factor of ×1.37 per year (37% a year), a doubling time of 2.2 years, and R² = 0.974 on the log scale. SpaceX flew 170 launches in 2025, with an overall success rate of 98.4%. If the trend simply continued, it would reach 10,000 launches a year around 2038 and 6,667 around 2037. To get there by 2030, the "three to four years" of the podcast, launches would have to grow ×2.26 every year from 2025 on; the fitted rate is ×1.37, and the best single year in the record was ×2.0. The median time between launches in 2026 is 59 hours; 10,000 launches a year means one every 0.9 hours.

![Model comparison and bootstrap](../figures/q3_model_comparison.png)

*Figure 9. Left: the exponential and the linear model on a normal axis. Right: the year the exponential trend reaches 10,000 launches a year in 1,000 bootstrap resamples of the annual points.*

| Model and data | Points | Growth | R² on counts | Year 10,000 launches/yr is reached |
| --- | ---: | ---: | ---: | ---: |
| Exponential, all complete years (2010–2025) | 15 | ×1.37 per year | 0.97 | 2038.2 |
| Exponential, last 10 years (2016–2025) | 10 | ×1.38 per year |  | 2037.9 |
| Exponential, last 5 years (2021–2025) | 5 | ×1.49 per year |  | 2034.9 |
| Exponential, without the suborbital prototype flights | 15 | ×1.36 per year |  | 2038.5 |
| Exponential, 2026 added at its pace so far | 16 | ×1.36 per year |  | 2038.9 |
| Linear, all complete years | 15 | +9.7 launches per year | 0.70 | 3050 |

*Table 7. How the projected year depends on the model and on the data used. The first row is the main result.*

How far can that date be trusted? Three checks. First, the model. The exponential model describes the counts far better than a linear one (R² 0.97 against 0.70), but the two disagree completely about the future: the linear model reaches the target only around the year 3050. The date depends entirely on growth staying exponential. Second, the points. The bootstrap interval is 2036.8 to 2040.3, and the other exponential rows of Table 7 (shorter fit windows, no prototype flights, 2026 added) move the date by at most 3.3 years. The interval is narrow because the points lie close to the line; it measures the scatter of past years, not the risk that growth slows. Third, the newest data. In 2026 there were 129 launches up to 2026-11-22, a pace of about 144 for the full year, where the trend predicts 216. If the year ends at that pace it will be the first decline since 2019. Even the most optimistic row of Table 7 puts the target in 2035, not within three or four years.

### The app

![The Streamlit app](../figures/app_sun.png)

*Figure 10. The "Sun" tab of the Streamlit app (`app.py`) for a location typed in by the user. The "Rockets" tab has sliders for MW per launch and target GW.*

The app makes the analysis reusable for any place and any assumption. In the first tab the user picks one of the 11 sites or types a latitude and longitude; the app fetches ten years of data, runs the same cleaning and analysis functions as the build, and shows the multiplier, the monthly profile, the variability numbers and the rank among the project sites. In the second tab two sliders set the MW of compute per launch (5–20) and the target in GW per year (10–1,000), and the app shows the launches needed, the year the trend reaches them and its bootstrap interval.

### Claims versus evidence

| Claim | What the data shows | Confidence |
| --- | --- | --- |
| "Any given solar panel can do about five times more power in space than on the ground." | For an always-sunlit orbit: 4.5× at the best desert site, 5.6×–6.0× in US deserts, 6.3×–11.3× at real data-center sites. Roughly right for the best ground sites, an understatement elsewhere. | **High** for the ground numbers (two independent sources agree within 4.4%). **Medium** overall: flat panels and one orbit are assumed. |
| The 5× holds whatever the orbit (implied). | For an orbit sunlit 65% of the time: 2.9×–7.4×; 8 of 11 sites at or below 5×. The claim needs a dawn–dusk orbit. | **Medium**: 65% is a typical value, not a design. |
| Space needs no batteries; the ground does. | Best-to-worst month ratio 1.3–10.4; worst week 10%–49% of normal; low-sun streaks of 3–95 days; northern sites move together. | **High** for the direction. **Medium** for the size: daily values differ between sources by 5–15%. |
| About 10,000 launches a year within three to four years. | 170 launches in 2025; growth 37% a year; trend reaches 10,000 around 2038 (2037–2040); 2026 is below trend. | **High** that it is not three to four years at past growth rates. **Low** for any specific year: a 15-point extrapolation that depends on the model. |

*Table 8. The podcast's claims against the evidence in this report.*

## 8. Limitations and possible improvements

- **ERA5 is a reanalysis.** The solar values come from a weather model fitted to observations on a grid of about 25 km, not from a sensor at the site. The NASA POWER cross-check covers 2 of 11 sites and found a bias of up to 4.4%; the sunshine hours are a model output too.
- **Flat against tracking panels.** The ground numbers are for a horizontal surface, while the orbital panel always faces the sun. A tilted or sun-tracking panel on the ground recovers the sun-angle part of the geometry factor (not the night), so it would lower every multiplier.
- **Orbit assumption.** Only two cases are reported, always sunlit and 65% sunlit. Heat rejection, panel degradation and transmission are outside this project.
- **Launches are not mass to orbit.** Q3 counts launches, and 97% of the 2025 launches were Falcon 9; only 5 were Starship, the vehicle the thesis depends on. A count cannot show a shift to heavier vehicles.
- **Only 15 annual points, and a partial year.** The fit has 15 points, and 2026 ends on 2026-11-22 in the data. Adding it at its pace so far moves the date only from 2038.2 to 2038.9, because one point among 15 has little weight; that is a weakness of the method, not reassurance.
- **Model-choice sensitivity.** The same points give 2038 with an exponential model and about 3050 with a linear one. Real growth usually follows an S-curve that looks exponential early on, and 15 points cannot tell where it bends.
- **The PyTorch model estimates, it does not forecast** (section 6).

**Possible improvements.** Use hourly data and a panel model to compute tilted and tracking multipliers; weight launches by payload mass and fit a logistic curve; cross-check all 11 sites and add ground-station measurements where they exist; add the "flat electricity generation" claim with the EIA API; and turn the Q2 statistics into a battery size in hours of storage.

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

Without `uv`: `pip install -r requirements.txt`, then the same commands without `uv run`. The raw API responses are cached in `data/raw/`, so the build needs no network; deleting a cache file makes the code download it again. Random steps use fixed seeds (bootstrap seed 0, PyTorch seed 0). The tests in `tests/` check the unit conversion, the complete-year filter, the low-sun streak, the recovery of a known growth rate, the pagination generator against a fake API, and the NASA fill value. Every number in this report is a placeholder in `report/report_template.md` that `src/report.py` fills from `results/summary.json`; none is typed by hand. The notebook `notebooks/demo.ipynb` walks through the pipeline step by step with the same functions and figures.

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
