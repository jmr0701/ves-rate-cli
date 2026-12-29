import math
from datetime import datetime, timezone

import requests


class RateFetchError(Exception):
    """Raised when neither rate source can provide a valid rate."""


FETCH_ERRORS = (
    requests.exceptions.RequestException,
    KeyError,
    ValueError,
    TypeError,
)

API_URLS = {
    "usd": {
        "bcv": "https://ve.dolarapi.com/v1/dolares/oficial",
        "paralelo": "https://ve.dolarapi.com/v1/dolares/paralelo",
    },
    "eur": {
        "bcv": "https://ve.dolarapi.com/v1/euros/oficial",
        "paralelo": "https://ve.dolarapi.com/v1/euros/paralelo",
    },
}

FALLBACK_URLS = {
    "usd": {
        "bcv": "https://chitty400.github.io/chitty-bcv-api/latest.json",
        "paralelo": "https://chitty400.github.io/chitty-bcv-api/p2p_history.json",
    },
    "eur": {
        "bcv": "https://chitty400.github.io/chitty-bcv-api/latest.json",
        "paralelo": "https://chitty400.github.io/chitty-bcv-api/p2p_history.json",
    },
}


def fetch_primary(currency, rate_type):
    """Return the rate from DolarApi for the requested rate type."""
    url = API_URLS[currency][rate_type]

    response = requests.get(url, timeout=10)
    response.raise_for_status()
    data = response.json()
    updated_at = parse_utc_timestamp(data["fechaActualizacion"])
    rate = float(data["promedio"])

    result = build_result(rate, updated_at)
    result["source"] = "DolarApi"
    result["is_fallback"] = False

    return result


def fetch_fallback(currency, rate_type):
    """Fetch and parse the fallback rate for the requested rate type."""
    url = FALLBACK_URLS[currency][rate_type]
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    data = response.json()

    if rate_type == "bcv":
        updated_at = parse_utc_timestamp(data["updated_at"])
        if currency == "usd":
            rate = float(data["tasa_bcv"])
        else:
            rate = float(data["tasas"]["eur"])

    else:
        latest_date = max(data)
        latest_entry = data[latest_date]
        updated_at = datetime.fromisoformat(latest_date).astimezone()
        if currency == "usd":
            rate = float(latest_entry["ves"]["tasa_final_promedio"])
        else:
            rate = float(latest_entry["eur"]["tasa_final_promedio"])

    return build_result(rate, updated_at)


def parse_utc_timestamp(text):
    """Parse an ISO timestamp, assuming UTC if it has no timezone."""
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def build_result(rate, updated_at):
    """Validate a result and on success build the dictionary the rest of the program uses."""
    if not math.isfinite(rate) or rate <= 0:
        raise ValueError(f"invalid rate received: {rate}")
    if updated_at.tzinfo is None:
        raise ValueError("date without a timezone")
    return {"rate": rate, "updated_at": updated_at}
