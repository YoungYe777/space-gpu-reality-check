"""Data acquisition for the Space GPU Reality Check project.

Two Internet APIs are called with `requests`:
  1. Open-Meteo Historical Weather API (daily solar radiation, ERA5 reanalysis)
     docs: https://open-meteo.com/en/docs/historical-weather-api
  2. Launch Library 2 by The Space Devs (SpaceX launches)
     docs: https://ll.thespacedevs.com/docs/

Every raw response is saved as JSON in data/raw/ and reused on the next run,
so the analysis works offline and stays inside the API rate limits.

Run `python -m src.api` once to download everything.
"""

import json
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import requests

# ---------------------------------------------------------------- fixed inputs
SITES = {
    # name: (lat, lon, category)
    "Mojave Desert, CA":   (35.00, -116.50, "desert"),
    "Boulder City, NV":    (35.90, -114.90, "desert"),
    "Phoenix, AZ":         (33.45, -112.07, "desert"),
    "Midland, TX":         (32.00, -102.10, "desert"),
    "Atacama Desert, CL":  (-24.50, -69.25, "desert"),
    "Ashburn, VA":         (39.04, -77.49, "data_center"),
    "Hillsboro, OR":       (45.52, -122.99, "data_center"),
    "Memphis, TN":         (35.15, -90.05, "data_center"),   # xAI Colossus
    "Abilene, TX":         (32.45, -99.73, "data_center"),   # Stargate
    "Dublin, IE":          (53.35, -6.26, "data_center"),
    "Singapore, SG":       (1.35, 103.82, "data_center"),
}
START, END = "2015-01-01", "2024-12-31"
LAUNCH_START = "2010-01-01"

SOLAR_URL = "https://archive-api.open-meteo.com/v1/archive"
LL2_URL = "https://ll.thespacedevs.com/2.3.0/launches/"
LL2_DEV_URL = "https://lldev.thespacedevs.com/2.3.0/launches/"   # stale mirror, fallback only

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
LAUNCH_CACHE = RAW_DIR / "launches.json"
TIMEOUT = 30          # seconds before a request gives up
PAUSE_SECONDS = 1     # polite pause between two API calls


@dataclass
class Site:
    """One location: its name, coordinates and category.

    The SITES dict above stays the single list of fixed inputs. This small class
    only gives the four values names, so code can say `site.lat` instead of
    remembering which position of a tuple holds the latitude. The category is
    "desert", "data_center" or, in the app, "custom".
    """
    name: str
    lat: float
    lon: float
    category: str


def site_list():
    """Return the fixed sites as a list of Site objects, in the order of the SITES dict."""
    return [Site(name, lat, lon, category) for name, (lat, lon, category) in SITES.items()]


# ---------------------------------------------------------------- small helpers
def site_slug(site):
    """Turn a site name into a safe file-name part: "Mojave Desert, CA" -> "mojave_desert_ca"."""
    return site.lower().replace(",", "").replace(" ", "_")


def solar_cache_path(site):
    """Return the cache file for one site, e.g. data/raw/solar_mojave_desert_ca.json.

    The site name is turned into a safe file name (lower case, no commas or spaces)
    so every site has exactly one predictable cache file.
    """
    return RAW_DIR / f"solar_{site_slug(site)}.json"


def load_json(path):
    """Read one cached JSON file and return the Python object stored in it."""
    with open(path) as f:
        return json.load(f)


def save_json(path, data):
    """Write a Python object to a JSON file, creating data/raw/ if it does not exist."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f)


def get_json(url, params=None):
    """Send one GET request and return (data, status_code).

    All the things that can go wrong with a web request are handled here in one
    place: timeouts and connection errors (RequestException), HTTP error codes
    (raise_for_status) and a body that is not valid JSON (ValueError). On any
    failure `data` is None, so callers only have to check for None.
    """
    status = None
    try:
        response = requests.get(url, params=params, timeout=TIMEOUT)
        status = response.status_code
        response.raise_for_status()
        return response.json(), status
    except (requests.RequestException, ValueError) as error:
        print(f"  request failed (status {status}): {error}")
        return None, status


def coordinate_error(lat, lon):
    """Return a message if the coordinates are outside the valid ranges, otherwise None.

    The app lets the user type any location, so the input is checked before a
    request is sent: latitude must be between -90 and 90, longitude between
    -180 and 180.
    """
    if not -90 <= lat <= 90:
        return f"Latitude must be between -90 and 90 (got {lat})."
    if not -180 <= lon <= 180:
        return f"Longitude must be between -180 and 180 (got {lon})."
    return None


# ---------------------------------------------------------------- Open-Meteo
def solar_params(lat, lon, start=START, end=END):
    """Build the query parameters for one Open-Meteo daily solar request.

    Kept as its own function so the notebook's live demo call and fetch_solar()
    send exactly the same request.
    """
    return {
        "latitude": lat,
        "longitude": lon,
        "start_date": start,
        "end_date": end,
        "daily": "shortwave_radiation_sum,sunshine_duration",
        "timezone": "auto",
    }


def fetch_solar(site, lat, lon, start=START, end=END, use_cache=True):
    """Return the raw Open-Meteo JSON for one site, from the cache if possible.

    One call covers the whole date range. If the cache file exists it is reused
    and no request is sent; otherwise the API is called, the response is saved,
    and we pause one second to be polite. Returns None if the request failed.
    """
    path = solar_cache_path(site)
    if use_cache and path.exists():
        print(f"{site}: loaded from cache")
        return load_json(path)

    data, status = get_json(SOLAR_URL, solar_params(lat, lon, start, end))
    time.sleep(PAUSE_SECONDS)
    if data is None or "daily" not in data:
        print(f"{site}: FAILED, no data")
        return None
    save_json(path, data)
    print(f"{site}: fetched {len(data['daily']['time'])} days (status {status})")
    return data


def fetch_all_solar(use_cache=True):
    """Fetch every site in SITES and return a dict {site name: raw JSON}.

    A site whose request failed is left out (and reported), so one bad site does
    not stop the rest of the pipeline.
    """
    raw = {}
    for site, (lat, lon, category) in SITES.items():
        data = fetch_solar(site, lat, lon, use_cache=use_cache)
        if data is not None:
            raw[site] = data
    missing = [site for site in SITES if site not in raw]
    if missing:
        print(f"WARNING: no solar data for {missing}")
    return raw


def cloud_cache_path(site):
    """Return the cache file for one site's daily cloud cover, e.g. data/raw/cloud_dublin_ie.json."""
    return RAW_DIR / f"cloud_{site_slug(site)}.json"


def fetch_cloud_cover(site, lat, lon, start=START, end=END, use_cache=True):
    """Return daily mean cloud cover (%) for one site as {source, fetched, params, data}.

    Same endpoint and same pattern as fetch_solar(); only the daily variable is
    different. Cloud cover is an optional extra input of the PyTorch model, so a
    failed request returns None and the model simply runs without that feature.
    """
    path = cloud_cache_path(site)
    if use_cache and path.exists():
        return load_json(path)

    params = solar_params(lat, lon, start, end)
    params["daily"] = "cloud_cover_mean"
    data, status = get_json(SOLAR_URL, params)
    time.sleep(PAUSE_SECONDS)
    if data is None or "cloud_cover_mean" not in data.get("daily", {}):
        print(f"{site}: cloud cover FAILED (status {status})")
        return None
    cached = {"source": SOLAR_URL, "fetched": date.today().isoformat(), "params": params, "data": data}
    save_json(path, cached)
    print(f"{site}: cloud cover fetched {len(data['daily']['time'])} days (status {status})")
    return cached


# ---------------------------------------------------------------- Launch Library 2
def iter_launch_pages(url, params):
    """Generator: yield (page, status_code) for one Launch Library page at a time.

    Each page holds up to 100 launches plus a `next` URL. That `next` URL already
    contains the full query string, so after page 1 we pass params=None (otherwise
    the parameters would be sent twice). A generator fits here because the number
    of pages is not known in advance: the caller just loops until the pages run
    out. If a request fails, (None, status) is yielded once and the generator stops.
    """
    while url:
        page, status = get_json(url, params)
        yield page, status
        if page is None:
            return
        url, params = page["next"], None
        time.sleep(PAUSE_SECONDS)


def get_launch_pages(url, params):
    """Collect every page from iter_launch_pages() and return (results, last_status_code).

    The launches of all pages are joined into one list. If any page fails,
    results is None, so the caller can fall back to another source.
    """
    results = []
    status = None
    for page_number, (page, status) in enumerate(iter_launch_pages(url, params), start=1):
        if page is None:
            return None, status
        results.extend(page["results"])
        print(f"  page {page_number}: {len(results)} of {page['count']} launches")
    return results, status


def fetch_launches(use_cache=True):
    """Return SpaceX launches as a dict {source, fetched, params, results}.

    Launch Library allows only 15 requests per hour without a key, so the cache
    check comes first and the network is used at most once. If the real endpoint
    fails (for example HTTP 429 = rate limited) we fall back to the development
    mirror, which has stale data, and print a warning. The `source` field records
    which endpoint the data came from, so the notebook can show it.
    """
    if use_cache and LAUNCH_CACHE.exists():
        cached = load_json(LAUNCH_CACHE)
        print(f"launches: loaded {len(cached['results'])} from cache ({cached['source']})")
        return cached

    params = {
        "lsp__name": "SpaceX",
        "net__gte": LAUNCH_START,
        "net__lte": date.today().isoformat(),
        "ordering": "net",
        "limit": 100,
    }
    print(f"launches: fetching from {LL2_URL}")
    source = LL2_URL
    results, status = get_launch_pages(LL2_URL, params)

    if results is None:
        reason = "rate limited (HTTP 429)" if status == 429 else f"failed (status {status})"
        print(f"WARNING: real endpoint {reason}. Falling back to the DEV mirror.")
        print("WARNING: dev mirror data is STALE. Do not use it for final numbers.")
        source = LL2_DEV_URL
        results, status = get_launch_pages(LL2_DEV_URL, params)

    if results is None:
        print("launches: FAILED on both endpoints, nothing saved")
        return None

    data = {
        "source": source,
        "fetched": date.today().isoformat(),
        "params": params,
        "results": results,
    }
    save_json(LAUNCH_CACHE, data)
    print(f"launches: saved {len(results)} launches from {source}")
    return data


# ---------------------------------------------------------------- command line
def main():
    """Download (or load from cache) all solar sites and the launch list, then report."""
    print("== Open-Meteo solar data ==")
    solar = fetch_all_solar()
    print(f"solar sites ready: {len(solar)} of {len(SITES)}")

    print("== Launch Library 2 ==")
    launches = fetch_launches()
    if launches is None:
        print("launches ready: NO")
    else:
        print(f"launches ready: {len(launches['results'])} from {launches['source']}")


if __name__ == "__main__":
    main()
