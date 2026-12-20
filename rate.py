import argparse
import locale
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

RATE_LABELS = {
    "bcv": "Official BCV rate",
    "paralelo": "Parallel rate",
}

MAX_RESULT_DECIMALS = 8

RATE_STALE_AFTER_DAYS = 7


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


def build_result(rate, updated_at):
    """Validate a result and on success build the dictionary the rest of the program uses."""
    if rate <= 0:
        raise ValueError(f"invalid rate received: {rate}")
    if updated_at.tzinfo is None:
        raise ValueError("date without a timezone")
    return {"rate": rate, "updated_at": updated_at}


def parse_utc_timestamp(text):
    """Parse an ISO timestamp, assuming UTC if it has no timezone."""
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def parse_args():
    parser = argparse.ArgumentParser(
        description="Show the USD to VES exchange rate (official BCV or parallel) and convert USD amounts to VES and vice versa."
    )
    parser.add_argument(
        "amounts",
        nargs="*",
        type=float,
        default=[1.0],
        help="amount in USD or VES to convert (default: 1)",
    )
    parser.add_argument(
        "--paralelo",
        "--parallel",
        "-p",
        action="store_true",
        help="enable use of the parallel rate instead of the official BCV rate.",
    )
    parser.add_argument(
        "--ves",
        action="store_true",
        help="treat the amounts as VES and convert them to USD.",
    )
    return parser.parse_args()


def fmt(value, decimals=2):
    """Format a number using the current locale (e.g. 88.622,71)."""
    while value != 0 and round(value, decimals) == 0 and decimals < MAX_RESULT_DECIMALS:
        decimals += 1
    return locale.format_string(f"%.{decimals}f", value, grouping=True)


def main():
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        print(
            "Could not load your system locale, using the default format.",
            file=sys.stderr,
        )

    args = parse_args()

    rate_type = "paralelo" if args.paralelo else "bcv"

    result = fetch_rate(rate_type)
    if not result:
        sys.exit(1)

    rate = result["rate"]
    updated_at = result["updated_at"].astimezone()
    updated_date = updated_at.strftime("%x")
    days_old = (datetime.now().astimezone().date() - updated_at.date()).days

    print(
        f"{RATE_LABELS[rate_type]}: {fmt(rate)} Bs per USD (updated on {updated_date})"
    )
    if days_old >= RATE_STALE_AFTER_DAYS:
        print(f"WARNING - Current rate has not been updated in {days_old} days.")
    print()

    for amount in args.amounts:
        if args.ves:
            print(f"{fmt(amount)} Bs = {fmt(amount / rate)} USD")
        else:
            print(f"{fmt(amount)} USD = {fmt(amount * rate)} Bs")


if __name__ == "__main__":
    main()
