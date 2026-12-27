from datetime import datetime, timezone
from unittest.mock import Mock, call

import pytest

import core


def make_response(data=None, error=None):
    response = Mock()
    response.raise_for_status.side_effect = error
    response.json.return_value = data
    return response


def test_fetch_rate_returns_primary_rate(monkeypatch):
    response = make_response({
        "fechaActualizacion": "2026-12-20T14:30:00Z",
        "promedio": 900.5,
    })
    get = Mock(return_value=response)
    monkeypatch.setattr(core.requests, "get", get)

    result = core.fetch_rate("bcv")

    assert result["rate"] == 900.5
    assert result["source"] == "DolarApi"
    assert result["is_fallback"] is False
    assert result["updated_at"] == datetime(
        2026, 12, 20, 14, 30, tzinfo=timezone.utc
    )
    get.assert_called_once_with(core.API_URLS["bcv"], timeout=10)


def test_fetch_rate_uses_bcv_fallback_on_primary_failure(monkeypatch):
    primary = make_response(
        error=core.requests.exceptions.HTTPError("primary failed")
    )
    fallback = make_response({
        "updated_at": "2026-12-20T14:30:00Z",
        "tasa_bcv": 901.25,
    })
    get = Mock(side_effect=[primary, fallback])
    monkeypatch.setattr(core.requests, "get", get)

    result = core.fetch_rate("bcv")

    assert result["rate"] == 901.25
    assert result["source"] == "chitty-bcv-api"
    assert result["is_fallback"] is True
    assert result["primary_error"] == "primary failed"
    assert get.call_args_list == [
        call(core.API_URLS["bcv"], timeout=10),
        call(core.FALLBACK_URLS["bcv"], timeout=10),
    ]


@pytest.mark.parametrize("bad_data", [
    {"fechaActualizacion": "2026-12-20T14:30:00Z", "promedio": 0},
    {"fechaActualizacion": "2026-12-20T14:30:00Z"},
    {"promedio": 901.25},
])
def test_fetch_rate_falls_back_on_bad_primary_data(monkeypatch, bad_data):
    fallback = make_response(
        {"updated_at": "2026-12-20T14:30:00Z", "tasa_bcv": 901.25}
    )
    get = Mock(side_effect=[make_response(bad_data), fallback])
    monkeypatch.setattr(core.requests, "get", get)

    result = core.fetch_rate("bcv")

    assert result["is_fallback"] is True
    assert result["rate"] == 901.25
    assert get.call_args_list == [
        call(core.API_URLS["bcv"], timeout=10),
        call(core.FALLBACK_URLS["bcv"], timeout=10),
    ]


def test_fetch_rate_returns_primary_parallel_rate(monkeypatch):
    response = make_response({
        "fechaActualizacion": "2026-12-20T14:30:00Z",
        "promedio": 1097.50,
    })
    get = Mock(return_value=response)
    monkeypatch.setattr(core.requests, "get", get)

    result = core.fetch_rate("paralelo")

    assert result["rate"] == 1097.50
    assert result["source"] == "DolarApi"
    assert result["is_fallback"] is False
    assert result["updated_at"] == datetime(
        2026, 12, 20, 14, 30, tzinfo=timezone.utc
    )
    get.assert_called_once_with(core.API_URLS["paralelo"], timeout=10)


def test_fetch_rate_uses_latest_parallel_fallback(monkeypatch):
    primary = make_response(
        error=core.requests.exceptions.HTTPError("primary failed")
    )
    fallback = make_response({
        "2026-12-18": {"ves": {"tasa_final_promedio": 1087.52}},
        "2026-12-20": {"ves": {"tasa_final_promedio": 1121.55}},
        "2026-12-19": {"ves": {"tasa_final_promedio": 1106.33}},
    })
    get = Mock(side_effect=[primary, fallback])
    monkeypatch.setattr(core.requests, "get", get)

    result = core.fetch_rate("paralelo")

    assert result["rate"] == 1121.55
    assert result["updated_at"].date().isoformat() == "2026-12-20"
    assert result["updated_at"].tzinfo is not None
    assert result["source"] == "chitty-bcv-api"
    assert result["is_fallback"] is True
    assert get.call_args_list == [
        call(core.API_URLS["paralelo"], timeout=10),
        call(core.FALLBACK_URLS["paralelo"], timeout=10),
    ]


@pytest.mark.parametrize("bad_data", [
    {"fechaActualizacion": "2026-12-20T14:30:00Z", "promedio": 0},
    {"fechaActualizacion": "2026-12-20T14:30:00Z"},
    {"promedio": 901.25},
])
def test_fetch_rate_uses_parallel_fallback_on_bad_primary_data(
    monkeypatch, bad_data
):
    fallback = make_response({
        "2026-12-20": {"ves": {"tasa_final_promedio": 1121.55}},
    })
    get = Mock(side_effect=[make_response(bad_data), fallback])
    monkeypatch.setattr(core.requests, "get", get)

    result = core.fetch_rate("paralelo")

    assert result["rate"] == 1121.55
    assert result["updated_at"].date().isoformat() == "2026-12-20"
    assert result["updated_at"].tzinfo is not None
    assert result["source"] == "chitty-bcv-api"
    assert result["is_fallback"] is True
    assert get.call_args_list == [
        call(core.API_URLS["paralelo"], timeout=10),
        call(core.FALLBACK_URLS["paralelo"], timeout=10),
    ]


@pytest.mark.parametrize("bad_data", [
    {"2026-12-20": {"ves": None}},
    {"2026-12-20": {}},
    {"2026-12-20": {"ves": {"tasa_final_promedio": 0}}},
    {"not-a-date": {"ves": {"tasa_final_promedio": 1121.55}}},
    {"2026-12-20": {"ves": {}}},
    {},
])
def test_fetch_rate_raises_on_bad_parallel_fallback_data(monkeypatch, bad_data):
    primary = make_response(
        error=core.requests.exceptions.HTTPError("primary failed")
    )
    get = Mock(side_effect=[primary, make_response(bad_data)])
    monkeypatch.setattr(core.requests, "get", get)

    with pytest.raises(core.RateFetchError):
        core.fetch_rate("paralelo")

    assert get.call_args_list == [
        call(core.API_URLS["paralelo"], timeout=10),
        call(core.FALLBACK_URLS["paralelo"], timeout=10),
    ]


def test_fetch_rate_raises_when_primary_and_fallback_fail(monkeypatch):
    primary = make_response(
        error=core.requests.exceptions.HTTPError("dolarapi down")
    )
    fallback = make_response(
        error=core.requests.exceptions.HTTPError("chitty-bcv-api down")
    )
    get = Mock(side_effect=[primary, fallback])
    monkeypatch.setattr(core.requests, "get", get)

    with pytest.raises(core.RateFetchError) as error:
        core.fetch_rate("bcv")

    assert "dolarapi down" in str(error.value)
    assert "chitty-bcv-api down" in str(error.value)
    assert get.call_count == 2


def test_parse_utc_timestamp_with_z_suffix():
    result = core.parse_utc_timestamp("2026-12-20T14:30:00Z")
    assert result == datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc)


def test_parse_utc_timestamp_assumes_utc_when_no_timezone():
    result = core.parse_utc_timestamp("2026-12-18T14:30:00")

    assert result.tzinfo is not None
    assert result == datetime(2026, 12, 18, 14, 30, tzinfo=timezone.utc)


@pytest.mark.parametrize("bad_rate", [0, -1, -0.5, float("nan"), float("inf"), -float("inf")])
def test_build_result_rejects_invalid_rate(bad_rate):
    with pytest.raises(ValueError):
        core.build_result(bad_rate, datetime.now(timezone.utc))


def test_build_result_accepts_positive_rate():
    rate = 886.23
    updated_at = datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc)

    result = core.build_result(rate, updated_at)

    assert result == {"rate": rate, "updated_at": updated_at}


def test_build_result_rejects_naive_datetime():
    naive_date = datetime(2026, 12, 18, 14, 30)

    with pytest.raises(ValueError):
        core.build_result(886.23, naive_date)
