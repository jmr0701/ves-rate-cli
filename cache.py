import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from core import FETCH_ERRORS, RateFetchError, build_result

CACHE_FILE = Path.home() / ".cache" / "ves-rate-cli" / "rates.json"
MAX_AGE = timedelta(minutes=60)


def load_cache(path):
    """Return the whole cache, or an empty one if it can't be read."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_entry(currency, rate_type, result, path):
    cache = load_cache(path)
    cache.setdefault(currency, {}).setdefault(rate_type, {})[result["source"]] = {
        "rate": result["rate"],
        "updated_at": result["updated_at"].isoformat(),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache))
    except OSError:
        pass  # failing to save shouldn't stop the program


def load_entry(currency, rate_type, source, path, max_age=MAX_AGE):
    """Return a fresh cached reading, or None."""
    try:
        entry = load_cache(path)[currency][rate_type][source]
        fetched_at = datetime.fromisoformat(entry["fetched_at"])
        age = datetime.now(timezone.utc) - fetched_at
        if not timedelta(0) <= age < max_age:
            return None

        rate = float(entry["rate"])
        updated_at = datetime.fromisoformat(entry["updated_at"])
        result = build_result(rate, updated_at)

        return {
            "rate": result["rate"],
            "updated_at": result["updated_at"],
            "source": source,
            "is_fallback": source != "DolarApi",
        }
    except (KeyError, TypeError, ValueError):
        return None


def get_rate(currency, rate_type, fetch_primary, fetch_fallback, path=CACHE_FILE):
    cached_primary = load_entry(currency, rate_type, "DolarApi", path)
    if cached_primary is not None:
        cached_primary["is_cached"] = True
        return cached_primary

    try:
        result = fetch_primary(currency, rate_type)
    except FETCH_ERRORS as primary_error:
        cached_fallback = load_entry(currency, rate_type, "chitty-bcv-api", path)
        if cached_fallback is not None:
            cached_fallback["primary_error"] = str(primary_error)
            cached_fallback["is_cached"] = True
            return cached_fallback

        try:
            result = fetch_fallback(currency, rate_type)
        except FETCH_ERRORS as fallback_error:
            entries = [
                load_entry(currency, rate_type, source, path, timedelta.max)
                for source in ("DolarApi", "chitty-bcv-api")
            ]
            entries = [entry for entry in entries if entry]
            if not entries:
                message = (
                    f"primary source failed: {primary_error}; "
                    f"fallback failed: {fallback_error}"
                )
                raise RateFetchError(message) from fallback_error

            latest = max(entries, key=lambda entry: entry["updated_at"])
            latest["is_cached"] = True
            latest["stale"] = True
            return latest

        result["source"] = "chitty-bcv-api"
        result["is_fallback"] = True
        result["primary_error"] = str(primary_error)

    result["is_cached"] = False
    save_entry(currency, rate_type, result, path)
    return result
