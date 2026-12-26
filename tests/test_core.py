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
