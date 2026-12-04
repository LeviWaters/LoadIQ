"""
INTEGRATION - diesel_api.py

Gets the latest weekly retail diesel price from the U.S. Energy Information
Administration (EIA) Open Data API: https://www.eia.gov/opendata/

Only the Flask server calls this API. The browser never sees the API key.
If the API is down, slow, or no key is set, we fall back to a default price
so the app keeps working.
"""
import os
import time

import requests

EIA_URL = "https://api.eia.gov/v2/petroleum/pri/gnd/data/"

# EIA region codes -> names shown in the app.
REGIONS = {
    "NUS": "U.S. Average",
    "R10": "East Coast",
    "R20": "Midwest",
    "R30": "Gulf Coast",
    "R40": "Rocky Mountain",
    "R50": "West Coast",
}

# Simple in-memory cache so we do not call EIA on every page load.
# EIA only publishes new diesel prices once a week (Mondays).
CACHE_SECONDS = 60 * 60         # keep a good answer for 1 hour
FAILURE_CACHE_SECONDS = 60 * 5  # retry a failed call after 5 minutes
_cache = {}


def get_diesel_price(region="NUS"):
    """
    Return a dict like:
        {"price": 3.712, "period": "2026-11-30", "region": "NUS",
         "region_name": "U.S. Average", "live": True, "source": "EIA weekly retail"}
    """
    if region not in REGIONS:
        region = "NUS"

    cached = _cache.get(region)
    if cached and time.time() < cached["expires"]:
        return cached["data"]

    try:
        data = _fetch_from_eia(region)
        expires = time.time() + CACHE_SECONDS
    except Exception as error:  # network error, bad key, unexpected data...
        print(f"[LoadIQ] EIA diesel price unavailable ({region}): {safe_error_message(error)}")
        data = _fallback_price(region)
        expires = time.time() + FAILURE_CACHE_SECONDS

    _cache[region] = {"data": data, "expires": expires}
    return data


def _fetch_from_eia(region):
    api_key = os.environ.get("EIA_API_KEY")
    if not api_key:
        raise RuntimeError("EIA_API_KEY is not set in the environment")

    # Series id pattern for retail No. 2 diesel, dollars per gallon.
    series_id = f"EMD_EPD2D_PTE_{region}_DPG"
    params = {
        "api_key": api_key,
        "frequency": "weekly",
        "data[0]": "value",
        "facets[series][]": series_id,
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "length": 1,  # we only need the newest week
    }
    response = requests.get(EIA_URL, params=params, timeout=6)
    response.raise_for_status()  # turns 4xx/5xx responses into an error

    rows = response.json()["response"]["data"]
    if not rows:
        raise ValueError(f"EIA returned no data for {series_id}")

    newest = rows[0]
    price = float(newest["value"])
    if price <= 0:
        raise ValueError("EIA returned a price that is not positive")
    return {
        "price": round(price, 3),
        "period": newest["period"],
        "region": region,
        "region_name": REGIONS[region],
        "live": True,
        "source": "EIA weekly retail",
    }


def safe_error_message(error):
    """
    Describe an error WITHOUT printing its full text.

    Errors from the requests library include the full request URL, and our URL
    contains ?api_key=... . Printing the error directly could leak the key into
    the terminal or a log file. For those errors we only print the error type
    and the HTTP status code, for example "HTTPError (status 403)".
    Errors we raise ourselves (like "EIA_API_KEY is not set") never contain
    the key, so their message is safe to show.
    """
    name = type(error).__name__
    if isinstance(error, requests.RequestException):
        response = getattr(error, "response", None)
        if response is not None:
            return f"{name} (status {response.status_code})"
        return name
    return f"{name}: {error}"


def _fallback_price(region):
    """Used when EIA cannot be reached. The default is set in .env."""
    try:
        price = float(os.environ.get("DEFAULT_DIESEL_PRICE", "5.50"))
    except ValueError:
        price = 5.50
    return {
        "price": price,
        "period": None,
        "region": region,
        "region_name": REGIONS[region],
        "live": False,
        "source": "Default price (EIA unavailable)",
    }
