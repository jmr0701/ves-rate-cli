import json
from datetime import datetime, timezone
from unittest.mock import Mock

import pytest
import requests

import cache
from core import RateFetchError

UPDATED_AT = datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc)


def primary_result(rate=900.5):
    return {
        "rate": rate,
        "updated_at": UPDATED_AT,
        "source": "DolarApi",
        "is_fallback": False,
    }


def fallback_result(rate=901.25):
    # fetch_fallback returns only these two keys; get_rate adds the rest
    return {"rate": rate, "updated_at": UPDATED_AT}


def down(message="down"):
    return Mock(side_effect=requests.exceptions.ConnectionError(message))


@pytest.fixture
def path(tmp_path):
    return tmp_path / "new" / "rates.json"


@pytest.mark.parametrize(
    ("currency", "rate_type"),
    [
        ("usd", "bcv"),
        ("usd", "paralelo"),
        ("eur", "bcv"),
        ("eur", "paralelo"),
    ],
)
def test_get_rate_uses_primary_then_cache(path, currency, rate_type):
    primary = Mock(return_value=primary_result())
    fallback = Mock()

    first = cache.get_rate(currency, rate_type, primary, fallback, path)
    second = cache.get_rate(currency, rate_type, primary, fallback, path)

    assert first["is_cached"] is False
    assert second["is_cached"] is True
    assert second["rate"] == 900.5
    assert second["source"] == "DolarApi"
    primary.assert_called_once_with(currency, rate_type)
    fallback.assert_not_called()


@pytest.mark.parametrize(
    ("currency", "rate_type"),
    [
        ("usd", "bcv"),
        ("usd", "paralelo"),
        ("eur", "bcv"),
        ("eur", "paralelo"),
    ],
)
def test_get_rate_uses_fallback_when_primary_fails(path, currency, rate_type):
    fallback = Mock(return_value=fallback_result())

    result = cache.get_rate(currency, rate_type, down("dolarapi down"), fallback, path)

    assert result["rate"] == 901.25
    assert result["source"] == "chitty-bcv-api"
    assert result["is_fallback"] is True
    assert result["is_cached"] is False
    assert result["primary_error"] == "dolarapi down"
    fallback.assert_called_once_with(currency, rate_type)


@pytest.mark.parametrize("currency", ["usd", "eur"])
def test_get_rate_reuses_fallback_cache_but_retries_primary(path, currency):
    primary = down("dolarapi down")
    fallback = Mock(return_value=fallback_result())

    cache.get_rate(currency, "bcv", primary, fallback, path)
    second = cache.get_rate(currency, "bcv", primary, fallback, path)

    assert second["is_cached"] is True
    assert second["is_fallback"] is True
    assert primary.call_count == 2
    fallback.assert_called_once()


@pytest.mark.parametrize("currency", ["usd", "eur"])
def test_get_rate_raises_when_both_fail_and_cache_is_empty(path, currency):
    with pytest.raises(RateFetchError) as error:
        cache.get_rate(
            currency, "bcv", down("dolarapi down"), down("chitty down"), path
        )

    assert "dolarapi down" in str(error.value)
    assert "chitty down" in str(error.value)


@pytest.mark.parametrize(
    ("currency", "rate_type", "source"),
    [
        ("usd", "bcv", "DolarApi"),
        ("usd", "paralelo", "chitty-bcv-api"),
        ("eur", "bcv", "DolarApi"),
        ("eur", "paralelo", "chitty-bcv-api"),
    ],
)
def test_load_entry_ignores_expired_entry(path, currency, rate_type, source):
    path.parent.mkdir(parents=True)
    path.write_text(
        "{"
        + f'"{currency}": '
        + "{"
        + f'"{rate_type}": '
        + "{"
        + f'"{source}": '
        + '{"rate": 900.5, '
        + '"updated_at": "2020-01-01T00:00:00+00:00", '
        + '"fetched_at": "2020-01-01T00:00:00+00:00"}'
        + "}}}"
    )

    assert cache.load_entry(currency, rate_type, source, path) is None


@pytest.mark.parametrize("currency", ["usd", "eur"])
def test_get_rate_survives_corrupted_cache(path, currency):
    path.parent.mkdir(parents=True)
    path.write_text("not json")
    primary = Mock(return_value=primary_result())

    result = cache.get_rate(currency, "bcv", primary, Mock(), path)

    assert result["rate"] == 900.5


def test_get_rate_keeps_usd_and_eur_separate(path):
    usd = Mock(return_value=primary_result(900.5))
    eur = Mock(return_value=primary_result(1000.25))

    cache.get_rate("usd", "bcv", usd, Mock(), path)
    result = cache.get_rate("eur", "bcv", eur, Mock(), path)

    assert result["rate"] == 1000.25
    assert result["is_cached"] is False
    assert cache.load_entry("usd", "bcv", "DolarApi", path)["rate"] == 900.5


def test_get_rate_returns_old_entry_when_both_fail(path):
    cache.save_entry("usd", "bcv", primary_result(), path)
    text = path.read_text()
    data = json.loads(text)
    data["usd"]["bcv"]["DolarApi"]["fetched_at"] = "2020-01-01T00:00:00+00:00"
    path.write_text(json.dumps(data))

    result = cache.get_rate("usd", "bcv", down(), down(), path)

    assert result["rate"] == 900.5
    assert result["stale"] is True

