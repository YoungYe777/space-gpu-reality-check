# Demo script — Space GPU Reality Check (10-minute slot)

**7 minutes of talk + 3 minutes reserved for questions.**

Numbers below are from the notebook run on 2026-11-24. If you re-fetch the data, read the
numbers off the screen instead of from this page.

## Phase II demo requirements (instructor's list)

1. Demonstrate programmatic API data acquisition.
2. Show data processing and pandas DataFrame use.
3. Show meaningful pandas analysis.
4. Demonstrate at least one meaningful NumPy computation.
5. Demonstrate important project questions and results.
6. Show visualizations and/or your simple user interface/application.

PyTorch is not used.

Be prepared to answer questions about the entire project.

## Before you share your screen

1. Open `notebooks/demo.ipynb` in VS Code, select the `.venv` kernel, and choose **Run All** once.
2. Check that cell 1 printed `status code : 200` and cell 2 printed `launch data source : https://ll.thespacedevs.com/...`.
3. Check that the dropdown in cell 7 switches sites.
4. Open `src/api.py` (scrolled to `get_json()`), `src/clean.py` and `src/analysis.py` in tabs next to the notebook.
5. Increase the VS Code font two steps (`Cmd` + `=` twice).
6. Close notifications and all other windows.
7. Share the VS Code window only, not the whole screen.
8. Keep this script on a phone, not on the shared screen.
9. During the demo, run only cell 1 live. Everything else is already executed; just scroll to it.
10. If the Wi-Fi drops, cell 1 prints "Live call failed, the demo continues from the cache" and everything else is still on screen.

**Cut order if time runs short:** drop the `src/clean.py` detour first, then the
`src/analysis.py` detour. Never cut the live API call, Q1 or Q3.

## Talk track (7:00)

| Time | Block | Shows | Item |
| --- | --- | --- | --- |
| 0:00–0:40 | Claims and data sources | title cell | 5 |
| 0:40–1:30 | Live API call | cell 1 | 1 |
| 1:30–2:15 | `get_json()` and the cache | `src/api.py`, cell 2 | 1 |
| 2:15–3:10 | DataFrames and audit | cell 3, `src/clean.py` | 2, 3 |
| 3:10–4:20 | Q1: the 5× claim | cell 4, `src/analysis.py` | 4, 5 |
| 4:20–5:00 | Q2: seasonality | cell 5 | 3, 5 |
| 5:00–6:10 | Q3: launch cadence | cell 6, `q3_fit()` | 4, 5 |
| 6:10–6:40 | Dropdown | cell 7 | 6 |
| 6:40–7:00 | Limitations, next steps, close | cell 8 | 5 |

### 0:00–0:40 — Claims and data sources

*Satisfies item 5: Demonstrate important project questions and results.*

Show: the title cell with the three claims and the data-source table.

> "In a February 2026 podcast, Elon Musk argued that AI data centers will move to orbit. The
> argument rests on numbers nobody checked. I test three of them with public data. One: a
> solar panel makes five times more power in space. Two: space needs no batteries because
> sunlight there never changes. Three: 100 gigawatts a year means about 10,000 Starship
> launches a year. I use two APIs: Open-Meteo for ten years of daily solar radiation at 11
> sites, and Launch Library 2 for every SpaceX launch since 2010."

### 0:40–1:30 — Live API call (cell 1)

*Satisfies item 1: Demonstrate programmatic API data acquisition.*

Run cell 1 live. This is the only cell you run during the demo.

> "This is a live request to the Open-Meteo Historical Weather API for the Mojave Desert.
> Status code 200. The JSON has a `daily` block with three parallel lists: dates, solar
> radiation in megajoules per square metre, and sunshine duration in seconds. One request
> returns 3,653 days, ten years. I make the same request for 11 sites. The second API is
> Launch Library 2: 743 launches in 8 pages."

### 1:30–2:15 — `get_json()` and the cache (`src/api.py`)

*Satisfies item 1: Demonstrate programmatic API data acquisition.*

Switch to `src/api.py`, show `get_json()`, then `fetch_launches()`. Then scroll to cell 2.

> "Every request goes through this one function. It has a 30-second timeout, it raises on
> HTTP error codes, and it catches network errors and malformed JSON, so a failed site
> returns None instead of crashing the pipeline. Launch Library allows only 15 requests per
> hour, so every response is saved as JSON in `data/raw`. The function checks for that file
> first. That is why cell 2 loads 11 sites and 743 launches instantly, with no requests."

Point at "loaded from cache" and the source line in cell 2.

### 2:15–3:10 — DataFrames and audit (cell 3, then `src/clean.py`)

*Satisfies item 2: Show data processing and pandas DataFrame use.*
*Satisfies item 3: Show meaningful pandas analysis.*

Scroll to cell 3.

> "Eleven JSON responses become one long DataFrame: 40,183 rows, one per site per day. This
> audit table counts missing values per site before I drop anything. Here there are zero,
> and all ten years are complete. For launches, `json_normalize` flattens the nested JSON,
> and I keep only past launches that were real attempts: 731 successes, 8 failures, 4
> partial failures."

Detour, 15 seconds, `src/clean.py` → `solar_frame()`. Point at three lines:

- `df["kwh"] = df["mj"] / MJ_PER_KWH` — megajoules to kilowatt-hours.
- `df = df.merge(site_table(), on="site", how="left")` — adds category, latitude, longitude.
- `complete = days_with_data == days_in_year` — the complete-year filter.

> "Three lines do the processing: the unit conversion, the merge with the site metadata, and
> the filter that keeps only years where every day has a value."

### 3:10–4:20 — Q1, the 5× claim (cell 4, then `src/analysis.py`)

*Satisfies item 4: Demonstrate at least one meaningful NumPy computation.*
*Satisfies item 5: Demonstrate important project questions and results.*

Scroll to cell 4.

> "The space multiplier is orbital energy, 32.66 kilowatt-hours per square metre per day,
> divided by the site's mean. The dashed line is the claimed five times. The Atacama Desert
> is the only site below five, at 4.5. US deserts are about 5.6 to 6. Real data-center
> locations are 6.3 to 11.3: Ashburn, Virginia is 8, Dublin is 11. So five times is roughly
> right for the best deserts, and too low for where data centers are actually built. The
> black diamonds are a typical low orbit that is in sunlight 65% of the time: then every
> desert site drops below four."

Detour, 20 seconds, `src/analysis.py` → `q1_table()`. Point at:

- `kwh = group["kwh"].to_numpy()` — one NumPy array of daily values per site.
- `np.mean(kwh)` — the mean used in the multiplier.
- `np.std(kwh) / mean_kwh` — the coefficient of variation (standard deviation ÷ mean).
- `np.percentile(kwh, 10)` — the 10th-percentile day.

> "For each site I take the daily values as a NumPy array. NumPy computes the mean, the
> standard deviation divided by the mean, and the 10th percentile, which is a bad day."

### 4:20–5:00 — Q2, seasonality (cell 5)

*Satisfies item 3: Show meaningful pandas analysis.*
*Satisfies item 5: Demonstrate important project questions and results.*

Scroll to cell 5.

> "The per-site numbers come from a `groupby`, and this heatmap comes from a `pivot_table`,
> months by sites. Darker means more energy. Dublin gets ten times more in its best month
> than in its worst, Hillsboro seven times, the US deserts between two and three, Singapore
> only 1.3. In orbit the ratio is one. And a bad day in Dublin or Hillsboro gives only about
> 20% of the mean. That is the gap storage must cover. So the no-batteries advantage is
> real, and it is largest exactly where the data centers are."

### 5:00–6:10 — Q3, launch cadence (cell 6, then `q3_fit()`)

*Satisfies item 4: Demonstrate at least one meaningful NumPy computation.*
*Satisfies item 5: Demonstrate important project questions and results.*

Scroll to cell 6. Then show this line in `src/analysis.py` → `q3_fit()`:

```python
a, b = np.polyfit(years, np.log(counts), 1)
```

> "Launches per year on a log axis. Exponential growth is a straight line on a log axis, so
> I fit a line to the log of the counts with `np.polyfit`. The slope means launches grow 37%
> a year and double every 2.2 years. R squared is 0.97. SpaceX flew 170 launches in 2025.
> If the trend simply continued, it would reach 10,000 a year around 2038, not in three or
> four years.
>
> The hollow point is 2026. It is not in the fit because the year is not finished: 129
> launches by November 22. That is below the 2025 total of 170 and well below the roughly
> 216 the trend line predicts for 2026. It is on pace for the first year-over-year drop
> since 2019.
>
> With `np.diff` on the sorted launch times, the median gap in 2026 is 59 hours. The thesis
> needs one launch every 0.9 hours."

### 6:10–6:40 — Dropdown (cell 7)

*Satisfies item 6: Show visualizations and/or your simple user interface/application.*

Pick "Dublin, IE", then "Atacama Desert, CL".

> "This dropdown is a small interactive view. Dublin: strong summer, almost nothing in
> winter, multiplier 11. Atacama: the pattern flips because it is in the southern
> hemisphere, and the multiplier is 4.5. Every number here comes from the same DataFrames."

### 6:40–7:00 — Limitations, next steps, close (cell 8)

*Satisfies item 5: Demonstrate important project questions and results.*

Scroll to cell 8.

> "Limitations: ERA5 is a reanalysis, not a sensor; I assume flat panels; and an exponential
> fit is an extrapolation, not a forecast. For the final report I will add a Streamlit app,
> a NASA POWER cross-check, and tests.
>
> The 5× claim holds for the best deserts and understates the gap elsewhere, but it falls to
> 3–4× under an eclipsing orbit; and the launch cadence would need to keep growing 37% a
> year until 2038, which the latest year does not support. Thank you."

## Where to click if asked

| Question topic | File and function |
| --- | --- |
| Acquisition | `src/api.py` → `get_json()` / `fetch_launches()` |
| Cleaning | `src/clean.py` → `solar_frame()` / `launch_frame()` |
| NumPy | `src/analysis.py` → `q1_table()` / `q3_fit()` |
| pandas | `src/clean.py` and `src/analysis.py` → `q2_seasonality()` |
| UI | notebook cell 7 → `show_site()` |

## Likely questions and short answers (3:00)

1. **Why 32.66?**
   The solar constant is 1361 W/m² above the atmosphere. A panel that always faces the sun
   and is never in shadow collects 1361 × 24 / 1000 = 32.66 kWh/m²/day. It is computed in
   `analysis.py`, not typed in. That is the best case (a dawn–dusk sun-synchronous orbit).

2. **Why ERA5 / Open-Meteo and not measured data?**
   I need the same variable, in the same units, for 11 sites on four continents over ten
   years. Open-Meteo gives that from ERA5 in one request per site, with no key and no gaps.
   Ground stations do not exist at all of these places. The cost is that ERA5 is a model
   product on a ~25 km grid, which is why a NASA POWER cross-check is planned.

3. **How are missing values handled?**
   JSON `null` becomes NaN when the DataFrame is built. The audit table counts NaN per site
   before anything is removed. Then I keep only site-years where every day has a value, so
   a year with a missing season cannot bias the mean. In this dataset the audit shows 0
   missing values in 40,183 rows, so nothing was dropped.

4. **Why a log-linear fit?**
   Launch counts grow by a percentage each year, not by a fixed number. That is exponential
   growth, and the log of an exponential is a straight line, so a degree-1 `np.polyfit` on
   `log(counts)` is enough. The slope has a direct meaning: exp(slope) is the yearly growth
   factor. R² on the log scale is 0.97.

5. **Why `params=None` after page 1?**
   The `next` URL returned by Launch Library already contains the whole query string
   (provider, dates, limit, offset). If I passed `params` again, `requests` would append the
   same parameters a second time. So page 1 uses the dict, and later pages use the `next` URL only.

6. **How does the cache work?**
   Each raw response is written to `data/raw/` as JSON, one file per site plus
   `launches.json`. Each fetch function first checks whether its file exists and loads it if
   so. Deleting a file forces a fresh download. The launch file also stores the source URL
   and the fetch date.

7. **How does the multiplier change under the 65% orbit assumption?**
   Every multiplier is multiplied by 0.65. The range goes from 4.5–11.3 down to 2.9–7.4.
   All five desert sites fall below 4, and only Ashburn, Hillsboro and Dublin stay above 5.
   So the claim depends strongly on which orbit is assumed.

8. **Why is 2026 not in the fit?**
   The year is not finished (data ends 2026-11-22), so its count of 129 is too low and
   would pull the line down. It is drawn as a hollow point. Years with zero launches (2011)
   are also absent because log(0) is undefined.

9. **What would change the conclusion?**
   For Q1: tilted or sun-tracking panels collect more than the flat panel I assume, so
   ground multipliers would be lower; a different orbit changes the top number. For Q3: a
   different fit window gives a different growth rate, and Starship carries far more per
   launch than Falcon 9, so launch count is not the same as mass to orbit.

10. **What is still missing compared with the proposal?**
    The Streamlit app with a free latitude/longitude query and the launch sliders; the
    hourly data and the orbit → top-of-atmosphere → surface decomposition; the low-sun
    streak and worst-week statistics for Q2; the per-vehicle breakdown and the
    linear-vs-exponential comparison for Q3; the NASA POWER cross-check; tests and the
    written report.

11. **Why these 11 sites?**
    Five best-sun deserts and six real AI data-center locations. So the comparison is where
    panels would go versus where compute actually is.

12. **Why 2015–2024?**
    Ten complete calendar years: long enough to average out weather, recent enough to be
    current. The range was fixed in the approved proposal. 2025 is also complete in the
    archive now and could be added by changing one constant.

13. **What is `sunshine_duration` for?**
    It is fetched in the same request for the final report's weather-versus-geometry
    decomposition. It is converted to hours in the DataFrame, but it is not used in any of
    today's numbers.

14. **Why both 10,000 and 6,667?**
    Two assumptions for MW per launch: the host's 10 MW, and Musk's 150 t × 100 kW/t = 15 MW.
    100 GW divided by each gives the two targets. Showing both makes the answer robust to
    that assumption: the trend reaches them only about one year apart.

15. **How do you know the API data is right?**
    Three checks. The capacity factor the data gives for US deserts, 23–24%, matches the
    ~25% figure used in the host's own blog. The seasonal pattern flips for the
    southern-hemisphere site: Atacama peaks in December. And one known value was checked against the
    fetched data: Mojave on 2024-06-20 is 30.16 MJ/m². A NASA POWER cross-check is planned.

16. **What was the hardest part?**
    Pagination under a 15-requests-per-hour limit, which is why the cache exists, and unit
    conversion: MJ/m² to kWh/m².

17. **What would you do differently?**
    Fetch hourly data from the start so the decomposition is possible, and write the tests
    before the analysis.
