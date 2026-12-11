# DSCI 510 Project Proposal — Orbital Data Centers Reality Check

October 12, 2026 · Nick [Last name] · [NetID]@usc.edu

## 1. Team members and division of responsibilities

This is a one-person project. **Nick [Last name]** ([NetID]@usc.edu) owns every stage of the pipeline. The work is split into the four roles below so that each has a clear deliverable and the whole stays within a solo-sized scope (see Section 7).

- **Data acquisition** — write and test the `requests`-based client for both APIs: query parameters, pagination, rate-limit handling, a local JSON cache, and exception handling.
- **Data processing** — turn the JSON responses into pandas DataFrames, clean fill values and gaps, convert units, and build the merged site table.
- **Analysis** — pandas aggregations and NumPy computations that answer Q1–Q3; charts with matplotlib.
- **Application and reporting** — a small Streamlit app for the demo, the in-class demo, and the final report.

## 2. Project topic, motivation, and intended application

**Topic: a data-driven reality check of the "orbital data center" thesis.** In a Dwarkesh Podcast episode published on February 5, 2026, Elon Musk argued that AI compute will move to space. His argument rests on three numerical claims: (a) electricity generation outside China is "more or less flat" while chip output grows exponentially; (b) "any given solar panel can do about five times more power in space than on the ground," and without batteries it is "10 times cheaper"; (c) SpaceX will launch about a million tons a year within three to four years, at 100 kW of compute per ton, i.e. 100 GW of orbital compute per year. In the companion post *Notes on Space GPUs*, the host estimated roughly 10 MW of compute per Starship launch, so 100 GW would take about 10,000 launches a year — about one per hour.

Two of these claims can be tested with public data that an intro-Python project can reach through APIs:

1. **The solar claim.** How much more sunlight does a panel in orbit receive than the same panel at real ground sites — both the sunniest deserts and the places where AI data centers are actually built — and how variable is ground solar, which is what forces operators to buy batteries?
2. **The launch claim.** How fast has SpaceX's launch cadence actually grown, and how far is it from the thousands of launches per year the thesis requires?

**Motivation.** This is a rare public technology debate that comes down to a handful of numbers, and neither speaker checked them against data. The problem also has exactly the shape the course asks for: Internet API → JSON → Python structures → cleaning → pandas → NumPy → results. The data is real, large enough to be meaningful (tens of thousands of daily observations), and free to access.

**Intended application: "Space GPU Reality Check."** A small Streamlit app (fallback: a menu-driven command-line program). The user picks a location from a preset list or types any latitude/longitude; the app fetches that site's solar history and reports its *space multiplier* (orbital energy per m² ÷ ground energy per m²), its seasonal and day-to-day variability, and how it compares with the other sites. A second tab shows SpaceX launches per year with a fitted growth trend and two sliders — assumed MW of compute per launch and target GW — so the user can see in what year the required cadence would be reached under different assumptions.

## 3. API / data sources

Two free, keyless, JSON-over-HTTPS APIs. Source 1 is the substantive primary source required for a one-person team (about 40,000 daily observations); Source 2 is a smaller supporting API for the launch question. Both are used together: the solar data sets the energy side of the thesis, the launch data the deployment side.

| | Source 1 — Open-Meteo Historical Weather API (primary) | Source 2 — Launch Library 2, The Space Devs (supporting) |
| --- | --- | --- |
| Documentation | https://open-meteo.com/en/docs/historical-weather-api | https://ll.thespacedevs.com/docs/ and https://thespacedevs.com/llapi |
| Endpoint | `https://archive-api.open-meteo.com/v1/archive` | `https://ll.thespacedevs.com/2.3.0/launches/` |
| Type of data | ERA5 reanalysis (ECMWF / Copernicus), hourly from 1940, ~25 km grid, updated daily with a ~5-day delay. Daily `shortwave_radiation_sum` (MJ/m²) and `sunshine_duration`; hourly `shortwave_radiation` (global horizontal irradiance, W/m²), `direct_normal_irradiance`, `terrestrial_radiation` (top-of-atmosphere), `cloud_cover`, `temperature_2m` | Every orbital launch attempt: `net` (launch date-time), `status` (e.g. "Launch Successful"), `launch_service_provider`, `rocket.configuration` (Falcon 9, Falcon Heavy, Starship), `pad.location`, `mission` |
| Expected volume | 11 sites × 10 years (2015–2024) × 365 days ≈ 40,000 daily rows; optional hourly data (≈ 88,000 rows per site-decade) for 2–3 sites | ≈ 600–700 SpaceX launches 2010–2026, 7–8 pages of 100 (a test query on Oct 12, 2026 returned `count` = 559 for launches since 2024-01-01 alone, including scheduled ones) |
| Authentication / limits | No API key for non-commercial use; fair-use limit under 10,000 calls/day, 5,000/hour, 600/minute; CC BY 4.0 attribution | No API key; 15 unauthenticated requests per hour, so responses are cached locally |
| Access date | October 2026 | October 2026 |

**Sites (11).** Five "best-sun" sites: Mojave Desert, CA (35.0, −116.5); Boulder City, NV (35.9, −114.9); Phoenix, AZ (33.45, −112.07); Midland, TX (32.0, −102.1); Atacama Desert, Chile (−24.5, −69.25). Six real AI data-center locations: Ashburn, VA (39.04, −77.49); Hillsboro, OR (45.52, −122.99); Memphis, TN — xAI Colossus (35.15, −90.05); Abilene, TX — Stargate (32.45, −99.73); Dublin, Ireland (53.35, −6.26); Singapore (1.35, 103.82). Coordinates live in one Python dict so sites can be added or removed.

**Reference constants (not API data).** Solar constant 1,361 W/m² → 32.7 kWh/m²/day for a sun-facing panel in a dawn–dusk sun-synchronous orbit with no eclipse; a typical low-Earth orbit is sunlit about 65% of the time (≈ 21 kWh/m²/day). The podcast figures (5×, 100 kW per ton, 10 MW per launch, 10,000 launches per year) are the hypotheses under test, not inputs.

**Optional extensions (not needed for scope).** NASA POWER daily API (https://power.larc.nasa.gov/docs/services/api/temporal/daily/; all-sky and clear-sky irradiance in kWh/m²/day, no key) as a cross-check of the Open-Meteo values; EIA Open Data API v2 (https://www.eia.gov/opendata/documentation.php; free key) for US annual net electricity generation, to test the "flat electricity" claim.

## 4. How the data will be acquired programmatically

All data is fetched by Python with `requests`; nothing is downloaded by hand. Every raw response is saved as JSON under `data/raw/` so the analysis and the demo can re-run offline and stay inside the rate limits.

**Open-Meteo.** One GET per site through `fetch_solar(site, lat, lon, start, end)`. Parameters: `latitude`, `longitude`, `start_date`, `end_date`, `daily="shortwave_radiation_sum,sunshine_duration"`, `timezone="auto"`. The response's `data["daily"]` is a dict of parallel lists (`time`, `shortwave_radiation_sum`), which maps directly to `pd.DataFrame(data["daily"])`. A loop over the site dict calls the function 11 times with a one-second pause; hourly variables are requested the same way for 2–3 sites.

**Launch Library 2.** `fetch_launches(provider="SpaceX", start="2010-01-01")` pages through results with `lsp__name`, `net__gte`, `ordering="net"`, `limit=100` and `offset`, following the `next` URL until it is `null` and accumulating `results` into one list. The `count` field gives the number of pages up front (7–8), well under the 15-requests-per-hour limit; the client still checks for HTTP 429 and falls back to the cached file.

**Error handling.** `timeout=30`, `response.raise_for_status()`, `try/except requests.RequestException` and `ValueError` (malformed JSON), one retry with a short back-off, and a log of any site that failed so the rest of the pipeline still runs.

```python
import json, time, requests

SOLAR_URL = "https://archive-api.open-meteo.com/v1/archive"
LL2_URL = "https://ll.thespacedevs.com/2.3.0/launches/"

def fetch_solar(site, lat, lon, start="2015-01-01", end="2024-12-31"):
    params = {"latitude": lat, "longitude": lon,
              "start_date": start, "end_date": end,
              "daily": "shortwave_radiation_sum,sunshine_duration",
              "timezone": "auto"}
    try:
        r = requests.get(SOLAR_URL, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        print(f"{site}: request failed: {e}")
        return None
    with open(f"data/raw/solar_{site}.json", "w") as f:
        json.dump(data, f)
    return data

def fetch_launches(provider="SpaceX", start="2010-01-01"):
    url = LL2_URL
    params = {"lsp__name": provider, "net__gte": start,
              "ordering": "net", "limit": 100}
    results = []
    while url:
        r = requests.get(url, params=params, timeout=30)
        r.raise_for_status()
        page = r.json()
        results.extend(page["results"])
        url, params = page["next"], None   # 'next' already carries the query string
        time.sleep(1)
    with open("data/raw/launches.json", "w") as f:
        json.dump(results, f)
    return results
```

## 5. Initial project questions

Three substantive questions, each tied to one claim from the episode, plus one optional stretch question.

1. **Is "5× more power in space" right, and for whom?** For each site, compute the *space multiplier* = 32.7 kWh/m²/day (orbital, no eclipse) ÷ the site's mean daily ground irradiation over 2015–2024, plus the eclipse-adjusted variant (≈ 21 kWh/m²/day). Which sites sit near 5×, which far above it? Is the multiplier driven more by latitude (day length and sun angle, visible in `terrestrial_radiation`) or by weather (the gap between top-of-atmosphere and surface radiation, and `sunshine_duration`)? How do real data-center locations compare with the best deserts?
2. **How much does the "no batteries" advantage matter?** Ground solar varies; orbit does not. For each site: ratio of the best month to the worst month, coefficient of variation of daily energy, the 10th-percentile day as a share of the mean, and the longest run of consecutive "low" days (below 50% of the annual mean) — the quantities that size storage. Rank the sites and compare deserts with data-center hubs.
3. **How far is launch cadence from what the thesis needs?** Count SpaceX launches per year since 2010 by vehicle (Falcon 9, Falcon Heavy, Starship) and the success rate. Fit an exponential trend to the annual counts. At that growth rate, in what year would the cadence reach about 10,000 launches per year (Dwarkesh: 10 MW per launch) or about 6,700 per year (Musk: 150 t × 100 kW/t = 15 MW per launch) for 100 GW a year? What is today's median time between launches, against the "one per hour" the thesis implies?

**Stretch (only if time permits).** Is electricity generation really flat? Compare the compound annual growth rate of US net generation (EIA API) with the growth rates found in Q3.

## 6. Expected use of pandas and NumPy

**pandas** (the main analysis tool):

- *Build DataFrames from JSON.* `pd.DataFrame(data["daily"])` per site with a `site` column, then `pd.concat` into one long table (date, site, MJ/m², sunshine seconds). Launches via `pd.json_normalize(results)` to flatten nested fields such as `status.name`, `rocket.configuration.name`, `pad.location.name`.
- *Clean and transform.* `pd.to_datetime`, `.dt.year` / `.dt.month`; a new column `kwh = mj / 3.6`; `isna().sum()` audit, `dropna` or `interpolate` for short gaps; keep only complete years; filter launches to `status == "Launch Successful"` and to the past (`net <= today`).
- *Merge.* Join the solar table with a hand-built site-metadata DataFrame (site, lat, lon, category = desert or data-center hub) with `merge`, so results can be grouped by category.
- *Group and aggregate.* `groupby(["site", "year"]).mean()`, `groupby(["site", "month"])`, `pivot_table(index="month", columns="site", values="kwh")` for a seasonality heatmap; `resample("ME")` and `rolling(7).min()` on a per-site time index; `groupby(["year", "vehicle"]).size().unstack(fill_value=0)` and `value_counts` for launches.
- *Describe and sort.* `describe()`, `sort_values("multiplier")`, `rank`, and the final summary table (one row per site).

**NumPy** (at least one meaningful computation is required; three are planned):

1. *Vectorized space multiplier and capacity factor.* `ghi = df["kwh"].to_numpy()`; `multiplier = SPACE_KWH / ghi.mean()`; capacity factor per day `cf = ghi / 24` (kWh delivered per kW of panel per 24 h); variability with `np.std(ghi) / np.mean(ghi)` and `np.percentile(ghi, [10, 50, 90])`, applied per site to arrays taken from `groupby`.
2. *Exponential growth fit for launches.* With annual counts `n` and years `t`, fit `a, b = np.polyfit(t, np.log(n), 1)`; the growth factor is `np.exp(a)`; the year the cadence reaches a target is `t* = (np.log(target) - b) / a`. Inter-launch gaps come from `np.diff(np.sort(times))`, giving the median hours between launches.
3. *First-principles check (possible).* Compute daily extraterrestrial irradiation from latitude and day-of-year with vectorized trigonometry (`np.sin`, `np.cos`, `np.arccos`, the FAO-56 formula below) and compare it with Open-Meteo's `terrestrial_radiation` summed per day, as a sanity check on the API and on the orbital baseline.

$$H_0 = \frac{24}{\pi}\, G_{sc}\, d_r \left[\omega_s \sin\varphi \sin\delta + \cos\varphi \cos\delta \sin\omega_s\right]$$

PyTorch is not planned.

## 7. Project scope, application layer, and timeline (one-person team)

**Scope.** One substantive API (Open-Meteo, about 40,000 daily rows) plus one small supporting API (Launch Library 2), three questions, several pandas operations, and two to three NumPy computations — the "focused, complete project" the guidelines describe for one student. The acquisition layer is two functions, the data fits in memory, there is no authentication and no machine learning. If time runs short, the hourly data and Q3's vehicle breakdown are dropped first; Q1 and Q2 alone already satisfy the pandas and NumPy requirements.

**Application layer.** `app.py`, a Streamlit app with two tabs. *Sun:* choose a preset site or enter a latitude/longitude, fetch (from cache when available), and show the monthly irradiation chart, the space multiplier, the variability statistics, and the site's rank among the 11. *Rockets:* launches per year with the fitted trend, and sliders for MW per launch (5–20) and target GW (10–1,000) that update the projected year. Every number on screen comes from the processed DataFrames. Fallback: `main.py`, a menu-driven command-line program calling the same functions.

**Risks and mitigations.** Rate limits → local JSON cache and pauses between calls. ERA5 reanalysis is a model product, not a pyranometer reading → optional NASA POWER cross-check for two sites. The orbital baseline depends on the orbit → both the no-eclipse and the 65%-sunlit cases are reported. Scope creep → Q4 is explicitly optional.

**Timeline.**

| Dates | Milestone |
| --- | --- |
| Oct 13–19 | Finalize site list; implement and test `fetch_solar` and `fetch_launches` with caching and error handling; raw JSON saved |
| Oct 20–Nov 2 | Build and clean the DataFrames; answer Q1 and Q2; first charts |
| Nov 3–16 | Answer Q3; NumPy fits; final visualizations |
| Nov 17–23 | Streamlit app; rehearse the demo (demo dates Nov 24, Dec 1, Dec 3) |
| Nov 24–Dec 10 | Final report, due Dec 10 |

## 8. References

- Dwarkesh Podcast, "Elon Musk" episode transcript, published February 5, 2026 (orbital data centers, 0:00–0:36). https://www.dwarkesh.com/p/elon-musk
- Dwarkesh Patel, *Notes on Space GPUs* — the 85 W/kg, 10 MW-per-launch and 10,000-launch estimates. https://www.dwarkesh.com/p/notes-on-space-gpus
- Open-Meteo, Historical Weather API documentation (https://open-meteo.com/en/docs/historical-weather-api) and terms of use (https://open-meteo.com/en/terms). Zippenfenig, P. (2023). *Open-Meteo.com Weather API*. Zenodo, doi:10.5281/zenodo.7970649. Hersbach, H. et al. (2023). *ERA5 hourly data on single levels from 1940 to present*, Copernicus Climate Change Service.
- The Space Devs, Launch Library 2 API documentation (https://ll.thespacedevs.com/docs/) and API overview (https://thespacedevs.com/llapi).
- NASA POWER, Daily API documentation (https://power.larc.nasa.gov/docs/services/api/temporal/daily/) (optional source).
- U.S. Energy Information Administration, Open Data API v2 documentation (https://www.eia.gov/opendata/documentation.php) (optional source).
- Kopp, G. & Lean, J. L. (2011). A new, lower value of total solar irradiance: evidence and climate significance. *Geophysical Research Letters*, 38, L01706 (solar constant 1,361 W/m²).
- Allen, R. G. et al. (1998). *FAO Irrigation and Drainage Paper 56*, Chapter 3 (extraterrestrial radiation formula).
- DSCI 510, *Course Project Guidelines — Fall 2026*.
