import argparse
import locale
import sys
from datetime import datetime, timezone

import requests

API_URLS = {
    "bcv": "https://ve.dolarapi.com/v1/dolares/oficial",
    "paralelo": "https://ve.dolarapi.com/v1/dolares/paralelo",
}

RATE_LABELS = {
    "bcv": "Official BCV rate",
    "paralelo": "Parallel rate",
}

RATE_STALE_AFTER_DAYS = 7


def fetch_rate(rate_type):
    """Return {"rate": float, "updated_at": datetime} or None on failure."""
    url = API_URLS[rate_type]

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        updated_at = datetime.fromisoformat(
            data["fechaActualizacion"].replace("Z", "+00:00")
        )
        rate = float(data["promedio"])

        if rate <= 0:
            raise ValueError(f"invalid rate received: {rate}")
        if updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=timezone.utc)
        return {"rate": rate, "updated_at": updated_at}

    except (requests.exceptions.RequestException, KeyError, ValueError) as e:
        print(f"Could not fetch the rate: {e}", file=sys.stderr)
        return None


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
        "--paralelo", "-parallel", "-p",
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
    if value != 0 and round(value, decimals) == 0:
        decimals += 1
    return locale.format_string(f"%.{decimals}f", value, grouping=True)


def main():
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        print("Could not load your system locale, using the default format.", file=sys.stderr)

    args = parse_args()

    rate_type = "paralelo" if args.paralelo else "bcv"

    result = fetch_rate(rate_type)
    if not result:
        sys.exit(1)

    rate = result["rate"]
    updated_at = result["updated_at"].astimezone()
    updated_date = updated_at.strftime("%x")
    days_old = (datetime.now().astimezone().date() - updated_at.date()).days

    print(f"{RATE_LABELS[rate_type]}: {fmt(rate)} Bs per USD (updated on {updated_date})")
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
