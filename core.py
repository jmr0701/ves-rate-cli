import sys
from datetime import datetime, timezone

import requests

API_URLS = {
    "bcv": "https://ve.dolarapi.com/v1/dolares/oficial",
    "paralelo": "https://ve.dolarapi.com/v1/dolares/paralelo",
}

FALLBACK_URLS = {
    "bcv": "https://chitty400.github.io/chitty-bcv-api/latest.json",
    "paralelo": "https://chitty400.github.io/chitty-bcv-api/p2p_history.json",
}


def fetch_rate(rate_type):
    """Return the rate from DolarApi, falling back to chitty-bcv-api if it fails."""
    url = API_URLS[rate_type]

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        updated_at = parse_utc_timestamp(data["fechaActualizacion"])
        rate = float(data["promedio"])

        return build_result(rate, updated_at)

    except (
        requests.exceptions.RequestException,
        KeyError,
        ValueError,
        TypeError
        ) as e:
        print(f"Could not fetch the rate: {e}", file=sys.stderr)
        print(file=sys.stderr)
        print("Fetching fallback (chitty-bcv-api):", file=sys.stderr)
        print(file=sys.stderr)

        return fetch_fallback(rate_type)


def fetch_fallback(rate_type):
    """Return the rate from chitty-bcv-api or None on failure."""
    url = FALLBACK_URLS[rate_type]

    if rate_type == "bcv":
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            updated_at = parse_utc_timestamp(data["updated_at"])
            rate = float(data["tasa_bcv"])

            return build_result(rate, updated_at)

        except (
            requests.exceptions.RequestException,
            KeyError,
            ValueError,
            TypeError,
        ) as e:
            print(f"Could not fetch the rate: {e}", file=sys.stderr)
            return None

    else:
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            latest_date = max(data)  # ISO YYYY-MM-DD keys sort chronologically
            latest_entry = data[latest_date]
            updated_at = datetime.fromisoformat(latest_date).astimezone()
            rate = float(latest_entry["ves"]["tasa_final_promedio"])

            result = build_result(rate, updated_at)
            print(
                "WARNING - Using the parallel fallback (chitty-bcv-api). "
                "Its rate may differ from DolarApi's.",
                file=sys.stderr,
            )
            print(file=sys.stderr)

            return result

        except (
            requests.exceptions.RequestException,
            KeyError,
            ValueError,
            TypeError,
        ) as e:
            print(f"Could not fetch the rate: {e}", file=sys.stderr)
            return None


def parse_utc_timestamp(text):
    """Parse an ISO timestamp, assuming UTC if it has no timezone."""
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def build_result(rate, updated_at):
    """Validate a result and on success build the dictionary the rest of the program uses."""
    if rate <= 0:
        raise ValueError(f"invalid rate received: {rate}")
    if updated_at.tzinfo is None:
        raise ValueError("date without a timezone")
    return {"rate": rate, "updated_at": updated_at}
