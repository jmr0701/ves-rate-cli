import argparse
import locale
import math
import sys
from datetime import datetime

from cache import get_rate
from core import RateFetchError, fetch_fallback, fetch_primary

RATE_LABELS = {
    "bcv": "Official BCV rate",
    "paralelo": "Parallel rate",
}

MAX_RESULT_DECIMALS = 8

RATE_STALE_AFTER_DAYS = 7


def positive_float(value):
    try:
        amount = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a number")
    if not math.isfinite(amount) or amount <= 0:
        raise argparse.ArgumentTypeError(
            "amount must be a finite number greater than 0"
        )
    return amount


def parse_args():
    parser = argparse.ArgumentParser(
        description="Show the USD/EUR to VES exchange rate (official BCV or parallel) and convert USD/EUR amounts to VES and vice versa."
    )
    parser.add_argument(
        "amounts",
        nargs="*",
        type=positive_float,
        default=[1.0],
        help="amount in USD, EUR or VES to convert (default: 1)",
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
        help="treat the amounts as VES and convert them to USD or EUR.",
    )
    parser.add_argument(
        "--eur",
        "--euros",
        action="store_true",
        help="uses Euros instead of US Dollars.",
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
    currency = "eur" if args.eur else "usd"

    try:
        result = get_rate(currency, rate_type, fetch_primary, fetch_fallback)
    except RateFetchError as error:
        print(f"Error: Could not fetch the rate ({error})", file=sys.stderr)
        sys.exit(1)

    if result.get("stale"):
        print(
            f"WARNING - Both sources failed; showing an old {result['source']} rate.",
            file=sys.stderr,
            
        )

    elif result["is_fallback"]:
        if result["is_cached"]:
            print(
                f"WARNING - DolarApi unavailable; using cached {result['source']} rate.",
                file=sys.stderr,
            )
        else:
            print(
                f"WARNING - DolarApi unavailable; using {result['source']} fallback.",
                file=sys.stderr,
            )

    if result["is_fallback"] and rate_type == "paralelo":
        print(
            f"WARNING - The parallel rate from {result['source']} "
            "may differ from DolarApi's.",
            file=sys.stderr,
        )
        print(file=sys.stderr)

    rate = result["rate"]
    updated_at = result["updated_at"].astimezone()
    updated_date = updated_at.strftime("%x")
    days_old = (datetime.now().astimezone().date() - updated_at.date()).days

    if currency == "usd":
        print(
            f"{RATE_LABELS[rate_type]}: {fmt(rate)} Bs per USD (updated on {updated_date})"
        )
    else:
        print(
            f"{RATE_LABELS[rate_type]}: {fmt(rate)} Bs per EUR (updated on {updated_date})"
        )

    if days_old >= RATE_STALE_AFTER_DAYS:
        print(f"WARNING - Current rate has not been updated in {days_old} days.")
    print()

    for amount in args.amounts:
        if currency == "usd":
            if args.ves:
                print(f"{fmt(amount)} Bs = {fmt(amount / rate)} USD")
            else:
                print(f"{fmt(amount)} USD = {fmt(amount * rate)} Bs")
        else:
            if args.ves:
                print(f"{fmt(amount)} Bs = {fmt(amount / rate)} EUR")
            else:
                print(f"{fmt(amount)} EUR = {fmt(amount * rate)} Bs")


if __name__ == "__main__":
    main()
