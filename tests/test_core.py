from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

import core


def make_response(data=None, error=None):
    response = Mock()
    response.raise_for_status.side_effect = error
    response.json.return_value = data
    return response


def fake_get(monkeypatch, response):
    get = Mock(return_value=response)
    monkeypatch.setattr(core.requests, "get", get)
    return get


@pytest.mark.parametrize(
    ("currency", "rate_type", "rate"),
    [
        ("usd", "bcv", 900.5),
        ("usd", "paralelo", 1097.5),
        ("eur", "bcv", 1000.25),
        ("eur", "paralelo", 1177.61),
    ],
)
def test_fetch_primary_returns_rate(monkeypatch, currency, rate_type, rate):
    get = fake_get(
        monkeypatch,
        make_response(
            {"fechaActualizacion": "2026-12-20T14:30:00Z", "promedio": rate}
        ),
    )

    result = core.fetch_primary(currency, rate_type)

    assert result == {
        "rate": rate,
        "updated_at": datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc),
        "source": "DolarApi",
        "is_fallback": False,
    }
    get.assert_called_once_with(
        core.API_URLS[currency][rate_type], timeout=10
    )


@pytest.mark.parametrize(
    ("currency", "bad_data"),
    [
        ("usd", {"fechaActualizacion": "2026-12-20T14:30:00Z", "promedio": 0}),
        ("usd", {"fechaActualizacion": "2026-12-20T14:30:00Z"}),
        ("usd", {"promedio": 901.25}),
        ("eur", {"fechaActualizacion": "2026-12-20T14:30:00Z", "promedio": 0}),
        ("eur", {"fechaActualizacion": "2026-12-20T14:30:00Z"}),
        ("eur", {"promedio": 962.40}),
    ],
)
def test_fetch_primary_raises_on_bad_data(monkeypatch, currency, bad_data):
    fake_get(monkeypatch, make_response(bad_data))

    with pytest.raises(core.FETCH_ERRORS):
        core.fetch_primary(currency, "bcv")


@pytest.mark.parametrize(
    ("currency", "fallback_data", "rate"),
    [
        ("usd", {"updated_at": "2026-12-20T14:30:00Z", "tasa_bcv": 901.25}, 901.25),
        (
            "eur",
            {
                "updated_at": "2026-12-20T14:30:00Z",
                "tasas": {"eur": 962.40},
            },
            962.40,
        ),
    ],
)
def test_fetch_fallback_parses_bcv_response(
    monkeypatch, currency, fallback_data, rate
):
    get = fake_get(monkeypatch, make_response(fallback_data))

    result = core.fetch_fallback(currency, "bcv")

    assert result == {
        "rate": rate,
        "updated_at": datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc),
    }
    get.assert_called_once_with(
        core.FALLBACK_URLS[currency]["bcv"], timeout=10
    )


@pytest.mark.parametrize(
    ("currency", "payload", "expected_rate"),
    [
        (
            "usd",
            {
                "2026-12-18": {"ves": {"tasa_final_promedio": 1087.52}},
                "2026-12-20": {"ves": {"tasa_final_promedio": 1121.55}},
                "2026-12-19": {"ves": {"tasa_final_promedio": 1106.33}},
            },
            1121.55,
        ),
        (
            "eur",
            {
                "2026-12-18": {"eur": {"tasa_final_promedio": 1169.40}},
                "2026-12-20": {"eur": {"tasa_final_promedio": 1177.61}},
                "2026-12-19": {"eur": {"tasa_final_promedio": 1173.20}},
            },
            1177.61,
        ),
    ],
)
def test_fetch_fallback_uses_latest_parallel_date(
    monkeypatch, currency, payload, expected_rate
):
    get = fake_get(monkeypatch, make_response(payload))

    result = core.fetch_fallback(currency, "paralelo")

    assert result["rate"] == expected_rate
    assert result["updated_at"].date().isoformat() == "2026-12-20"
    assert result["updated_at"].tzinfo is not None
    get.assert_called_once_with(
        core.FALLBACK_URLS[currency]["paralelo"], timeout=10
    )


@pytest.mark.parametrize(("currency", "key"), [("usd", "ves"), ("eur", "eur")])
@pytest.mark.parametrize(
    ("date", "entry"),
    [
        ("2026-12-20", None),
        ("2026-12-20", {}),
        ("2026-12-20", {"tasa_final_promedio": 0}),
        ("not-a-date", {"tasa_final_promedio": 1121.55}),
    ],
)
def test_fetch_fallback_raises_on_bad_parallel_data(
    monkeypatch, currency, key, date, entry
):
    fake_get(monkeypatch, make_response({date: {key: entry}}))

    with pytest.raises(core.FETCH_ERRORS):
        core.fetch_fallback(currency, "paralelo")

def test_fetch_fallback_raises_on_empty_history(monkeypatch):
    fake_get(monkeypatch, make_response({}))

    with pytest.raises(core.FETCH_ERRORS):
        core.fetch_fallback("usd", "paralelo")


def test_parse_utc_timestamp_with_z_suffix():
    result = core.parse_utc_timestamp("2026-12-20T14:30:00Z")

    assert result == datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc)


def test_parse_utc_timestamp_assumes_utc_when_no_timezone():
    result = core.parse_utc_timestamp("2026-12-18T14:30:00")

    assert result.tzinfo is not None
    assert result == datetime(2026, 12, 18, 14, 30, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "bad_rate",
    [0, -1, -0.5, float("nan"), float("inf"), float("-inf")],
)
def test_build_result_rejects_invalid_rate(bad_rate):
    with pytest.raises(ValueError):
        core.build_result(bad_rate, datetime.now(timezone.utc))


def test_build_result_accepts_positive_rate():
    updated_at = datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc)

    result = core.build_result(886.23, updated_at)

    assert result == {"rate": 886.23, "updated_at": updated_at}


def test_build_result_rejects_naive_datetime():
    with pytest.raises(ValueError):
        core.build_result(886.23, datetime(2026, 12, 18, 14, 30))
