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


@pytest.mark.parametrize("rate_type, rate", [("bcv", 900.5), ("paralelo", 1097.5)])
def test_fetch_primary_returns_rate(monkeypatch, rate_type, rate):
    get = fake_get(
        monkeypatch,
        make_response({"fechaActualizacion": "2026-12-20T14:30:00Z", "promedio": rate}),
    )

    result = core.fetch_primary(rate_type)

    assert result == {
        "rate": rate,
        "updated_at": datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc),
        "source": "DolarApi",
        "is_fallback": False,
    }
    get.assert_called_once_with(core.API_URLS[rate_type], timeout=10)


@pytest.mark.parametrize(
    "bad_data",
    [
        {"fechaActualizacion": "2026-12-20T14:30:00Z", "promedio": 0},
        {"fechaActualizacion": "2026-12-20T14:30:00Z"},
        {"promedio": 901.25},
    ],
)
def test_fetch_primary_raises_on_bad_data(monkeypatch, bad_data):
    fake_get(monkeypatch, make_response(bad_data))

    with pytest.raises(core.FETCH_ERRORS):
        core.fetch_primary("bcv")


def test_fetch_fallback_parses_bcv_response(monkeypatch):
    get = fake_get(
        monkeypatch,
        make_response({"updated_at": "2026-12-20T14:30:00Z", "tasa_bcv": 901.25}),
    )

    result = core.fetch_fallback("bcv")

    assert result == {
        "rate": 901.25,
        "updated_at": datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc),
    }
    get.assert_called_once_with(core.FALLBACK_URLS["bcv"], timeout=10)


def test_fetch_fallback_uses_latest_parallel_date(monkeypatch):
    get = fake_get(
        monkeypatch,
        make_response(
            {
                "2026-12-18": {"ves": {"tasa_final_promedio": 1087.52}},
                "2026-12-20": {"ves": {"tasa_final_promedio": 1121.55}},
                "2026-12-19": {"ves": {"tasa_final_promedio": 1106.33}},
            }
        ),
    )

    result = core.fetch_fallback("paralelo")

    assert result["rate"] == 1121.55
    assert result["updated_at"].date().isoformat() == "2026-12-20"
    assert result["updated_at"].tzinfo is not None
    get.assert_called_once_with(core.FALLBACK_URLS["paralelo"], timeout=10)


@pytest.mark.parametrize(
    "bad_data",
    [
        {"2026-12-20": {"ves": None}},
        {"2026-12-20": {}},
        {"2026-12-20": {"ves": {"tasa_final_promedio": 0}}},
        {"not-a-date": {"ves": {"tasa_final_promedio": 1121.55}}},
        {"2026-12-20": {"ves": {}}},
        {},
    ],
)
def test_fetch_fallback_raises_on_bad_parallel_data(monkeypatch, bad_data):
    fake_get(monkeypatch, make_response(bad_data))

    with pytest.raises(core.FETCH_ERRORS):
        core.fetch_fallback("paralelo")


def test_parse_utc_timestamp_with_z_suffix():
    result = core.parse_utc_timestamp("2026-12-20T14:30:00Z")

    assert result == datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc)


def test_parse_utc_timestamp_assumes_utc_when_no_timezone():
    result = core.parse_utc_timestamp("2026-12-18T14:30:00")

    assert result.tzinfo is not None
    assert result == datetime(2026, 12, 18, 14, 30, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "bad_rate", [0, -1, -0.5, float("nan"), float("inf"), float("-inf")]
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
